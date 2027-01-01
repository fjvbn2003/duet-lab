"""Reconcile immutable event IDs and digests, with bounded memory and no network access."""

import hashlib
import hmac
import json
import os
import re
import stat
import sys
from contextlib import ExitStack, contextmanager, nullcontext
from pathlib import Path

from .arena import LabError
from .arguments import Once
from .report import atomic_output

ROLES = ("client", "a", "b")
CLIENT_SOURCES = ("client", "uncertain", "no-acks")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}")
ROW = re.compile(rb"([A-Za-z0-9][A-Za-z0-9._:-]{0,127})\t([0-9a-f]{64})\n")
MAX_ROWS = 2**63 - 1


def options(sub):
    seal = sub.add_parser("seal", help="authenticate an ordered export of event IDs and SHA-256 digests")
    compare = sub.add_parser("reconcile", help="compare client acknowledgements with both node exports")
    survivor = sub.add_parser(
        "inspect-survivor", help="check one available node against independently pinned client receipts"
    )
    for parser in (seal, compare, survivor):
        parser.add_argument("--pair", action=Once, required=True, help="expected pair label, e.g. west")
        parser.add_argument("--window", action=Once, required=True, help="unique closed batch identifier")
        parser.add_argument(
            "--key-file", action=Once, type=Path, required=True, help="private file with 32 random bytes"
        )
    seal.add_argument(
        "--source",
        action=Once,
        choices=(*CLIENT_SOURCES, "a", "b"),
        required=True,
        help="use no-acks only for a known zero acknowledgements with a separate uncertain ledger",
    )
    seal.add_argument(
        "--count", action=Once, type=int, required=True, help="row count from the source of the export"
    )
    seal.add_argument(
        "--input", action=Once, type=Path, required=True, help="sorted ID<TAB>sha256 lines, LF terminated"
    )
    seal.add_argument("--out", action=Once, type=Path, required=True, help="new authenticated ledger")
    seal.add_argument("--json", action="store_true", help="print the sealed file's SHA-256 and labels")
    for parser in (compare, survivor):
        parser.add_argument("--client", action=Once, type=Path, required=True, help="sealed client ledger")
        parser.add_argument(
            "--client-sha256",
            action=Once,
            required=parser is survivor,
            help="expected SHA-256 of the complete sealed client ledger from a trusted, separate record",
        )
        parser.add_argument(
            "--uncertain",
            action=Once,
            type=Path,
            help="separate ledger of attempts with unresolved client outcomes",
        )
        parser.add_argument(
            "--uncertain-sha256",
            action=Once,
            help="independent SHA-256 of the sealed uncertain ledger, also requires --client-sha256",
        )
        parser.add_argument(
            "--details", action=Once, type=Path, help="new private TSV of exceptions, including IDs"
        )
        parser.add_argument("--json", action="store_true", help="print counts without IDs")
    one = survivor.add_mutually_exclusive_group(required=True)
    for node in ("a", "b"):
        compare.add_argument("--" + node, action=Once, type=Path, required=True, help=f"sealed {node} ledger")
        one.add_argument(
            "--" + node, action=Once, type=Path, help=f"sealed {node} ledger, if this node survives"
        )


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


def valid_count(role, count):
    if type(count) is not int or not (0 <= count <= MAX_ROWS):
        return False
    if role == "no-acks":
        return count == 0
    if role in ("client", "uncertain"):
        return count > 0
    return role in ("a", "b")


def header(pair, window, role, count):
    if not valid_count(role, count):
        raise LabError(
            "Invalid source or record count. Client and uncertain require rows. "
            "Only seal no-acks with zero confirmed successes and a separate uncertain ledger."
        )
    return f"DUET1\t{pair}\t{window}\t{role}\t{count}\n".encode("ascii")


def records(stream, role, count, mac, fingerprint=None):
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
        if fingerprint is not None:
            fingerprint.update(line)
        yield operation, digest


def trailer(mac):
    return b"HMAC-SHA256\t" + mac.hexdigest().encode("ascii") + b"\n"


def seal(path, output, key, pair, window, role, count):
    prefix = header(pair, window, role, count)
    mac = hmac.new(key, prefix, "sha256")
    fingerprint = hashlib.sha256(prefix)
    with atomic_output(output) as dest, snapshot(path) as src:
        dest.write(prefix.decode("ascii"))
        for operation, digest in records(src, role, count, mac, fingerprint):
            dest.write((operation + b"\t" + digest + b"\n").decode("ascii"))
        if src.read(1):
            raise LabError("More data than the declared record count.")
        tag = trailer(mac)
        dest.write(tag.decode("ascii"))
        fingerprint.update(tag)
    return fingerprint.hexdigest()


