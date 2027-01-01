"""Bind one read-only check of B to an approved file, scope and client executable."""

import ipaddress
import json
import os
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from . import bundle, checkpoint
from .arena import LabError, run
from .arguments import Once
from .protocol import parse_json
from .recovery_view import exact

COUNTS = {
    "gitduet": {"refs"},
    "ociduet": {"blobs", "manifests", "total_bytes"},
    "couchduet": {"documents", "attachments", "tombstones"},
    "s3duet": {"objects", "bytes"},
    "natsduet": {"messages"},
}
LIMIT = {
    "natsduet": "--max-messages",
    "couchduet": "--max-docs",
    "s3duet": "--max-objects",
    "ociduet": "--max-objects",
}
CREDENTIALS = ("USER", "PASSWORD", "TOKEN")
S3_CREDENTIALS = ("ACCESS_KEY_ID", "SECRET_ACCESS_KEY", "SESSION_TOKEN", "REGION")


def options(sub):
    p = sub.add_parser(
        "audit-standby",
        help="check a single standby with a signed plan or SQLite receipt and a pinned client",
        allow_abbrev=False,
    )
    p.add_argument("--pair", action=Once, required=True, help="independently expected pair")
    p.add_argument("--window", action=Once, required=True, help="independently expected recovery window")
    p.add_argument("--record", action=Once, type=Path, required=True, help="signed checkpoint")
    checkpoint.trust_options(p, required=True)
    p.add_argument("--item", action=Once, required=True, help="name of one reviewed item in the checkpoint")
    p.add_argument(
        "--input",
        action=Once,
        type=Path,
        required=True,
        help="original plan or SQLite receipt, byte for byte",
    )
    p.add_argument(
        "--tool",
        action=Once,
        type=Path,
        required=True,
        help="reviewed tool file from this revision or its bundle",
    )
    p.add_argument(
        "--target",
        action=Once,
        required=True,
        help="trusted B path or exact B URL from independent inventory",
    )
    p.add_argument(
        "--deadline",
        action=Once,
        type=int,
        help="total check budget in seconds (3 to 86400, default 300)",
    )
    p.add_argument("--json", action="store_true", help="print counts without addresses or digests")
    p.add_argument("--expect-head", action=Once, help="require this default branch on a Git standby")
    p.add_argument("--prefix", action=Once, help="reviewed S3 key prefix, use '' for the entire bucket")
    p.add_argument("--max-bytes", action=Once, type=int, help="set the client's byte limit, except for Git")
    net = p.add_argument_group("network standbys")
    net.add_argument("--max-items", action=Once, type=int, help="limit documents, messages or objects")
    net.add_argument("--ca-file", action=Once, type=Path, help="PEM roots for B")
    net.add_argument("--tls-first", action="store_true", help="TLS before NATS INFO")
    net.add_argument(
        "--allow-loopback-plaintext",
        action="store_true",
        help="allow cleartext on a loopback IP literal for local fixtures only",
    )
    db = p.add_argument_group("SQLite standby")
    db.add_argument("--key-file", action=Once, type=Path, help="private snapshot authentication key")
    db.add_argument(
        "--challenge-file", action=Once, type=Path, help="original 64-hex challenge retained by B"
    )
    db.add_argument(
        "--max-snapshot-age-seconds", action=Once, type=int, help="separate limit since snapshot start"
    )


def require(value):
    if not value:
        raise LabError("Cannot verify this standby item.")


def environment(tool):
    # Do not forward the source credentials, arbitrary Git/Python settings or a CI token.
    env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C"}
    if tool in LIMIT:
        for field in S3_CREDENTIALS if tool == "s3duet" else CREDENTIALS:
            key = tool.upper() + "_B_" + field
            if key in os.environ:
                env[key] = os.environ[key]
    return env


def network(args, tool, plan):
    # Never pick an endpoint from a plan. The caller supplies the independent
    # target. A changed address requires another review even on a local network.
    require(args.target == plan["target"])
    addr = urlsplit(args.target)
    require(addr.hostname and addr.username is None and addr.password is None)
    require(not addr.query and not addr.fragment and not any(c.isspace() for c in args.target))
    nats = tool == "natsduet"
    flags = []
    if args.allow_loopback_plaintext:
        require(not args.ca_file and not args.tls_first)
        require(
            addr.scheme == ("nats" if nats else "http")
            and ipaddress.ip_address(addr.hostname).is_loopback
        )
        flags.append("--allow-plaintext" if nats else "--allow-http")
    else:
        require(addr.scheme == ("tls" if nats else "https"))
        if args.ca_file:
            flags.extend(["--ca-file", str(args.ca_file.absolute())])
        if args.tls_first:
            require(nats)
            flags.append("--tls-first")
    if args.max_items is not None:
        require(0 < args.max_items < 2**53)
        flags.extend([LIMIT[tool], str(args.max_items)])
    if tool == "s3duet":
        require(args.prefix is not None and args.prefix == plan["prefix"])
        # A valid prefix may begin with a dash.
        flags.append("--prefix=" + args.prefix)
    return flags


def sqlite(args, receipt):
    require(args.key_file and args.challenge_file and args.max_snapshot_age_seconds is not None)
    require(0 < args.max_snapshot_age_seconds < 2**53)
    saved = checkpoint.read_file(args.challenge_file, 65)
    token = receipt["challenge"]
    require(saved in (token.encode("ascii"), (token + "\n").encode("ascii")))
    return [
        "--key-file",
        str(args.key_file.absolute()),
        "--challenge",
        token,
        "--pair",
        args.pair,
        "--expect-application-id",
        str(receipt["application_id"]),
        "--expect-user-version",
        str(receipt["user_version"]),
        "--max-age-seconds",
        str(args.max_snapshot_age_seconds),
    ]


