"""Bridge one check to a Prometheus node_exporter textfile directory."""

import argparse
import fcntl
import os
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from . import checkpoint, tree_check
from .arena import LabError, run
from .arguments import Once
from .ledger import snapshot
from .protocol import COMPONENTS, METRICS, observe
from .report import publish


def options(sub):
    p = sub.add_parser(
        "collect",
        allow_abbrev=False,
        help="publish one read-only check to a node_exporter textfile directory",
    )
    p.add_argument("--directory", action=Once, type=Path, required=True, help="existing textfile directory")
    p.add_argument("--pair", action=Once, required=True, help="stable, non-secret pair label, e.g. west")
    p.add_argument(
        "--deadline", action=Once, type=int, help="whole-command timeout in seconds (default 30)"
    )
    p.add_argument("--pg-config", action=Once, type=Path, help="pgduet connection file (passed before check)")
    p.add_argument(
        "--tree-reference",
        action=Once,
        type=Path,
        metavar="FILE",
        help="also verify a closed directory from weedduet review_tree.py JSON under the same deadline",
    )
    policy = p.add_argument_group("signed weedduet tree reference")
    policy.add_argument(
        "--tree-checkpoint", action=Once, dest="record", type=Path, help="signed checkpoint record"
    )
    policy.add_argument("--item-name", action=Once, help="tree name in the signed checkpoint")
    policy.add_argument("--window", action=Once, help="expected closed window from an independent record")
    checkpoint.trust_options(policy, required=False, age_flag="--max-record-age-seconds")
    p.add_argument("tool", help="path to a Duet executable or its name on PATH")
    p.add_argument("args", nargs=argparse.REMAINDER, help="options for the tool's check command")


HELP = {
    **tree_check.HELP,
    "duet_collector_success": "Whether the last check returned a valid health report.",
    "duet_sample_timestamp_seconds": "Completion time of the last collector attempt in Unix seconds.",
    "duet_healthy": "Whether all configured checks for this pair passed.",
    "duet_component_ok": "Whether this part of the backup or transfer check passed.",
    "duet_sqliteduet_age_seconds": "Seconds since the SQLite snapshot began, floored at zero.",
    "duet_sqliteduet_snapshot_bytes": "Size of the verified SQLite snapshot in bytes.",
    "duet_node_up": "Whether the node answered the read-only probe.",
    "duet_fault": "An active fault reported by the read-only check.",
    "duet_gitduet_source_refs": "Branches and tags advertised by the source.",
    "duet_gitduet_missing_refs": "Source refs missing from the local bare repository.",
    "duet_gitduet_retained_refs": "Branches and tags present only on the target.",
    "duet_gitduet_different_refs": "Common ref names that point to different object IDs.",
    "duet_ociduet_manifests": "Distinct manifests and indexes in the source image graph.",
    "duet_ociduet_blobs": "Distinct blobs in the source image graph.",
    "duet_ociduet_total_bytes": "Combined size of the selected source image graph in bytes.",
    "duet_ociduet_missing_objects": "Objects absent from the target repository by digest.",
    "duet_couchduet_source_docs": "Live documents reported by the source database.",
    "duet_couchduet_target_docs": "Live documents reported by the target database.",
    "duet_couchduet_pending_docs": "Documents eligible for creation or revision advancement.",
    "duet_couchduet_retained_docs": "Live target documents retained after absence or deletion on A.",
    "duet_couchduet_conflicts": "Document IDs requiring manual revision reconciliation.",
    "duet_couchduet_attachments": "Attachments read across both databases.",
    "duet_couchduet_tombstones": "Deleted documents reported across both databases.",
    "duet_couchduet_body_bytes": "Document response bodies read across both databases in bytes.",
    "duet_s3duet_source_objects": "Objects in the selected source prefix.",
    "duet_s3duet_target_objects": "Objects in the selected target prefix.",
    "duet_s3duet_source_bytes": "Combined source object payload size in bytes.",
    "duet_s3duet_pending_objects": "Selected keys missing from the destination.",
    "duet_s3duet_retained_objects": "Selected keys present only on the destination.",
    "duet_s3duet_conflicting_objects": "Common keys with different bodies or selected headers.",
    "duet_natsduet_source_messages": "Messages in the source stream.",
    "duet_natsduet_target_messages": "Messages in the target stream.",
    "duet_natsduet_source_bytes": "Source payloads and message headers in bytes.",
    "duet_natsduet_pending_messages": "Source minus target message count, floored at zero.",
    "duet_pgduet_lag_bytes": "Largest distance from current WAL to confirmed flush across the two slots in bytes.",
    "duet_pgduet_retained_wal_bytes": "Largest distance from current WAL to slot restart LSN in bytes.",
    "duet_mariaduet_lag_seconds": "Larger reported replication delay across the two nodes in seconds.",
    "duet_mariaduet_local_prepared_xa": "Prepared XA transactions reported by the local server.",
    "duet_mariaduet_peer_prepared_xa": "Prepared XA transactions reported by the other server.",
    "duet_valkeyduet_lag_bytes": "Primary replication offset minus replica offset in bytes, floored at zero.",
    "duet_valkeyduet_local_primary": "Whether this node is the primary.",
    "duet_etcdduet_lag_entries": "Lead Raft index minus learner applied index, floored at zero.",
    "duet_etcdduet_local_lead": "Whether this node is the voting member.",
    "duet_etcdduet_certificate_expiration_timestamp_seconds": "Earliest local certificate expiration in Unix seconds.",
    "duet_clickduet_lag_seconds": "Maximum absolute delay across replicated tables in seconds.",
    "duet_clickduet_queue_size": "Total replication queue entries across the two nodes.",
    "duet_clickduet_local_lead": "Whether this server hosts the voting Keeper.",
    "duet_weedduet_heartbeat_age_seconds": "Age of the oldest replicated heartbeat in seconds.",
}


