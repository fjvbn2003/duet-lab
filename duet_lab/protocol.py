"""The fixed schema shared by live checks, recorded evidence and the textfile collector."""

import json

from .arena import LabError

TOOLS = {
    "valkey": "valkeyduet",
    "postgres": "pgduet",
    "mariadb": "mariaduet",
    "seaweedfs": "weedduet",
    "clickhouse": "clickduet",
    "etcd": "etcdduet",
}

# The two SQLite components describe artifacts. Transfer checks name endpoints A and B.
ENDPOINTS = {"pgduet", "weedduet", "gitduet", "ociduet", "couchduet", "s3duet", "natsduet"}
COMPONENTS = {
    "sqliteduet": {"receipt", "snapshot"},
}

DRIFT = {
    "gitduet": {"missing_refs", "retained_refs", "different_refs"},
    "ociduet": {"missing_objects"},
    "couchduet": {"conflicts", "pending_docs", "retained_docs"},
    "s3duet": {"pending_objects", "retained_objects", "conflicting_objects"},
    "natsduet": {"pending_messages"},
}

METRICS = {
    "gitduet": DRIFT["gitduet"] | {"source_refs"},
    "ociduet": DRIFT["ociduet"] | {"manifests", "blobs", "total_bytes"},
    "couchduet": DRIFT["couchduet"]
    | {"source_docs", "target_docs", "attachments", "tombstones", "body_bytes"},
    "s3duet": DRIFT["s3duet"] | {"source_objects", "target_objects", "source_bytes"},
    "natsduet": DRIFT["natsduet"] | {"source_messages", "target_messages", "source_bytes"},
    "sqliteduet": {"age_seconds", "snapshot_bytes"},
    "valkeyduet": {"lag_bytes", "local_primary"},
    "pgduet": {"lag_bytes", "retained_wal_bytes"},
    "mariaduet": {"lag_seconds"},
    "weedduet": {"heartbeat_age_seconds"},
    "clickduet": {"lag_seconds", "queue_size", "local_lead"},
    "etcdduet": {"certificate_expiration_timestamp_seconds", "lag_entries", "local_lead"},
}


def per_node(sides, fields):
    return {side + "_" + field for side in sides.split() for field in fields.split()}


# Only known diagnostic codes can become labels or be included in shared reports.
UNAVAILABLE = {"local_unavailable", "peer_unavailable"}
TRANSFER_FAILURES = per_node("source target", "unavailable invalid") | {"timeout"}
REASONS = {
    "gitduet": DRIFT["gitduet"] | {"source_unavailable", "target_unavailable", "source_identity"},
    "ociduet": TRANSFER_FAILURES | DRIFT["ociduet"],
    "couchduet": TRANSFER_FAILURES | {"conflicts", "pending_changes", "retained_docs", "identity_mismatch"},
    "s3duet": TRANSFER_FAILURES | DRIFT["s3duet"],
    "natsduet": TRANSFER_FAILURES
    | {"identity_mismatch", "stream_mismatch", "divergent_messages", "target_ahead", "pending_messages"},
    "sqliteduet": {
        "clock_skew",
        "snapshot_stale",
        "snapshot_invalid",
        "receipt_invalid",
        "deadline_exceeded",
    },
    "pgduet": {"lag_exceeded", "managed_tables_mismatch"}
    | per_node("a b", "unavailable unconfigured node_identity subscription publication triggers slot")
    | per_node("a b", "role_unavailable grant_check unsafe_role unexpected_writer writer_missing")
    | per_node("a b", "app_sessions prepared_transactions drain_check"),
    "weedduet": {
        "a_unavailable",
        "b_unavailable",
        "node_identity",
        "heartbeat_sources",
        "clock_skew",
        "heartbeat_stale",
    },
    "mariaduet": UNAVAILABLE
    | {"node_identity", "lag_exceeded", "history_unknown"}
    | per_node("local peer", "binlog_settings not_configured replication_stopped wrong_source lag_unknown history_lost")
    | per_node("local peer", "writer_missing unexpected_writer writer_unknown conflict_policy"),
    "valkeyduet": UNAVAILABLE
    | {
        "node_identity",
        "split_brain",
        "no_primary",
        "synchronizing",
        "failover_in_progress",
        "writes_blocked",
        "link_down",
        "local_only",
        "unexpected_topology",
        "replication_id_mismatch",
        "lag_exceeded",
        "persistence_error",
        "memory_limit",
    },
    "clickduet": UNAVAILABLE
    | {
        "state_unavailable",
        "state_mismatch",
        "node_identity",
        "split_brain",
        "invalid_roles",
        "epoch_mismatch",
        "keeper_membership",
        "keeper_learner_detached",
        "replica_count",
        "local_replicas_unavailable",
        "peer_replicas_unavailable",
        "lag_exceeded",
        "replica_stats_unavailable",
    },
    "etcdduet": UNAVAILABLE
    | {
        "state_unavailable",
        "certificate_expiring",
        "certificate_unreadable",
        "endpoint_error",
        "cluster_mismatch",
        "node_identity",
        "invalid_roles",
        "leader_mismatch",
        "lag_exceeded",
        "replication_stalled",
        "membership_mismatch",
        "membership_unavailable",
    },
}