def check_pin(pin, role="client"):
    if not isinstance(pin, str) or not re.fullmatch("[a-f0-9]{64}", pin):
        raise LabError(f"Expected 64 lowercase hex digits for --{role}-sha256.")


def verified_rows(stream, key, pair, window, role, expected=None, *, allow_no_acks=False):
    prefix = stream.readline(192)
    # A missing client log or a zero-row ordinary client export must never pass.
    # Only the two-pin path with a separately authenticated nonempty attempts file
    # can consume the distinct, authenticated zero-acknowledgement declaration.
    if allow_no_acks and role == "client" and prefix == header(pair, window, "no-acks", 0):
        role = "no-acks"
    field = prefix.rsplit(b"\t", 1)[-1].rstrip(b"\n")
    if not field.isdigit() or prefix != header(pair, window, role, int(field)):
        raise LabError(f"Unexpected {role} header. Check the pair, window and source.")
    mac = hmac.new(key, prefix, "sha256")
    fingerprint = hashlib.sha256(prefix) if expected is not None else None
    yield from records(stream, role, int(field), mac, fingerprint)
    tag = stream.readline(80)
    if not hmac.compare_digest(tag, trailer(mac)) or stream.read(1):
        raise LabError(f"Authentication failed for {role}. Check the complete export and key.")
    if fingerprint is not None:
        fingerprint.update(tag)
        if not hmac.compare_digest(fingerprint.hexdigest(), expected):
            raise LabError(f"The sealed {role} ledger differs from the independent SHA-256 record.")


def classify(client, value):
    if client is None:
        return "extra" if value is not None else "absent"
    if value is None:
        return "missing"
    return "match" if value == client else "changed"


def attempted(seen, nodes, counts):
    """Compare attempted payloads only against the inspected copies, never infer a client outcome."""
    if "client" in seen:
        raise LabError(
            "An ID appears in both acknowledged and uncertain exports. Review the client journal."
        )
    states = [
        "absent" if n not in seen else "present" if seen[n] == seen["uncertain"] else "different"
        for n in nodes
    ]
    if "different" in states:
        outcome = "different"
    elif len(set(states)) > 1:
        outcome = "partial"
    else:
        outcome = states[0]
    counts["records"] += 1
    counts[outcome] += 1
    return states


def merge(readers, details, nodes=("a", "b"), *, include_uncertain=False):
    """Always require exactly the declared sources. Never infer the scope from missing files."""
    roles = {"client", *nodes}
    if include_uncertain:
        roles.add("uncertain")
    if nodes not in (("a",), ("b",), ("a", "b")) or set(readers) != roles:
        raise LabError("Incomplete or unexpected set of ledgers.")
    both = len(nodes) == 2
    result = {n: dict(records=0, missing=0, extra=0, changed=0) for n in nodes}
    result.update(acknowledged=0, exceptions=0)
    if include_uncertain:
        result["uncertain"] = dict(records=0, present=0, partial=0, absent=0, different=0)
    if both:
        result["nodes_disagree"] = 0
    if details:
        fields = ["id", "client", *nodes]
        if both:
            fields.append("nodes")
        details.write("\t".join(fields) + "\n")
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
        for node in nodes:
            result[node]["records"] += int(node in seen)
        if "uncertain" in seen:
            receipt = "uncertain"
            states = attempted(seen, nodes, result["uncertain"])
        else:
            receipt = "ack" if client is not None else "unknown"
            states = [classify(client, seen.get(node)) for node in nodes]
            for node, state in zip(nodes, states):
                if state in ("missing", "changed", "extra"):
                    result[node][state] += 1
        if receipt == "uncertain" or any(state != "match" for state in states):
            result["exceptions"] += 1
            if both:
                disagree = seen.get("a") != seen.get("b")
                result["nodes_disagree"] += int(disagree)
            if details:
                fields = [operation.decode("ascii"), receipt, *states]
                if both:
                    fields.append("different" if disagree else "equal")
                details.write("\t".join(fields) + "\n")
    result["matched" if both else "matches_client"] = result["exceptions"] == 0
    return result


