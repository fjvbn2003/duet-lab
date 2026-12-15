"""Recompute the three interrupted-writer comparisons offline from synthetic application receipts."""

import argparse
import hashlib
import json
import secrets
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from . import ledger, tree_check
from .arena import LabError
from .recovery_view import exact
from .report import ROOT, read_recording
from .sources import read_pins

SAMPLE = ROOT / "examples/isolated-writer.json"
STEPS = (
    "start",
    "baseline",
    "split",
    "killed",
    "fenced",
    "observed",
    "back",
    "recovered",
    "repaired",
    "rejoined",
    "verified",
)
BOOT = {
    "postgres": dict(grant_survived_boot=True, privilege_revoked_before_reconnect=True),
    "mariadb": dict(read_only_at_restart=True),
    "seaweedfs": dict(writer_key_rotated=True, old_key_status=403),
}
PREFIX = "/buckets/orders"


def require(value):
    if not value:
        raise ValueError


def sha(data):
    return hashlib.sha256(data).hexdigest()


def timestamp(value):
    stamp = datetime.fromisoformat(value)
    require(stamp.utcoffset() == timedelta(0))
    return stamp


def payloads(total):
    for index in range(1, total + 1):
        yield f"tx-{index:08d}", f"v{index}".encode("ascii")


def reference(total):
    # Independent reconstruction of the weedduet-tree-v1 wire format for this flat fixture.
    rows = [["root", PREFIX]]
    size = 0
    for name, data in payloads(total):
        rows.append(["file", PREFIX + "/" + name, len(data), sha(data)])
        size += len(data)
    encoded = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows)
    return dict(
        schema=1,
        path=PREFIX,
        files=total,
        directories=0,
        bytes=size,
        tree_sha256=sha(b"weedduet-tree-v1\n" + encoded.encode("ascii")),
    )


def comparison(engine, stage, total, hashes):
    """Rebuild the exports, then feed real, freshly sealed inputs to the operator tools."""
    single = stage == "halted"
    counts = {"client": total, "b": 2} if single else {"client": total, "a": total, "b": total}
    key = secrets.token_bytes(32)
    window = "closed" + str(total)
    with tempfile.TemporaryDirectory() as scratch:
        files = {}
        for role, size in counts.items():
            rows = "".join(f"{name}\t{sha(data)}\n" for name, data in payloads(size)).encode("ascii")
            hashes["client" + str(total) if role == "client" else stage + "-" + role] = sha(rows)
            raw = Path(scratch) / role
            raw.write_bytes(rows)
            files[role] = raw.with_suffix(".ledger")
            digest = ledger.seal(raw, files[role], key, engine, window, role, size)
            if role == "client":
                pin = digest
        if single:
            result = ledger.inspect_survivor(
                files["client"], "b", files["b"], key, engine, window, client_sha256=pin
            )
            require(result["b"]["missing"] == result["exceptions"] == 10 and not result["matches_client"])
        else:
            result = ledger.reconcile(files, key, engine, window, client_sha256=pin)
            require(result["matched"] and result["exceptions"] == 0)
        return dict(report=result, exit_code=int(single))


def trial(engine, pin, ref):
    hashes = {}
    survivor = comparison(engine, "halted", 12, hashes)
    rejoined = comparison(engine, "rejoined", 12, hashes)
    final = comparison(engine, "handover", 13, hashes)
    closed = dict(writer="none", rejected_on=["a", "b"])
    events = [
        dict(event="baseline", acknowledged=2, full_reads=[2, 2], writer="a", rejected_on=["b"]),
        dict(event="partition", acknowledged=12, full_reads=[12, 2], writer="a", rejected_on=["b"]),
        dict(event="halted", writer="none", rejected_on=["b"], **survivor),
        dict(event="recovered_in_isolation", full_reads=[12, 2], **closed, **BOOT[engine]),
    ]
    if engine == "seaweedfs":
        events.append(
            dict(
                event="restored_after_gap",
                path=PREFIX,
                **closed,
                both_sync_stopped=True,
                full_reads_before=[12, 2],
                signed_reads_after=[12, 12],
                source_to_target="a_to_b",
                approved_files=10,
                copied_files=10,
                copied_bytes=ref["bytes"] - reference(2)["bytes"],
                second_apply_copies=0,
                tree_sha256=ref["tree_sha256"],
            )
        )
    events.extend(
        [
            dict(event="rejoined", **closed, **rejoined),
            dict(event="handover", writer="b", rejected_on=["a"], **final),
        ]
    )
    tool = pin["tool"]
    record = dict(
        tool=tool,
        commit=pin["commit"],
        source_sha256=pin["files"]["bin/" + tool],
        exports_sha256=hashes,
        observations=events,
    )
    if engine == "postgres":
        record["sql_sha256"] = pin["files"]["sql/pgduet.sql"]
    return record


