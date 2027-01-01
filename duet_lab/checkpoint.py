"""Collect approved recovery hashes and verify detached OpenSSH signatures offline."""

import hashlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

from . import tree_check
from .arena import LabError
from .arguments import Once
from .ledger import CLIENT_SOURCES, LABEL, snapshot, valid_count
from .protocol import METRICS, parse_json
from .report import publish

NAMESPACE = "duet-checkpoint@fjvbn2003.github.io"
KIND = "duet-lab-standby"
DIGEST = re.compile("[0-9a-f]{64}")
IDENTITY = re.compile("[A-Za-z0-9][A-Za-z0-9.@_+-]{0,253}")
MAX_ITEMS = 64
MAX_INPUT = 16 << 20
MAX_RECORD = 64 << 10
COMMON = {"schema", "tool", "standby_sha256", "approval"}
NETWORK = COMMON | {"source", "target", "metrics"}
PLANS = {
    "gitduet": COMMON | {"advance", "blocked", "changes", "create", "retain"},
    "s3duet": NETWORK | {"blocked", "changes", "prefix"},
    "couchduet": NETWORK | {"blocked", "changes"},
    "natsduet": NETWORK
    | {"blocked", "first_pending", "last_pending", "reason", "source_sha256", "target_sha256"},
    "ociduet": NETWORK | {"missing", "objects", "root"},
}
SQLITE = {
    "schema",
    "sha256",
    "pair",
    "bytes",
    "started_at",
    "user_version",
    "application_id",
    "challenge",
    "hmac_sha256",
}
CLIENT = {"schema", "source", "count", "pair", "window", "sha256"}
TOOLS = {*PLANS, "sqliteduet", "duet-lab", "weedduet"}


def options(sub):
    parser = sub.add_parser(
        "checkpoint", help="record and verify signed recovery points without contacting a service"
    )
    commands = parser.add_subparsers(required=True, dest="operation")
    build = commands.add_parser(
        "build", allow_abbrev=False, help="prepare a private, unsigned record for review"
    )
    verify = commands.add_parser(
        "verify", allow_abbrev=False, help="check a signed record with local public keys"
    )
    for child in (build, verify):
        child.add_argument("--pair", action=Once, required=True, help="expected pair label")
        child.add_argument(
            "--window", action=Once, required=True, help="unique recovery window from a separate record"
        )
    build.add_argument(
        "--item",
        nargs=2,
        metavar=("NAME", "FILE"),
        action="append",
        required=True,
        help="reviewed plan, SQLite receipt, client, no-acks or uncertain seal JSON or weedduet tree reference (repeatable)",
    )
    build.add_argument(
        "--out", action=Once, required=True, type=Path, help="new record file to review and sign separately"
    )
    verify.add_argument("record", type=Path)
    trust_options(verify, required=True)
    output = verify.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true")
    output.add_argument(
        "--select",
        action=Once,
        nargs=2,
        metavar=("NAME", "TOOL"),
        help="print just this item's expected SHA-256",
    )
    verify.add_argument(
        "--input", action=Once, type=Path, help="also require an exact match to the selected input file"
    )


def trust_options(parser, *, required, age_flag="--max-age-seconds"):
    parser.add_argument("--signature", action=Once, type=Path, help="detached signature (default RECORD.sig)")
    parser.add_argument(
        "--allowed-signers",
        action=Once,
        type=Path,
        required=required,
        help="independently provisioned OpenSSH allowed signers",
    )
    parser.add_argument("--identity", action=Once, required=required, help="expected signing principal")
    parser.add_argument(
        "--revoked-keys", action=Once, type=Path, help="trusted OpenSSH revoked keys file or KRL"
    )
    parser.add_argument(
        age_flag,
        action=Once,
        dest="max_age_seconds",
        required=required,
        type=int,
        help="age limit on the operator record, not the data",
    )


def require(ok, message="Invalid recovery record."):
    if not ok:
        raise LabError(message)