def _compare(files, key, pair, window, details, nodes, client_sha256, uncertain, uncertain_sha256):
    # Validate the HMAC and any independent digest on the same bytes in a
    # single pass. Keep the exceptions private until all inputs close cleanly.
    if set(files) != {"client", *nodes}:
        raise LabError("Incomplete or unexpected set of ledgers.")
    if client_sha256 is not None or uncertain is not None:
        check_pin(client_sha256)
    if (uncertain is None) != (uncertain_sha256 is None):
        raise LabError("Supply --uncertain and --uncertain-sha256 together.")
    if uncertain is not None:
        check_pin(uncertain_sha256, "uncertain")
        files = {**files, "uncertain": uncertain}
    pins = {"client": client_sha256, "uncertain": uncertain_sha256}
    with atomic_output(details) if details else nullcontext() as out, ExitStack() as inputs:
        streams = {}
        for role, path in files.items():
            stream = inputs.enter_context(snapshot(path))
            streams[role] = verified_rows(
                stream, key, pair, window, role, pins.get(role), allow_no_acks=uncertain is not None
            )
        if uncertain is None:
            counts = merge(streams, out, nodes)
        else:
            counts = merge(streams, out, nodes, include_uncertain=True)
    return dict(schema=1 if uncertain is None else 2, pair=pair, window=window, **counts)


def reconcile(
    files, key, pair, window, details=None, client_sha256=None, *, uncertain=None, uncertain_sha256=None
):
    return _compare(
        files, key, pair, window, details, ("a", "b"), client_sha256, uncertain, uncertain_sha256
    )


def inspect_survivor(
    client,
    node,
    path,
    key,
    pair,
    window,
    client_sha256,
    details=None,
    *,
    uncertain=None,
    uncertain_sha256=None,
):
    if node not in ("a", "b"):
        raise LabError("Choose exactly one surviving node.")
    check_pin(client_sha256)
    report = _compare(
        {"client": client, node: path},
        key,
        pair,
        window,
        details,
        (node,),
        client_sha256,
        uncertain,
        uncertain_sha256,
    )
    return dict(scope="single_node", node=node, unobserved="b" if node == "a" else "a", **report)


def command(args):
    try:
        if not LABEL.fullmatch(args.pair) or not LABEL.fullmatch(args.window):
            raise LabError("Use short ASCII pair and window labels starting with a letter or digit.")
        with snapshot(args.key_file, private=True) as secret:
            key = secret.read(33)
            if len(key) != 32:
                raise LabError("The key must contain exactly 32 random bytes.")
        if args.action == "seal":
            digest = seal(args.input, args.out, key, args.pair, args.window, args.source, args.count)
            if args.json:
                print(
                    json.dumps(
                        dict(
                            schema=1,
                            source=args.source,
                            count=args.count,
                            pair=args.pair,
                            window=args.window,
                            sha256=digest,
                        ),
                        sort_keys=True,
                    )
                )
            else:
                print(f"Sealed {args.count} records from {args.source}.")
            return 0
        single = args.action == "inspect-survivor"
        unresolved = dict(uncertain=args.uncertain, uncertain_sha256=args.uncertain_sha256)
        if single:
            node = "a" if args.a is not None else "b"
            report = inspect_survivor(
                args.client,
                node,
                getattr(args, node),
                key,
                args.pair,
                args.window,
                args.client_sha256,
                args.details,
                **unresolved,
            )
        else:
            paths = {role: getattr(args, role) for role in ROLES}
            report = reconcile(
                paths, key, args.pair, args.window, args.details, args.client_sha256, **unresolved
            )
    except (LabError, OSError, ValueError) as exc:
        print(f"duet-lab {args.action}: {exc}", file=sys.stderr)
        return 2
    matched = report["matches_client" if single else "matched"]
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        message = f"{report['acknowledged']} acknowledgements, {report['exceptions']} exceptions"
        if not single:
            message += f", {report['nodes_disagree']} differences between nodes"
        print(message)
        if "uncertain" in report:
            pending = report["uncertain"]
            print(
                f"{pending['records']} uncertain attempts on the inspected copies. "
                f"Present on all {pending['present']}, on some {pending['partial']}, "
                f"absent on all {pending['absent']}, differing payloads {pending['different']}."
            )
            print("Check application effects before retrying, even if all copies agree.")
        nodes = (report["node"],) if single else ("a", "b")
        for node in nodes:
            counts = report[node]
            print(
                f"{node.upper()}  {counts['records']} records, {counts['missing']} missing, "
                f"{counts['changed']} changed, {counts['extra']} extra"
            )
        if single:
            print(f"{report['unobserved'].upper()} was not inspected. This does not authorize promotion.")
        if not matched:
            print("Hold traffic and investigate the exceptions.")
        elif single:
            print(
                "The inspected export matches client receipts in this window. Operator review is required."
            )
        else:
            print("All three exports match in this window. Operator review is still required.")
    return 0 if matched else 1