# After `etcdduet expand` the check has a third node, "other". Only such a report may use these reasons.
THREE_VOTERS = {"other_unavailable", "peer_port_unreachable", "other_port_unreachable"}


def parse_json(text):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate key")
        return obj

    def invalid(_):
        raise ValueError("non-finite number")

    try:
        return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)
    except (RecursionError, ValueError) as exc:
        raise LabError("Invalid JSON document.") from exc


XA_COUNTS = per_node("local peer", "prepared_xa")
XA_FAULTS = per_node("local peer", "xa_pending xa_unknown")


def valid_xa_samples(nodes, reasons, metrics):
    # A server can answer the replication probe but fail to report its XA list.
    # Only a successful XA query can produce a count, including zero.
    for side in ("local", "peer"):
        key = side + "_prepared_xa"
        pending = side + "_xa_pending" in reasons
        unknown = side + "_xa_unknown" in reasons
        if nodes[side] != (side + "_unavailable" not in reasons):
            return False
        if not nodes[side] or unknown:
            if key in metrics or pending or (unknown and not nodes[side]):
                return False
        elif key not in metrics or pending != (metrics[key] > 0):
            return False
    return True


def validate_check(tool, rc, data, *, check_xa=False):
    """Degraded probes may lack samples. Healthy ones must include every gauge."""
    keys = COMPONENTS.get(tool) or ({"a", "b"} if tool in ENDPOINTS else {"local", "peer"})
    try:
        nodes, reasons, metrics = data["nodes"], data["reasons"], data["metrics"]
        known = REASONS[tool]
        gauges = METRICS[tool]
        xa = tool == "mariaduet" and (
            check_xa or not XA_COUNTS.isdisjoint(metrics) or not XA_FAULTS.isdisjoint(reasons)
        )
        if xa:
            known = known | XA_FAULTS
            gauges = gauges | XA_COUNTS
        if tool == "etcdduet" and "other" in nodes:
            keys, known = keys | {"other"}, known | THREE_VOTERS
        if (
            set(data) == {"schema", "tool", "healthy", "nodes", "reasons", "metrics"}
            and type(data["schema"]) is int
            and data["schema"] == 1
            and data["tool"] == tool
            and rc in (0, 1)
            and data["healthy"] is (rc == 0)
            and isinstance(nodes, dict)
            and set(nodes) == keys
            and all(type(v) is bool for v in nodes.values())
            and (rc or all(nodes.values()))
            and isinstance(reasons, list)
            and bool(reasons) == bool(rc)
            and len(set(reasons)) == len(reasons)
            and set(reasons) <= known
            and isinstance(metrics, dict)
            and set(metrics) <= gauges
            and (rc or set(metrics) == gauges)
            and (rc or not any(metrics[k] for k in DRIFT.get(tool, ())))
            and (
                rc
                or all(
                    metrics.get("source_" + k) == metrics.get("target_" + k)
                    for k in ("messages", "objects", "docs")
                )
            )
            and all(type(v) is int and 0 <= v < 2**64 for v in metrics.values())
            and (not xa or valid_xa_samples(nodes, reasons, metrics))
            and all(metrics.get(k, 0) in (0, 1) for k in ("local_primary", "local_lead"))
        ):
            return data
    except (KeyError, TypeError):
        pass
    raise LabError("Unexpected check response from " + tool)


def observe(tool, rc, text, *, check_xa=False):
    return validate_check(tool, rc, parse_json(text), check_xa=check_xa)
