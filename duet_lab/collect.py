"""Bridge one check to a Prometheus node_exporter textfile directory."""

import argparse
import fcntl
import os
import re
import sys
import time
from pathlib import Path

from .arena import LabError, run
from .protocol import COMPONENTS, METRICS, observe
from .report import publish


def options(sub):
    p = sub.add_parser("collect", help="publish one read-only check to a node_exporter textfile directory")
    p.add_argument("--directory", type=Path, required=True, help="existing textfile directory")
    p.add_argument("--pair", required=True, help="stable, non-secret pair label, e.g. west")
    p.add_argument("--deadline", type=int, default=30, help="whole-command timeout in seconds (default 30)")
    p.add_argument("--pg-config", type=Path, help="pgduet connection file (passed before check)")
    p.add_argument("tool", help="path to a Duet executable or its name on PATH")
    p.add_argument("args", nargs=argparse.REMAINDER, help="options for the tool's check command")


HELP = {
    "duet_collector_success": "Whether the last check returned a valid health report.",
    "duet_sample_timestamp_seconds": "Completion time of the last collector attempt in Unix seconds.",
    "duet_healthy": "Whether all configured checks for this pair passed.",
    "duet_component_ok": "Whether this part of the backup or transfer check passed.",
    "duet_sqliteduet_age_seconds": "Seconds since the SQLite snapshot began, floored at zero.",
    "duet_sqliteduet_snapshot_bytes": "Size of the verified SQLite snapshot in bytes.",
    "duet_node_up": "Whether the node answered the read-only probe.",
    "duet_fault": "An active fault reported by the replication check.",
    "duet_pgduet_lag_bytes": "Largest distance from current WAL to confirmed flush across the two slots in bytes.",
    "duet_pgduet_retained_wal_bytes": "Largest distance from current WAL to slot restart LSN in bytes.",
    "duet_mariaduet_lag_seconds": "Larger reported replication delay across the two nodes in seconds.",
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
        yield "duet_%s_%s{%s} %d" % (name, key, labels, value)


def collect(args, parser):
    name = Path(args.tool).name
    if name not in METRICS:
        parser.error("specify a Duet executable")
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,62}", args.pair):
        parser.error(
            "pair must be 1 to 63 letters, digits, dots, underscores or dashes, starting with a letter or digit"
        )
    if not 1 <= args.deadline <= 3600:
        parser.error("deadline must be 1 to 3600 seconds")
    if args.pg_config is not None and name != "pgduet":
        parser.error("--pg-config applies to pgduet only")
    config = ["--config", str(args.pg_config)] if args.pg_config else []
    target = args.directory / ("duet_%s_%s.prom" % (name, args.pair))
    try:
        lockfile = target.parent / ("." + target.name + ".lock")
        flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(lockfile, flags, 0o600), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                proc = run(
                    [args.tool, *config, "check", "--json", *args.args],
                    purpose=name + " check",
                    timeout=args.deadline,
                    accept=(0, 1),
                )
                result = observe(name, proc.returncode, proc.stdout)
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
