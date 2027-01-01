"""Reconcile every signed application ledger in a closed window and optionally publish counts."""

import fcntl
import json
import os
import stat
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from . import checkpoint, collect, ledger
from .arena import LabError
from .arguments import Once
from .report import publish

HEADER = "# duet-lab audit-window v1\n"
HELP = {
    "record_timestamp_seconds": "Creation time of the signed checkpoint in Unix seconds.",
    "valid_until_timestamp_seconds": "Last Unix second admitted by the configured age limit.",
    "acknowledged": "Operations the client confirmed in this window.",
    "exceptions": "Unique operation IDs requiring review, including all uncertain outcomes.",
    "nodes_disagree": "Operation IDs with different values or presence on the two nodes.",
    "uncertain": "Unconfirmed attempts by observation across both nodes.",
    "missing": "Client acknowledgements absent from this node.",
    "changed": "Client acknowledgements with a different payload on this node.",
    "extra": "Node entries absent from all provided client ledgers.",
}


def options(sub):
    p = sub.add_parser(
        "audit-window",
        allow_abbrev=False,
        help="verify both exports or one explicit survivor against every signed client ledger",
    )
    p.add_argument("--pair", action=Once, required=True, help="expected non-sensitive pair label")
    p.add_argument(
        "--window", action=Once, required=True, help="expected closed batch from independent records"
    )
    p.add_argument("--record", action=Once, required=True, type=Path, help="reviewed checkpoint record")
    checkpoint.trust_options(p, required=True)
    p.add_argument("--key-file", action=Once, required=True, type=Path, help="32-byte private ledger key")
    p.add_argument("--client", action=Once, required=True, type=Path, help="sealed client or no-acks ledger")
    p.add_argument("--client-item", action=Once, help="client item in the record (default paid)")
    p.add_argument(
        "--uncertain", action=Once, type=Path, help="sealed attempts ledger when included in the record"
    )
    p.add_argument("--uncertain-item", action=Once, help="attempts item in the record (default waiting)")
    p.add_argument(
        "--survivor",
        action=Once,
        choices=("a", "b"),
        help="inspect only this node, without publishing metrics",
    )
    for node in ("a", "b"):
        p.add_argument("--" + node, action=Once, type=Path, help=f"sealed export from node {node.upper()}")
    p.add_argument(
        "--directory", action=Once, type=Path, help="also publish a node_exporter textfile to this directory"
    )
    p.add_argument(
        "--json", action="store_true", help="print the verified comparison without request IDs"
    )


def receipts(record, args):
    items = {
        item["name"]: item["expect_sha256"] for item in record["items"] if item["tool"] == "duet-lab"
    }
    names = ["paid" if args.client_item is None else args.client_item]
    if args.uncertain is not None:
        names.append(args.uncertain_item or "waiting")
    if len(items) != len(names) or set(names) != set(items):
        raise LabError("Include every signed client ledger exactly once. Check the two item names.")
    return [items[name] for name in names]


def inspect(args):
    record = checkpoint.verified_record(args)
    pins = receipts(record, args)
    approvals = dict(
        client_sha256=pins[0],
        uncertain=args.uncertain,
        uncertain_sha256=pins[1] if len(pins) == 2 else None,
    )
    with ledger.snapshot(args.key_file, private=True) as fd:
        key = fd.read(33)
        if len(key) != 32:
            raise LabError("Expected a 32-byte ledger key.")
        if args.survivor:
            comparison = ledger.inspect_survivor(
                args.client,
                args.survivor,
                getattr(args, args.survivor),
                key,
                args.pair,
                args.window,
                **approvals,
            )
        else:
            paths = {role: getattr(args, role) for role in ledger.ROLES}
            comparison = ledger.reconcile(paths, key, args.pair, args.window, **approvals)
    # A large window may outlive approval or a signer's authorization.
    # Always reread the public key policies and verify the record again.
    if record != checkpoint.verified_record(args):
        raise LabError("The signed record changed during verification.")
    created = record["created_at"]
    return dict(
        schema=1,
        scope="survivor_receipts_only" if args.survivor else "receipts_only",
        signature_verified=True,
        record_created_at=created,
        valid_until=created + args.max_age_seconds,
        other_items=len(record["items"]) - len(pins),
        comparison=comparison,
    )