def samples(name, pair, result):
    seen = set()
    for sample in values(name, pair, result):
        metric = sample.split("{", 1)[0]
        if metric not in seen:
            seen.add(metric)
            yield "# HELP %s %s" % (
                metric,
                HELP.get(metric, "Measurement from the read-only replication check."),
            )
            yield "# TYPE %s gauge" % metric
        yield sample


def values(name, pair, result):
    labels = 'tool="%s",pair="%s"' % (name, pair)
    yield "duet_sample_timestamp_seconds{%s} %d" % (labels, time.time())
    yield "duet_collector_success{%s} %d" % (labels, result is not None)
    yield "duet_healthy{%s} %d" % (labels, bool(result and result["healthy"]))
    if result is None:
        return
    for node, up in sorted(result["nodes"].items()):
        if name in COMPONENTS:
            yield 'duet_component_ok{%s,component="%s"} %d' % (labels, node, up)
        else:
            yield 'duet_node_up{%s,node="%s"} %d' % (labels, node, up)
    for fault in sorted(set(result["reasons"])):
        yield 'duet_fault{%s,reason="%s"} 1' % (labels, fault)
    for key, value in sorted(result["metrics"].items()):
        selector = labels
        if name == "weedduet" and key in tree_check.NODE_METRICS:
            key, node = tree_check.NODE_METRICS[key]
            selector += ',node="%s"' % node
        yield "duet_%s_%s{%s} %d" % (name, key, selector, value)


@contextmanager
def tree_audit(args, end):
    """Keep the reference open across both probes and recheck signer policy at publication."""
    required = (
        args.record,
        args.item_name,
        args.window,
        args.allowed_signers,
        args.identity,
        args.max_age_seconds,
    )
    signed = any(x is not None for x in (*required, args.signature, args.revoked_keys))
    if signed:
        checkpoint.require(
            args.tree_reference
            and all(required)
            and args.max_age_seconds > 0
            and checkpoint.label(args.window)
            and checkpoint.label(args.item_name),
            "Incomplete signed tree policy. Check the reference, record, signer, window, item and age limit.",
        )
    if not args.tree_reference:
        yield None
        return
    try:
        with snapshot(args.tree_reference) as stream:
            raw = stream.read(tree_check.MAX_BYTES + 1)
            record = tree_check.reference(raw)
            if signed:
                row = checkpoint.verified_record(args, tree_check.remaining(end))
                checkpoint.check_input(checkpoint.selected(row, args.item_name, "weedduet"), raw, args)
            values, fault = tree_check.scan(args, end, record)
            if signed:
                values["tree_reference_signed"] = 1
            yield values, fault
            if signed:
                current = checkpoint.verified_record(args, tree_check.remaining(end))
                checkpoint.require(current == row, "Signed tree policy changed during the check.")
            tree_check.remaining(end)
    except (OSError, UnicodeError) as exc:
        raise LabError("Cannot read a stable reference and signing policy.") from exc


def collect(args, parser):
    name = Path(args.tool).name
    if name not in METRICS:
        parser.error("specify a Duet executable")
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,62}", args.pair):
        parser.error(
            "pair must be 1 to 63 letters, digits, dots, underscores or dashes, starting with a letter or digit"
        )
    deadline = 30 if args.deadline is None else args.deadline
    if not 1 <= deadline <= 3600:
        parser.error("deadline must be 1 to 3600 seconds")
    if args.pg_config is not None and name != "pgduet":
        parser.error("--pg-config applies to pgduet only")
    if args.tree_reference is not None and name != "weedduet":
        parser.error("--tree-reference applies to weedduet only")
    config = ["--config", str(args.pg_config)] if args.pg_config else []
    target = args.directory / ("duet_%s_%s.prom" % (name, args.pair))
    try:
        lockfile = target.parent / ("." + target.name + ".lock")
        flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(lockfile, flags, 0o600), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                end = time.monotonic() + deadline
                with tree_audit(args, end) as audit:
                    proc = run(
                        [args.tool, *config, "check", "--json", *args.args],
                        purpose=name + " check",
                        timeout=tree_check.remaining(end) if audit else deadline,
                        accept=(0, 1),
                    )
                    result = observe(
                        name, proc.returncode, proc.stdout, check_xa="--check-xa" in args.args
                    )
                    if audit:
                        metrics, fault = audit
                        result["metrics"].update(metrics)
                        if fault:
                            result["healthy"] = False
                            result["reasons"].append(fault)
            except LabError as error:
                print("duet-lab: %s" % error, file=sys.stderr)
                result = None
            text = "\n".join(samples(name, args.pair, result)) + "\n"
            publish(target, text, replace=True, mode=0o644)
    except BlockingIOError:
        parser.error("a collector is already running for this pair")
    except OSError:
        parser.error("cannot publish to the textfile directory")
    if result is None:
        return 2
    return 0 if result["healthy"] else 1