def arguments(args, tool, plan, digest):
    require(
        tool in LIMIT
        or not (
            args.ca_file or args.tls_first or args.allow_loopback_plaintext or args.max_items is not None
        )
    )
    require(tool == "s3duet" or args.prefix is None)
    require(tool == "gitduet" or args.expect_head is None)
    require(
        tool == "sqliteduet"
        or not (args.key_file or args.challenge_file or args.max_snapshot_age_seconds is not None)
    )
    flags = ["verify"] if tool == "sqliteduet" else ["audit", "--json"]
    if tool == "ociduet":
        # Its signed target already contains the digest. The OCI client rejects a second pin.
        require(args.target.endswith("@sha256:" + digest))
    else:
        flags.extend(["--expect-sha256", digest])
    if args.max_bytes is not None:
        require(tool != "gitduet" and 0 < args.max_bytes < 2**63)
        flags.extend(["--max-bytes", str(args.max_bytes)])
    if tool in LIMIT:
        flags.extend(network(args, tool, plan))
    elif tool == "sqliteduet":
        flags.extend(sqlite(args, plan))
    elif args.expect_head is not None:
        require(args.expect_head.startswith("refs/heads/"))
        flags.extend(["--expect-head", args.expect_head])
    return flags


def compare(client, tool, original):
    data = parse_json(client.stdout)
    if tool == "sqliteduet":
        # verify returns the full authenticated receipt. Never forward it.
        require(client.returncode == 0 and exact(data, original))
        return True, dict(snapshot_bytes=data["bytes"])
    require(isinstance(data, dict) and set(data) == {"schema", "tool", "verified", "metrics"})
    require(type(data["schema"]) is int and data["schema"] == 1 and data["tool"] == tool)
    require(client.returncode in (0, 1) and data["verified"] is (client.returncode == 0))
    metrics = data["metrics"]
    require(isinstance(metrics, dict) and set(metrics) == COUNTS[tool])
    require(all(type(v) is int and 0 <= v < 2**63 for v in metrics.values()))
    return data["verified"], metrics


class AuditFailure(LabError):
    """Only constructed with a fixed stage label. Never forward a server or OS error."""


@contextmanager
def phase(description):
    try:
        yield
    except (OSError, LabError, ValueError) as exc:
        raise AuditFailure(f"Could not verify the {description}.") from exc


def inspect(args):
    timeout = 300 if args.deadline is None else args.deadline
    require(3 <= timeout <= 86400 and 0 < args.max_age_seconds < 2**53)
    require(all(checkpoint.label(s) for s in (args.pair, args.window, args.item)))
    deadline = time.monotonic() + timeout

    def remaining():
        left = deadline - time.monotonic()
        require(left > 0)
        return left

    tool = args.tool.name
    require(tool in COUNTS or tool == "sqliteduet")
    require(args.target and not args.target.startswith("-"))
    with phase("signed record, signer and age"):
        record = checkpoint.verified_record(args, timeout=remaining())
    with phase("original input and expected scope"):
        item = checkpoint.selected(record, args.item, tool)
        raw = checkpoint.read_file(args.input, checkpoint.MAX_INPUT)
        checkpoint.check_input(item, raw, args)
        original = parse_json(raw.decode("utf-8"))
        flags = arguments(args, tool, original, item["expect_sha256"])
    with phase("client file against the pinned revision"):
        code = bundle.read(args.tool)
        pin = bundle.inventory([tool])[tool]["files"]["bin/" + tool]
        bundle.check_file(tool, code, pin)
    with phase("response from B within the time limit"):
        # Launch a copy of the exact bytes we checked, never reopen the installed
        # client to execute it. All six clients are standalone Python scripts.
        with tempfile.TemporaryDirectory(prefix="duet-audit-") as folder:
            binary = Path(folder) / tool
            binary.write_bytes(code)
            inner = int(remaining()) - 1
            require(inner >= 1)
            client = run(
                [sys.executable, "-I", str(binary), *flags, "--timeout", str(inner), "--", args.target],
                timeout=remaining(),
                env=environment(tool),
                accept=(0, 1),
                purpose="standby audit",
            )
            verified, metrics = compare(client, tool, original)
    with phase("final signer, age, file and deadline checks"):
        # A full scan can take minutes. Recheck policy and the exact approved input.
        require(raw == checkpoint.read_file(args.input, checkpoint.MAX_INPUT))
        require(code == bundle.read(args.tool))
        if tool == "sqliteduet":
            sqlite(args, original)
            require(0 <= int(time.time()) - original["started_at"] <= args.max_snapshot_age_seconds)
        require(record == checkpoint.verified_record(args, timeout=remaining()))
        remaining()
    return dict(
        schema=1,
        scope="one_standby_item",
        signature_verified=True,
        other_items=len(record["items"]) - 1,
        tool=tool,
        verified=verified,
        metrics=metrics,
    )


def command(args):
    try:
        result = inspect(args)
    except AuditFailure as exc:
        print(f"duet-lab audit-standby: {exc} Keep traffic closed.", file=sys.stderr)
        return 2
    except (OSError, LabError, ValueError):
        print("duet-lab audit-standby: check the labels, bounds, tool and target.", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        print(f"Checked 1 of {1 + result['other_items']} signed items on B ({result['tool']}).")
        if result["verified"]:
            print(
                "This item matches the approved copy. Check later writes and fencing before reopening traffic."
            )
        else:
            print("Hold traffic. B differs from the approved checkpoint or default branch.")
    return 0 if result["verified"] else 1