def probes(data, stamps):
    rows = data["probes"]
    require(len(rows) == 3)
    times = [timestamp(r["at"]) for r in rows]
    require(stamps["recovered"] < times[0] < times[1] < times[2] < stamps["repaired"])
    require(times[2] - times[0] >= timedelta(seconds=419))
    counts = {name: 0 for name in tree_check.DIFFERENCES}
    for row in rows:
        age = row["heartbeat_age_seconds"]
        require(type(age) is int and 0 <= age <= 10)
        require(
            exact(
                row,
                dict(
                    at=row["at"],
                    check_exit=0,
                    healthy=True,
                    heartbeat_age_seconds=age,
                    verify_exit=1,
                    counts=dict(counts, only_a=10, files_a=12, files_b=2),
                ),
            )
        )

    scans = data["collector"]
    require(set(scans) == {"before", "after", "stale", "final"})
    before, after, stale, final = (
        timestamp(scans[phase]["at"]) for phase in ("before", "after", "stale", "final")
    )
    require(times[0] < before < stamps["repaired"] < after < stamps["verified"] < stale < final)
    for phase, data_row in scans.items():
        count = 13 if phase == "final" else 12
        ref = f"closed{count}"
        expected = data["references"][ref]
        if phase == "before":
            response = dict(files_a=12, files_b=2, counts=dict(counts, only_a=10))
        elif phase == "stale":
            require(data["references"]["closed13"]["bytes"] > expected["bytes"])
            response = dict(error="read_budget")
        else:
            response = dict(
                files_a=count, files_b=count, counts=counts, tree_sha256=expected["tree_sha256"]
            )
        code = int(phase in ("before", "stale"))
        results, fault = tree_check.outcome(code, response, expected)
        age = data_row["metrics"]["weedduet_heartbeat_age_seconds"]
        require(type(age) is int and 0 <= age <= 10)
        metrics = dict(
            collector_success=1,
            healthy=1 - code,
            node_up_a=1,
            node_up_b=1,
            weedduet_heartbeat_age_seconds=age,
        )
        if fault:
            metrics["fault"] = fault
        for name, value in results.items():
            normalized = (
                "_".join(tree_check.NODE_METRICS[name]) if name in tree_check.NODE_METRICS else name
            )
            metrics["weedduet_" + normalized] = value
        require(
            exact(
                data_row,
                dict(
                    at=data_row["at"],
                    check_healthy=True,
                    exit_code=code,
                    promtool=True,
                    reference=ref,
                    metrics=metrics,
                ),
            )
        )


def replay(data):
    """Validate a fixed lab recording. Never read deployment addresses or credentials from the record."""
    pins = read_pins(ROOT / "engines.lock.json")
    try:
        require(
            set(data)
            == {
                "schema",
                "environment",
                "isolation",
                "timeline",
                "code",
                "runs",
                "references",
                "probes",
                "collector",
            }
        )
        require(exact(data["schema"], 1))
        require(
            exact(
                data["environment"],
                dict(
                    guests=2,
                    separate_workers=True,
                    os="Rocky Linux 9.8",
                    runtime="rootless Podman 5.8.2",
                    transport="WireGuard",
                    selinux="Enforcing",
                    supervisor="none",
                ),
            )
        )
        require(
            exact(
                data["isolation"],
                dict(
                    containers_killed=4,
                    vmi_absent=True,
                    launcher_absent=True,
                    old_disk_reused=True,
                    containers_running_on_boot=0,
                ),
            )
        )
        require(set(data["timeline"]) == set(STEPS))
        stamps = {step: timestamp(data["timeline"][step]) for step in STEPS}
        require(all(stamps[a] < stamps[b] for a, b in zip(STEPS, STEPS[1:])))
        require(set(data["code"]) == {"ledger", "tree_check", "collect"})
        for checksum in data["code"].values():
            ledger.check_pin(checksum)
        require(exact(data["references"], {f"closed{i}": reference(i) for i in (12, 13)}))
        probes(data, stamps)
        require(set(data["runs"]) == set(BOOT))
        cases = {}
        for engine in BOOT:
            row = data["runs"][engine]
            require(exact(row, trial(engine, pins[engine], data["references"]["closed12"])))
            events = row["observations"]
            report = events[2]["report"]
            cases[engine] = dict(
                acknowledged=report["acknowledged"],
                survivor=report["b"]["records"],
                missing=report["b"]["missing"],
                rejoined=events[-2]["report"]["a"]["records"],
                final=events[-1]["report"]["b"]["records"],
            )
        return cases
    except (AttributeError, ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
        raise LabError("The interrupted writer recording failed its offline checks.") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print counts as JSON")
    args = parser.parse_args()
    cases = replay(read_recording(SAMPLE))
    if args.json:
        print(json.dumps(cases, sort_keys=True))
        return
    print("Offline replay         Client    B alone    Missing    Rejoined A/B    After B write A/B")
    for engine, r in cases.items():
        print(
            (
                "{:20} {acknowledged:8} {survivor:10} {missing:10} {rejoined:10}/{rejoined} {final:16}/{final}"
            ).format(engine, **r)
        )
    print("An isolated peer missed ten receipts. Each pair was reconciled before the operator opened B.")
    print("SeaweedFS needed ten reviewed copies despite a recent heartbeat.")


if __name__ == "__main__":
    try:
        main()
    except (LabError, OSError) as exc:
        sys.exit(str(exc))
