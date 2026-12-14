"""Reconcile immutable event IDs and digests, with bounded memory and no network access."""

import hmac
import json
import os
import re
import stat
import sys
from contextlib import ExitStack, contextmanager, nullcontext
from pathlib import Path

from .arena import LabError
from .report import atomic_output

ROLES = ("client", "a", "b")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}")
ROW = re.compile(rb"([A-Za-z0-9][A-Za-z0-9._:-]{0,127})\t([0-9a-f]{64})\n")
MAX_ROWS = 2**63 - 1


def options(sub):
    seal = sub.add_parser("seal", help="authenticate an ordered export of event IDs and SHA-256 digests")
    compare = sub.add_parser("reconcile", help="compare client acknowledgements with both node exports")
    for parser in (seal, compare):
        parser.add_argument("--pair", required=True, help="expected pair label, e.g. west")
        parser.add_argument("--window", required=True, help="unique closed batch identifier")
        parser.add_argument(
            "--key-file", type=Path, required=True, help="private file with 32 random bytes"
        )
    seal.add_argument("--source", choices=ROLES, required=True)
    seal.add_argument("--count", type=int, required=True, help="row count from the source of the export")
    seal.add_argument(
        "--input", type=Path, required=True, help="sorted ID<TAB>sha256 lines, LF terminated"
    )
    seal.add_argument("--out", type=Path, required=True, help="new authenticated ledger")
    for role in ROLES:
        compare.add_argument("--" + role, type=Path, required=True, help=f"sealed {role} ledger")
    compare.add_argument("--details", type=Path, help="new private TSV of exceptions, including IDs")
    compare.add_argument("--json", action="store_true", help="print counts without IDs")


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@contextmanager
def snapshot(path, private=False):
    # Never wait for a writer on a FIFO. Hold the descriptor through the comparison
    # so replacing even the first ledger after its last row invalidates the report.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise LabError("Expected a regular file.")
        if private and (
            before.st_uid != os.geteuid() or stat.S_IMODE(before.st_mode) not in (0o600, 0o400)
        ):
            raise LabError("The key must belong to this user and have mode 0600 or 0400.")
        with os.fdopen(fd, "rb", closefd=False) as src:
            yield src
        if signature(before) != signature(os.fstat(fd)) or signature(before) != signature(path.lstat()):
            raise LabError("An input changed during the comparison. Capture a new export.")
    finally:
        os.close(fd)


def header(pair, window, role, count):
    if not (0 <= count <= MAX_ROWS) or (role == "client" and count == 0):
        raise LabError("Invalid record count. A client ledger must have at least one acknowledgement.")
    return f"DUET1\t{pair}\t{window}\t{role}\t{count}\n".encode("ascii")


def records(stream, role, count, mac):
    previous = b""
    for number in range(1, count + 1):
        line = stream.readline(195)
        match = ROW.fullmatch(line)
        if not match:
            raise LabError(f"{role} record {number} is absent or malformed.")
        operation, digest = match.groups()
        if operation <= previous:
            raise LabError(f"{role} record {number} is duplicated or out of byte order.")
        previous = operation
        mac.update(line)
        yield operation, digest


def trailer(mac):
    return b"HMAC-SHA256\t" + mac.hexdigest().encode("ascii") + b"\n"


def seal(path, output, key, pair, window, role, count):
    prefix = header(pair, window, role, count)
    mac = hmac.new(key, prefix, "sha256")
    with atomic_output(output) as dest, snapshot(path) as src:
        dest.write(prefix.decode("ascii"))
        for operation, digest in records(src, role, count, mac):
            dest.write((operation + b"\t" + digest + b"\n").decode("ascii"))
        if src.read(1):
            raise LabError("More data than the declared record count.")
        dest.write(trailer(mac).decode("ascii"))


def verified_rows(stream, key, pair, window, role):
    prefix = stream.readline(192)
    field = prefix.rsplit(b"\t", 1)[-1].rstrip(b"\n")
    if not field.isdigit() or prefix != header(pair, window, role, int(field)):
        raise LabError(f"Unexpected {role} header. Check the pair, window and source.")
    mac = hmac.new(key, prefix, "sha256")
    yield from records(stream, role, int(field), mac)
    if not hmac.compare_digest(stream.readline(80), trailer(mac)) or stream.read(1):
        raise LabError(f"Authentication failed for {role}. Check the complete export and key.")


def classify(client, value):
    if client is None:
        return "extra" if value is not None else "absent"
    if value is None:
        return "missing"
    return "match" if value == client else "changed"


def merge(readers, details):
    """Three-way merge. Compare each side with the client even when both nodes agree."""
    result = {n: dict(records=0, missing=0, extra=0, changed=0) for n in ("a", "b")}
    result.update(acknowledged=0, exceptions=0, nodes_disagree=0)
    if details:
        details.write("id\tclient\ta\tb\tnodes\n")
    current = {role: next(stream, None) for role, stream in readers.items()}
    while any(current.values()):
        operation = min(row[0] for row in current.values() if row)
        seen = {}
        for role, row in current.items():
            if row and row[0] == operation:
                seen[role] = row[1]
                current[role] = next(readers[role], None)
        client = seen.get("client")
        result["acknowledged"] += int(client is not None)
        states = []
        for node in ("a", "b"):
            state = classify(client, seen.get(node))
            states.append(state)
            result[node]["records"] += int(node in seen)
            if state in ("missing", "changed", "extra"):
                result[node][state] += 1
        if states != ["match", "match"]:
            disagree = seen.get("a") != seen.get("b")
            result["exceptions"] += 1
            result["nodes_disagree"] += int(disagree)
            if details:
                fields = [
                    operation.decode("ascii"),
                    "ack" if client else "unknown",
                    *states,
                    "different" if disagree else "equal",
                ]
                details.write("\t".join(fields) + "\n")
    result["matched"] = result["exceptions"] == 0
    return result


def reconcile(files, key, pair, window, details=None):
    # A bad signature or changed input must leave no published exceptions file.
    with atomic_output(details) if details else nullcontext() as out, ExitStack() as inputs:
        streams = {
            role: verified_rows(inputs.enter_context(snapshot(files[role])), key, pair, window, role)
            for role in ROLES
        }
        counts = merge(streams, out)
    return dict(schema=1, pair=pair, window=window, **counts)


def command(args):
    try:
        if not LABEL.fullmatch(args.pair) or not LABEL.fullmatch(args.window):
            raise LabError("Use short ASCII pair and window labels starting with a letter or digit.")
        with snapshot(args.key_file, private=True) as secret:
            key = secret.read(33)
            if len(key) != 32:
                raise LabError("The key must contain exactly 32 random bytes.")
        if args.action == "seal":
            seal(args.input, args.out, key, args.pair, args.window, args.source, args.count)
            print(f"Sealed {args.count} records from {args.source}.")
            return 0
        paths = {role: getattr(args, role) for role in ROLES}
        report = reconcile(paths, key, args.pair, args.window, args.details)
    except (LabError, OSError, ValueError) as exc:
        print(f"duet-lab {args.action}: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print(
            f"{report['acknowledged']} acknowledgements, {report['exceptions']} exceptions, "
            f"{report['nodes_disagree']} differences between nodes"
        )
        for node in ("a", "b"):
            counts = report[node]
            print(
                f"{node.upper()}  {counts['records']} records, {counts['missing']} missing, "
                f"{counts['changed']} changed, {counts['extra']} extra"
            )
        if report["matched"]:
            print("All three exports match in this window. Operator review is still required.")
        else:
            print("Hold traffic and investigate the exceptions.")
    return 0 if report["matched"] else 1
