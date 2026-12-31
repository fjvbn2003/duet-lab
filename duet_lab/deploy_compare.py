"""Read two status exports and one approved tar. No host access, staging or role changes."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from . import bundle, catalog, clients
from .arena import LabError
from .bundle import require
from .ledger import snapshot
from .protocol import parse_json
from .sources import client_paths

MAX_STATUS = 16 * 1024
SHA256 = re.compile(r"[0-9a-f]{64}")


class Once(argparse.Action):
    """Never let a later value silently replace a reviewed deployment input."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"Supply {option_string} only once.")
        setattr(namespace, self.dest, values)


def options(commands):
    compare = commands.add_parser(
        "compare",
        help="check two saved deploy status reports against one approved tar",
        description=(
            "Compare the contents of two trusted deploy status --json exports offline. "
            "The files do not identify the hosts or when they were collected. "
            "This command never changes a selection or grants permission to write."
        ),
        allow_abbrev=False,
    )
    inputs(compare, "deploy status --json")


def inputs(compare, export):
    compare.add_argument("archive", type=Path, help="canonical duet-tools.tar")
    for side in ("a", "b"):
        compare.add_argument(
            "--" + side,
            type=Path,
            action=Once,
            required=True,
            metavar="FILE",
            help=f"fresh {export} output from {side.upper()}",
        )
    compare.add_argument(
        "--expect-sha256",
        action=Once,
        required=True,
        metavar="PIN",
        help="independently approved SHA-256 of the tar, not the ZIP",
    )
    compare.add_argument(
        "--tool",
        choices=sorted(catalog.FIELDS),
        action="append",
        help="exact contents of a subset tar (repeat for every tool, default all)",
    )
    compare.add_argument(
        "--rc2",
        action="store_true",
        help="require the archived RC2 file inventory instead of the current one",
    )
    compare.add_argument("--json", action="store_true", help="print a machine-readable result")


def approved(args):
    pin = args.expect_sha256
    require(SHA256.fullmatch(pin), "Supply the complete lowercase archive SHA-256.")
    raw = bundle.read(args.archive, bundle.MAX_ARCHIVE)
    require(bundle.sha(raw) == pin, "Unexpected bundle SHA-256.")
    if args.rc2:
        locks = clients.rc2_selection()
        tools = {key: clients.driver(locks[key]) for key in bundle.selection_for(args.tool)}
    else:
        tools = bundle.inventory(args.tool)
    hashes, metadata = bundle.layout(tools)
    bundle.decode(raw, hashes)
    return pin, {path: digest for path, digest in hashes.items() if path not in metadata}


def read_status(stream):
    data = stream.read(MAX_STATUS + 1)
    require(0 < len(data) <= MAX_STATUS)
    doc = parse_json(data.decode("utf-8"))
    return validate_status(doc)


def validate_status(doc):
    require(isinstance(doc, dict) and set(doc) == {"schema", "tools", "active", "file_sha256"})
    require(type(doc["schema"]) is int and doc["schema"] == 1)
    names, files, active = doc["tools"], doc["file_sha256"], doc["active"]
    require(isinstance(names, list) and isinstance(files, dict))
    if active == "none":
        require(not names and not files)
    else:
        require(isinstance(active, str) and SHA256.fullmatch(active))
        require(all(isinstance(name, str) for name in names) and names == bundle.selection_for(names))
        paths = set()
        for name in names:
            paths.update(client_paths(name, probe="lib/serve.py" in files))
        require(set(files) == paths)
        require(all(isinstance(v, str) and SHA256.fullmatch(v) for v in files.values()))
    return doc


def report(stream, side):
    try:
        return read_status(stream)
    except (LabError, UnicodeError) as exc:
        raise LabError(f"Invalid status for {side}. Collect fresh deploy status --json output.") from exc


def differences(doc, pin, expected):
    actual = doc["file_sha256"]
    return {
        "active": doc["active"],
        "matches_expected": doc["active"] == pin and actual == expected,
        "missing_files": sorted(expected.keys() - actual.keys()),
        "extra_files": sorted(actual.keys() - expected.keys()),
        "changed_files": sorted(
            name for name in actual.keys() & expected.keys() if actual[name] != expected[name]
        ),
    }


def compare(args):
    pin, expected = approved(args)
    with snapshot(args.a) as first, snapshot(args.b) as second:
        require(
            not os.path.samestat(os.fstat(first.fileno()), os.fstat(second.fileno())),
            "Collect separate status files from A and B.",
        )
        a = report(first, "A")
        b = report(second, "B")
    return result_for(a, b, pin, expected)


def result_for(a, b, pin, expected):
    nodes = {"a": differences(a, pin, expected), "b": differences(b, pin, expected)}
    return {
        "schema": 1,
        "scope": "client-status-reports",
        "expected": pin,
        "reports_agree": a == b,
        "matches_expected": all(row["matches_expected"] for row in nodes.values()),
        "nodes": nodes,
    }


def describe(result):
    signed = result["scope"] == "signed-client-status"
    if signed:
        print("Verified signed reports for", result["pair"], "challenge", result["challenge"])
    print("Expected tar", result["expected"])
    for side, row in result["nodes"].items():
        print(side.upper(), row["active"])
        if signed:
            print("  Signer", row["signer"], "reported", row["age_seconds"], "seconds ago")
        if row["active"] != result["expected"]:
            print("  Archive differs")
        for key, label in [
            ("missing_files", "Missing"),
            ("extra_files", "Extra"),
            ("changed_files", "Changed"),
        ]:
            if row[key]:
                print(" ", label, ", ".join(row[key]))
    if result["matches_expected"]:
        print("Both reports match the approved client archive.")
    elif result["reports_agree"]:
        print("Reports agree with each other. Neither matches the approved client archive.")
    else:
        print("Reports differ. Check the approved change record before continuing.")
    if signed:
        print(
            "Signatures cover the reported selections. Check the actual hosts and service state separately."
        )
    else:
        print(
            "Only file selections were compared. Host identity, collection time and service state are unverified."
        )


def command(args, read=compare):
    try:
        result = read(args)
    except (LabError, OSError, ValueError) as exc:
        print(f"duet-lab: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        describe(result)
    return 0 if result["matches_expected"] else 1