def read_file(path, limit):
    try:
        with snapshot(path) as src:
            data = src.read(limit + 1)
    except OSError as exc:
        raise LabError("Cannot read a required regular file.") from exc
    require(0 < len(data) <= limit, "An input is empty or exceeds its size limit.")
    return data


def hex_digest(value):
    return isinstance(value, str) and DIGEST.fullmatch(value)


def label(value):
    return isinstance(value, str) and LABEL.fullmatch(value)


def from_input(raw, pair, window=None):
    """Check the supported format. Authentication and approval happen in the source tool."""
    row = parse_json(raw.decode("utf-8"))
    require(isinstance(row, dict) and type(row.get("schema")) is int)
    if set(row) == CLIENT and row["schema"] == 1:
        require(
            row["source"] in CLIENT_SOURCES and label(window),
            "Expected client, no-acks or uncertain seal output.",
        )
        require(row["pair"] == pair and row["window"] == window, "Client pair or window mismatch.")
        require(valid_count(row["source"], row["count"]))
        require(hex_digest(row["sha256"]))
        return "duet-lab", row["sha256"]
    if set(row) == tree_check.FIELDS:
        return "weedduet", tree_check.reference(raw)["tree_sha256"]
    if set(row) == SQLITE and row["schema"] == 2:
        require(row["pair"] == pair, "SQLite pair mismatch.")
        require(all(hex_digest(row[key]) for key in ("sha256", "challenge", "hmac_sha256")))
        require(
            all(
                type(row[key]) is int for key in ("bytes", "started_at", "application_id", "user_version")
            )
        )
        require(512 <= row["bytes"] < 2**53 and 0 < row["started_at"] < 2**53)
        require(all(-(2**31) <= row[key] < 2**31 for key in ("application_id", "user_version")))
        return "sqliteduet", row["sha256"]
    tool = row.get("tool")
    require(
        row["schema"] == 1 and isinstance(tool, str) and tool in PLANS and set(row) == PLANS[tool],
        "Expected a reviewed plan, challenged SQLite receipt, client, no-acks or uncertain seal JSON or weedduet tree reference.",
    )
    require(hex_digest(row["approval"]) and hex_digest(row["standby_sha256"]))
    if tool != "gitduet":
        metrics = row["metrics"]
        require(isinstance(metrics, dict) and set(metrics) == METRICS[tool])
        require(all(type(n) is int and 0 <= n < 2**53 for n in metrics.values()))
        require(all(isinstance(row[key], str) and row[key] for key in ("source", "target")))
    if "changes" in row:
        require(isinstance(row["changes"], list))
    if tool == "ociduet":
        require(
            row["root"] == "sha256:" + row["standby_sha256"]
            and isinstance(row["target"], str)
            and row["target"].endswith("@" + row["root"]),
            "OCI target and root differ.",
        )
    elif tool == "gitduet":
        require(row["blocked"] == [], "Git plan contains blocked changes.")
    else:
        require(row["blocked"] is False, "Cannot use a blocked plan.")
    return tool, row["standby_sha256"]


def build(args):
    require(1 <= len(args.item) <= MAX_ITEMS, "Choose 1 to 64 inputs.")
    items = {}
    for name, path in args.item:
        require(label(name) and name not in items, "Each item needs a unique label.")
        raw = read_file(Path(path), MAX_INPUT)
        tool, digest = from_input(raw, args.pair, args.window)
        items[name] = dict(
            name=name, tool=tool, expect_sha256=digest, input_sha256=hashlib.sha256(raw).hexdigest()
        )
    record = dict(
        schema=1,
        kind=KIND,
        pair=args.pair,
        window=args.window,
        created_at=int(time.time()),
        items=[items[key] for key in sorted(items)],
    )
    publish(args.out, json.dumps(record, sort_keys=True, indent=2) + "\n")
    print(
        "Prepared an unsigned record. Review every item and sign separately with namespace "
        + NAMESPACE
        + "."
    )