def metrics(pair, result):
    """Only stable labels, never a window, digest, error message, signer or operation ID."""
    labels = 'tool="duet-lab",pair="' + pair + '"'
    yield HEADER.rstrip()
    for key, value in (
        ("duet_sample_timestamp_seconds", int(time.time())),
        ("duet_collector_success", int(result is not None)),
    ):
        yield f"# HELP {key} {collect.HELP[key]}"
        yield f"# TYPE {key} gauge"
        yield f"{key}{{{labels}}} {value}"
    if result is None:
        return
    counts = result["comparison"]
    single = dict(
        record_timestamp_seconds=result["record_created_at"],
        valid_until_timestamp_seconds=result["valid_until"],
        acknowledged=counts["acknowledged"],
        exceptions=counts["exceptions"],
        nodes_disagree=counts["nodes_disagree"],
    )
    for key, help_text in HELP.items():
        metric = "duet_window_" + key
        yield f"# HELP {metric} {help_text}"
        yield f"# TYPE {metric} gauge"
        if key in single:
            yield f"{metric}{{{labels}}} {single[key]}"
        elif key == "uncertain":
            for label in ("absent", "partial", "present", "different"):
                value = counts.get("uncertain", {}).get(label, 0)
                yield f'{metric}{{{labels},outcome="{label}"}} {value}'
        else:
            for node in ("a", "b"):
                value = counts[node][key]
                yield f'{metric}{{{labels},node="{node}"}} {value}'


def owned_regular(info):
    return stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and info.st_nlink == 1


def check_existing(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if not owned_regular(info):
        raise LabError("Refusing to replace a linked or unowned textfile.")
    with ledger.snapshot(path) as f:
        if f.readline(len(HEADER) + 1) != HEADER.encode("ascii"):
            raise LabError("Refusing to replace a different textfile.")


@contextmanager
def destination(args):
    if args.directory is None:
        yield None
        return
    target = args.directory / ("duet_window_" + args.pair + ".prom")
    lock = target.with_name("." + target.name + ".lock")
    protected = [
        args.a,
        args.b,
        args.client,
        args.uncertain,
        args.key_file,
        args.record,
        args.signature or Path(str(args.record) + ".sig"),
        args.allowed_signers,
        args.revoked_keys,
    ]
    names = {target.resolve(), lock.resolve()}
    if any(path is not None and path.resolve() in names for path in protected):
        raise LabError("Use separate locations for the metric files and all inputs.")
    flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(lock, flags, 0o600), "wb") as stream:
        if not owned_regular(os.fstat(stream.fileno())):
            raise LabError("Expected a single private lock file.")
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_existing(target)
        yield target


def command(args, parser):
    if not checkpoint.label(args.pair) or not checkpoint.label(args.window):
        parser.error("choose short ASCII pair and window labels")
    if not 0 < args.max_age_seconds <= 2**52:
        parser.error("provide a positive age limit in seconds")
    if args.uncertain_item is not None and args.uncertain is None:
        parser.error("--uncertain-item requires --uncertain")
    required = {args.survivor} if args.survivor else {"a", "b"}
    if {n for n in ("a", "b") if getattr(args, n) is not None} != required:
        parser.error("provide both exports, or --survivor a|b and only that node's export")
    if args.survivor and args.directory is not None:
        parser.error("a survivor cannot publish a two-node audit. Omit --directory")
    try:
        with destination(args) as path:
            try:
                result = inspect(args)
            except (OSError, LabError, ValueError):
                result = None
            if path:
                check_existing(path)
                publish(path, "\n".join(metrics(args.pair, result)) + "\n", replace=True, mode=0o644)
    except (OSError, LabError, ValueError, RuntimeError):
        print(
            "duet-lab audit-window: cannot lock or publish this textfile. Check paths and ownership.",
            file=sys.stderr,
        )
        return 2
    if result is None:
        print(
            "duet-lab audit-window: validation failed. Check the record, signer, age, key and complete set of sealed ledgers.",
            file=sys.stderr,
        )
        return 2
    counts = result["comparison"]
    matched = counts["matches_client" if args.survivor else "matched"]
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        print(
            "Signature verified for the receipt comparison. Other items and live traffic were not checked."
        )
        message = f"{counts['acknowledged']} acknowledged, {counts['exceptions']} exceptions"
        if args.survivor:
            print(f"{message} on {args.survivor.upper()} alone.")
            print(f"{counts['unobserved'].upper()} was not inspected. This does not authorize promotion.")
        else:
            print(f"{message}, {counts['nodes_disagree']} node differences.")
        if "uncertain" in counts:
            print(
                f"{counts['uncertain']['records']} unresolved attempts require review even when present."
            )
        if not matched:
            print("Hold traffic and review the private ledgers before retrying any request.")
        elif args.survivor:
            print(
                "This export matches the signed client window. Keep traffic closed for operator review."
            )
        else:
            print("Both exports match the signed client window. Operator review is still required.")
    return 0 if matched else 1