def authenticate(raw, args, timeout=15):
    require(IDENTITY.fullmatch(args.identity), "Choose a single signing identity.")
    # Verify exactly the bytes parsed below. Pass bounded file snapshots to
    # OpenSSH and never give it a private key or a path supplied by the record.
    with tempfile.TemporaryDirectory(prefix="duet-verify-") as work:
        root = Path(work).resolve()
        signature = root / "signature"
        signers = root / "signers"
        signature.write_bytes(read_file(args.signature or Path(str(args.record) + ".sig"), MAX_RECORD))
        signers.write_bytes(read_file(args.allowed_signers, 1 << 20))
        cmd = [
            "ssh-keygen",
            "-Y",
            "verify",
            "-f",
            str(signers),
            "-s",
            str(signature),
            "-I",
            args.identity,
            "-n",
            NAMESPACE,
        ]
        if args.revoked_keys is not None:
            revoked = root / "revoked"
            revoked.write_bytes(read_file(args.revoked_keys, MAX_INPUT))
            cmd.extend(["-r", str(revoked)])
        try:
            subprocess.run(
                cmd,
                input=raw,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=min(15, timeout),
            )
        except FileNotFoundError as exc:
            raise LabError("OpenSSH ssh-keygen with -Y verify is required.") from exc
        except (subprocess.SubprocessError, OSError) as exc:
            raise LabError("OpenSSH did not accept the record and signer.") from exc


def validate(row, args):
    require(
        isinstance(row, dict) and set(row) == {"schema", "kind", "created_at", "pair", "window", "items"}
    )
    require(type(row["schema"]) is int and row["schema"] == 1 and row["kind"] == KIND)
    require(
        row["pair"] == args.pair and row["window"] == args.window, "Unexpected pair or recovery window."
    )
    issued = row["created_at"]
    require(
        type(issued) is int and issued > 0 and 0 <= int(time.time()) - issued <= args.max_age_seconds,
        "The recovery record is expired or from a future clock.",
    )
    items = row["items"]
    require(isinstance(items, list) and 1 <= len(items) <= MAX_ITEMS)
    names = set()
    for item in items:
        require(isinstance(item, dict) and set(item) == {"name", "tool", "expect_sha256", "input_sha256"})
        require(label(item["name"]) and item["name"] not in names)
        require(isinstance(item["tool"], str) and item["tool"] in TOOLS)
        require(hex_digest(item["expect_sha256"]) and hex_digest(item["input_sha256"]))
        names.add(item["name"])


def verified_record(args, timeout=15):
    raw = read_file(args.record, MAX_RECORD)
    authenticate(raw, args, timeout)
    row = parse_json(raw.decode("utf-8"))
    validate(row, args)
    return row


def selected(row, name, tool):
    for item in row["items"]:
        if (item["name"], item["tool"]) == (name, tool):
            return item
    raise LabError("No matching item and tool.")


def check_input(item, raw, args):
    require(
        hashlib.sha256(raw).hexdigest() == item["input_sha256"]
        and from_input(raw, args.pair, args.window) == (item["tool"], item["expect_sha256"]),
        "The original input differs from the signed record.",
    )


def command(args, parser):
    require(
        label(args.pair) and label(args.window), "Choose short, non-sensitive pair and window labels."
    )
    if args.operation == "build":
        return build(args)
    if args.max_age_seconds <= 0:
        parser.error("--max-age-seconds must be positive")
    if args.input and not args.select:
        parser.error("--input requires --select NAME TOOL")
    row = verified_record(args)
    if args.select:
        chosen = selected(row, *args.select)
        if args.input:
            check_input(chosen, read_file(args.input, MAX_INPUT), args)
        print(chosen["expect_sha256"])
    elif args.json:
        print(json.dumps(dict(row, signature_verified=True, identity=args.identity), sort_keys=True))
    else:
        print("Verified operator signature. Check each standby separately.")
        for item in row["items"]:
            print(item["name"], item["tool"], item["expect_sha256"])
    return 0
