"""Build the offline field guide from reviewed, commit-bound two-guest trials."""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime

from .arena import LabError
from .portable import prepare
from .protocol import TOOLS, parse_json, validate_check
from .report import ROOT, publish, read_recording
from .sources import client_paths, fetch, read_pins

TRIALS = ROOT / "examples" / "fieldwork.json"
OUTPUT = ROOT / "docs" / "tools.html"
LIVE = {v: k for k, v in TOOLS.items()}
FIELDS = {
    **dict.fromkeys(LIVE, ("split_ms", "rejoined_ms", "reboots")),
    "sqliteduet": ("live_rows", "restored_rows", "snapshot_bytes"),
    "gitduet": ("refs", "retag_blocks", "truncation_blocks"),
    "couchduet": ("documents", "attachment_bytes", "conflicts"),
    "natsduet": ("messages", "resume_at", "pending", "divergent_size"),
    "ociduet": ("blobs", "manifests", "verified_gets"),
    "s3duet": ("objects", "payload_bytes", "conditional_status"),
}


def require(ok):
    if not ok:
        raise LabError("The two-guest trial did not establish all displayed outcomes.")


def metrics(name, report, code=0):
    return validate_check(name, code, report)["metrics"]


def require_audit(name, result, **counts):
    if name != "gitduet":
        require(result.get("source_stopped") is True)
    row = result.get("audit_without_source")
    require(isinstance(row, dict) and set(row) == {"schema", "tool", "verified", "metrics"})
    require(type(row["schema"]) is int and row["schema"] == 1)
    require(row["verified"] is True and row["tool"] == name)
    require(row["metrics"] == counts)
    require(all(type(n) is int and n >= 0 for n in row["metrics"].values()))


def require_flags(row, *fields):
    require(all(row.get(key) is True for key in fields))


def summarize(name, trial, reboot=None):
    if name in LIVE:
        require(trial["engine"] == LIVE[name] and trial["tool"] == name and trial["verified"] is True)
        connected, cut, restored = trial["steps"]
        for row, (phase, a, b) in zip(
            (connected, cut, restored),
            (("connected", "v1", "v1"), ("partitioned", "v2", "v1"), ("reconnected", "v2", "v2")),
        ):
            require((row["phase"], row["a"], row["b"]) == (phase, a, b))
            metrics(name, row["check"], int(a != b))
        require(type(reboot["guests"]) is int and reboot["guests"] == 2 and reboot["tool"] == name)
        require(reboot["source_sha256"] == trial["source_sha256"]["bin/" + name])
        restarts = [x for x in reboot["observations"] if x["event"] in ("reboot_b", "reboot_a")]
        require([x["event"] for x in restarts] == ["reboot_b", "reboot_a"])
        for event in restarts:
            require(event["boot_id_changed"] is True and event["verified"] is True)
            metrics(name, event["check"])
        require(0 <= cut["elapsed_ms"] <= restored["elapsed_ms"])
        return cut["elapsed_ms"], restored["elapsed_ms"], len(restarts)
    if name == "gitduet":
        m = metrics(name, trial["forward"])
        require_flags(
            trial,
            "retag_blocked_without_partial_creation",
            "truncated_bundle_blocked",
            "source_path_detached",
            "standby_bundles_removed",
            "history_repacked",
            "missing_branch_rejected",
            "stale_checkpoint_rejected",
            "https_pull_verified",
        )
        require_audit(name, trial, refs=m["source_refs"])
        return m["source_refs"], 1, 1
    if name == "sqliteduet":
        m = metrics(name, trial["check"])
        require(type(trial["schema"]) is int and trial["schema"] == 2 and trial["single_writer"] == "a")
        require_flags(
            trial,
            "existing_target_refused",
            "truncated_image_refused",
            "sha256_and_hmac_verified",
            "trigger_count_matches",
            "metadata_checked",
            "replayed_challenge_refused",
            "missing_challenge_refused",
            "wrong_version_refused",
            "sidecar_path_refused",
        )
        require(trial["live_rows_at_stop"] >= trial["restored_prefix"])
        return trial["live_rows_at_stop"], trial["restored_prefix"], m["snapshot_bytes"]
    result = trial["result"]
    require(trial["transport"] == "WireGuard")
    m = metrics(name, result["verified"])
    if name == "ociduet":
        require(
            result["reused_previously_uploaded_layer"] is True
            and result["unchanged_target_tag"] is True
            and result["reviewed_tag_moved_and_apply_refused"] is True
        )
        require_audit(
            name, result, blobs=m["blobs"], manifests=m["manifests"], total_bytes=m["total_bytes"]
        )
        require_flags(result, "verified_old_digest_after_tag_moved", "missing_release_rejected")
        require(
            m["blobs"] + m["manifests"]
            == result["independent_gets"]
            == result["archive_members_verified"]
        )
        require(re.fullmatch("[a-f0-9]{64}", result["archive_sha256"]))
        require(result["archive_bytes"] > m["total_bytes"])
        return m["blobs"], m["manifests"], result["independent_gets"]
    require(result["stale_plan_no_writes"] is True)
    if name == "natsduet":
        require(
            result["expected_sequence_enforced"] is True and result["preserved_existing_prefix"] is True
        )
        require_flags(
            result,
            "extra_message_rejected",
            "standby_gap_rejected",
            "preserved_repeated_headers",
            "verified_empty_and_binary_payloads",
        )
        require_audit(name, result, messages=m["target_messages"])
        drift = metrics(name, result["divergent"], 1)
        require(drift["source_messages"] == drift["target_messages"])
        require("divergent_messages" in result["divergent"]["reasons"])
        return (
            m["target_messages"],
            result["restart_sequence"],
            m["pending_messages"],
            drift["source_messages"],
        )
    blocked = metrics(name, result["conflicted"], 1)
    require(result["unrelated_create_blocked"] is True)
    if name == "couchduet":
        require_flags(
            result,
            "exact_original_and_advanced_revision",
            "retained_after_delete",
            "changed_revision_rejected",
            "new_tombstone_rejected",
        )
        # Pair checks count attachments and tombstones on both matching databases.
        require(m["attachments"] % 2 == 0 and m["tombstones"] == 0)
        require_audit(
            name, result, documents=m["target_docs"], attachments=m["attachments"] // 2, tombstones=0
        )
        return m["target_docs"], result["attachment_bytes_verified"], blocked["conflicts"]
    require(
        name == "s3duet"
        and result["conditional_put_rejected"] == 412
        and result["retained_deleted_source_object"] is True
    )
    require_flags(result, "changed_metadata_rejected", "lost_empty_object_rejected")
    require_audit(name, result, objects=m["target_objects"], bytes=m["source_bytes"])
    return m["target_objects"], m["source_bytes"], result["conditional_put_rejected"]


def check_revision(tool, commit):
    if tool not in FIELDS or not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit):
        raise LabError("Choose a known tool and a full commit ID.")


def read_trial(tool, commit):
    check_revision(tool, commit)
    base = "https://raw.githubusercontent.com/fjvbn2003/" + tool + "/" + commit + "/"
    return evidence(tool, commit, lambda path: fetch(base + path))[0]


def report_paths(tool, *, current):
    """Keep the original recordings available at their published paths."""
    folder = "test/results/" if tool in LIVE else "tests/"
    if current:
        folder += "ubuntu/"
    names = ["two-guest.json"]
    if tool in LIVE:
        names.append("rolling-reboot.json")
    if current:
        names.extend({
            "pgduet": ["approved-route.json"],
            "mariaduet": ["prepared-xa.json", "client-reply.json"],
            "clickduet": ["first-start.json"],
            "weedduet": ["quadlet-start.json"],
            "gitduet": ["sha1.json", "sha256.json"],
        }.get(tool, ()))
    return [folder + name for name in names]


def check_reboot(trial, reboot):
    """Follow one value across migration, then each host restart in turn."""
    for key in ("engine", "pinned", "server_version", "source"):
        require(trial[key] == reboot[key])
    require(reboot["post_reboot_promtool"] is True)
    rows = reboot["observations"]
    require([r["event"] for r in rows] == ["migration", "reboot_b", "reboot_a"])
    for i, row in enumerate(rows, 1):
        require(row["verified"] is True and row["read_before_write"] == [f"v{i}"] * 2)
        require(row["read_after_write"] == [f"v{i + 1}"] * 2)
    for row in rows[1:]:
        elapsed = row["ssh_boot_id_observed_ms"]
        require(type(elapsed) is int and elapsed > 0)
    if trial["engine"] == "clickhouse":
        require(reboot["strict_boot"] is True)
    if trial["engine"] == "seaweedfs":
        require(reboot["sync_restarted_with_server"] is True)
    if trial["engine"] == "valkey":
        for row in rows[1:]:
            require(row["automatic_start"] is False and row["manual_unit_start"] is True)


def check_replies(trial, report):
    """Check the single-host t06 exercise separately from the two-guest and XA trials."""
    def valid(ok):
        if not ok:
            raise LabError("The MariaDB client replies do not match the next-key lookups.")

    valid(isinstance(report, dict) and set(report) == {
        "scenario", "engine", "image", "environment", "finished_utc", "files_sha256", "runs",
    })
    valid(report["scenario"] == "t06" and report["image"] == trial["pinned"])
    valid(isinstance(report["engine"], str) and report["engine"].startswith(trial["server_version"] + "-MariaDB-"))
    valid(isinstance(report["environment"], str) and "two containers in one KubeVirt VM" in report["environment"])
    stamp = report["finished_utc"]
    valid(isinstance(stamp, str) and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?\+00:00", stamp
    ))
    try:
        datetime.fromisoformat(stamp)
    except ValueError:
        raise LabError("Invalid completion time for the client log trial.") from None
    files = report["files_sha256"]
    valid(isinstance(files, dict) and set(files) == {"bin/mariaduet", "test/lib.sh", "test/scenarios.sh"})
    valid(all(isinstance(s, str) and re.fullmatch("[0-9a-f]{64}", s) for s in files.values()))
    valid(files["bin/mariaduet"] == trial["source_sha256"]["bin/mariaduet"])
    rows = report["runs"]
    valid(isinstance(rows, list) and len(rows) == 3)
    for row in rows:
        valid(isinstance(row, dict) and set(row) == {
            "last_reply", "reply_bytes", "b_confirmed_keys", "b_read_ms", "total_per_node", "both_read_ms",
            "confirmed_on_a", "confirmed_on_b", "next_key", "next_on_a", "next_on_b", "verified",
        })
        valid(row["verified"] is True and all(type(v) is int and v >= 0 for k, v in row.items() if k != "verified"))
        end = row["last_reply"]
        valid(0 < end < 9000 and row["next_key"] == end + 1)
        valid(row["reply_bytes"] == sum(len(str(key)) + 1 for key in range(1, end + 1)))
        valid(row["b_read_ms"] >= 3000 and row["both_read_ms"] > 0)
        # The exercise says that all keys through the final line were on B before A restarted.
        valid(row["b_confirmed_keys"] == end)
        valid(row["confirmed_on_a"] == row["confirmed_on_b"] == end)
        valid(row["next_on_a"] == row["next_on_b"] in (0, 1))
        valid(row["total_per_node"] == end + row["next_on_a"])


def check_xa_order(trial, report):
    """The same XA branch was visible on both servers before each decision."""
    require(set(report) == {
        "engine", "server_version", "guests", "os", "architecture", "runtime", "transport",
        "image", "source", "source_sha256", "writer_check_source", "writer_check_sha256",
        "collector_source", "collector_sha256", "fixture", "trials",
    })
    for field in ("engine", "server_version", "source", "source_sha256", "os", "runtime", "architecture"):
        require(report[field] == trial[field])
    require(report["image"] == trial["pinned"] and report["transport"] == "WireGuard")
    require(type(report["guests"]) is int and report["guests"] == 2)
    check_revision("mariaduet", report["writer_check_source"])
    require(re.fullmatch("[a-f0-9]{40}", report["collector_source"]))
    require(set(report["collector_sha256"]) == {"duet_lab/collect.py", "duet_lab/protocol.py"})
    for digest in [report["writer_check_sha256"], *report["collector_sha256"].values()]:
        require(re.fullmatch("[a-f0-9]{64}", digest))

    def exact(actual, expected):
        # Distinguish booleans, counts and floats. Reject extra fields such as raw IDs.
        require(json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True))

    def both(value):
        return {"A": value, "B": value}

    times = []

    def stamp(value):
        require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\+00:00", value))
        times.append(datetime.fromisoformat(value))
        return value

    def reading(row, pending, orders):
        probe = dict(
            healthy=not pending,
            reasons=["local_xa_pending", "peer_xa_pending"] if pending else [],
            metrics=dict(lag_seconds=0, local_prepared_xa=pending, peer_prepared_xa=pending),
            collector_exit=pending, collector_success=1, identifier_withheld=True,
        )
        return dict(
            observed_at=stamp(row["observed_at"]), checked_at=stamp(row["checked_at"]),
            read_only=both(True), app_sessions=both(0), orders=both(orders), order_3_error=both(1290),
            prepared=both(pending), writer_none_healthy=both(True), checks=both(probe),
        )

    exact(report["fixture"], dict(
        writer="A", initial_orders=[1], prepared_order=2, attempted_order=3, app_grants=["SELECT", "INSERT"],
    ))
    runs = report["trials"]
    require(isinstance(runs, list) and len(runs) == 2)
    for run, decision in zip(runs, ("ROLLBACK", "COMMIT")):
        orders = [1] if decision == "ROLLBACK" else [1, 2]
        exact(run, dict(
            pending=reading(run["pending"], 1, [1]),
            same_xa_record=True, logical_orders_waiting=1,
            decision=decision, decided_on="A", decided_at=stamp(run["decided_at"]),
            settled=reading(run["settled"], 0, orders),
        ))
    require(all(left < right for left, right in zip(times, times[1:])))


def check_order_route(source, revision, recording):
    """The proxy drill exercises the PostgreSQL probe outside the partition trial."""
    require(recording["source_sha256"] == source)
    runs = recording["runs"]
    require(isinstance(runs, list) and len(runs) == 2)
    for run, major in zip(runs, ("16", "19")):
        require(type(run["guests"]) is int and run["guests"] == 2 and run["probe_location"] == ["a", "b"])
        require(run["pgduet"] == revision)
        require_flags(run, "matches_local", "cleaned")
        result = run["result"]
        require(result["states"] == ["HELD", "OPEN", "HELD", "HELD", "HELD", "HELD", "OPEN", "HELD"])
        require(re.fullmatch(major + r"\.[0-9]+", result["version"]))
        require(result["writers"] == result["direct_rollbacks"] == ["A", "B"])
        require(result["direct_rejections"] == ["42501"] * 5)
        require(result["closed"] == [35] * 5 and all(type(n) is int for n in result["closed"]))
        for suffix in ("a", "b"):
            orders = result["orders_" + suffix]
            require(orders == [1, 2, 3] and all(type(n) is int for n in orders))
            moves = result["moves_" + suffix]
            require(type(moves) is int and moves == 0)
        require(result["foreign_keys_ok"] is True)


def check_dns(row, role, checksum, enabled):
    require(row["source_sha256"] == checksum and row["role"] == role)
    require(row["dns_enabled"] is enabled)
    if not enabled:
        require(row["keeper_named"] is True and row["config_created"] is False)
        for key, expected in (("containers", 0), ("volumes", 0), ("exit_status", 1)):
            require(type(row[key]) is int and row[key] == expected)


def check_sync_case(key, outcome):
    require_flags(outcome, "inspection_read_only", "replacement_blocked", "server_untouched", "marker_unchanged")
    managed = key == "managed"
    require(type(outcome["mount_count"]) is int and outcome["mount_count"] == (0 if managed else 1))
    require(outcome["stopped_sync_removed"] is managed)
    require_flags(outcome, "retry_noop" if managed else "refused")


def check_filer_start(guests):
    """Check both sync units. A missing log is not a clean startup."""
    require(isinstance(guests, dict) and set(guests) == {"a", "b"})
    for row in guests.values():
        require(type(row["activation_lines"]) is int and row["activation_lines"] > 0)
        require(type(row["restarts"]) is int and row["restarts"] >= 0)
        for key in ("local_error", "refused_local", "failed"):
            require(type(row[key]) is int and row[key] == 0)


def check_shutdown(guests):
    """A successful systemctl call alone can hide a killed SeaweedFS server."""
    require(isinstance(guests, dict) and set(guests) == {"a", "b"})
    for guest in guests.values():
        for phase in ("stop1", "stop2", "paired"):
            row = guest[phase]
            require(row["status"] == "success" and row["state"] == "inactive")
            require(type(row["exit"]) is int and row["exit"] == 0)
            require(type(row["ms"]) is int and row["ms"] > 0)
            require(row["signal_timeout"] is False and row["server_timeout"] == 60)
            if phase != "paired":
                require_flags(row, "readback")
                continue
            require(type(row["systemctl_exit"]) is int and row["systemctl_exit"] == 0)
            require(row["systemd_timeout"] == 90)
            require(type(row["starts_logged"]) is int and row["starts_logged"] >= 2)
            require(type(row["stops_logged"]) is int and row["stops_logged"] >= 1)
        failed = guest["forced_exit"]
        require_flags(failed, "volume_kept", "same_server", "wrong_role_refused", "wrong_role_readback")
        require(type(failed["exit"]) is int and failed["exit"] == 137)
        codes = failed["down_exit_codes"]
        require(codes == [1, 1] and all(type(code) is int for code in codes))


def check_git_transport(trial, record, algorithm):
    require(record["format"] == algorithm and record["tool"] == "gitduet")
    require(record["source"] == trial["source_commit"])
    require(record["checked"]["bin/gitduet"] == trial["source_sha256"])
    require(type(record["guests"]) is int and record["guests"] == 2)
    require(type(record["truncated_bundle_rc"]) is int and record["truncated_bundle_rc"] == 1)
    require_flags(
        record, "stale_approval_no_changes", "retag_blocked_without_partial_branch", "source_disconnected",
        "network_disabled_for_audit", "removed_branch_rejected", "verified",
    )
    refs = record["audit"]["refs"]
    require(type(refs) is int and refs > 0)
    for key in ("initial", "advanced"):
        require(record[key] == dict(different_refs=0, missing_refs=0, retained_refs=0, source_refs=refs))
        require(all(type(value) is int for value in record[key].values()))


def evidence(tool, commit, read, *, current=False):
    """Validate the two-guest reports against files from the same immutable tree."""
    check_revision(tool, commit)
    paths = report_paths(tool, current=current)
    reports = {}

    def report(path):
        raw = read(path)
        reports[path] = hashlib.sha256(raw).hexdigest()
        return parse_json(raw.decode("utf-8"))

    try:
        trial = report(paths[0])
        source = trial["source_sha256"]
        if current or tool not in LIVE:
            require(type(trial["guests"]) is int and trial["guests"] == 2)
        if tool not in LIVE:
            source = {"bin/" + tool: source}
        require(isinstance(source, dict) and set(source) == client_paths(tool, probe=current))
        for path, expected in source.items():
            if hashlib.sha256(read(path)).hexdigest() != expected:
                raise LabError("Trial digest does not match the source at this revision.")
        reboot = report(paths[1]) if tool in LIVE else None
        if current and tool in LIVE:
            check_revision(tool, trial["source"])
            check_reboot(trial, reboot)
            if tool == "pgduet":
                require(reboot["sql_sha256"] == source["sql/pgduet.sql"])
                check_order_route(source, trial["source"], report(paths[2]))
            elif tool == "mariaduet":
                check_xa_order(trial, report(paths[2]))
                check_replies(trial, report(paths[3]))
            elif tool == "clickduet":
                dns = report(paths[2])
                require(dns["source"] == trial["source"])
                for phase, enabled in (("before", False), ("after", True)):
                    for host, role in (("a", "lead"), ("b", "follow")):
                        check_dns(dns[phase][host], role, source["bin/clickduet"], enabled)
            elif tool == "weedduet":
                startup = report(paths[2])
                require(startup["source"] == trial["source"] and startup["tool"] == tool)
                checks = startup["checks"]
                require(checks["version"] == source["bin/weedduet"])
                require(type(checks["guests"]) is int and checks["guests"] == 2)
                for key in ("legacy", "mount", "managed"):
                    check_sync_case(key, checks["cases"][key])
                require(startup["shutdown"]["version"] == source["bin/weedduet"])
                check_shutdown(startup["shutdown"]["guests"])
                require(startup["local_start"]["version"] == source["bin/weedduet"])
                check_filer_start(startup["local_start"]["guests"])
        if current and tool == "gitduet":
            check_revision(tool, trial["source_commit"])
            for path, algorithm in zip(paths[1:], ("sha1", "sha256")):
                check_git_transport(trial, report(path), algorithm)
        values = summarize(tool, trial, reboot)
        row = dict(
            commit=commit,
            guests=2,
            source_sha256=source["bin/" + tool],
            observed_at=trial["observed_at"],
            facts=dict(zip(FIELDS[tool], values)),
        )
        return row, source, reports
    except (TypeError, KeyError, ValueError) as exc:
        raise LabError("Invalid two-guest result for " + tool) from exc


def validate_trials(rows):
    try:
        require(isinstance(rows, dict) and set(rows) == set(FIELDS))
        for name, row in rows.items():
            require(set(row) == {"guests", "source_sha256", "observed_at", "commit", "facts"})
            check_revision(name, row["commit"])
            require(type(row["guests"]) is int and row["guests"] == 2)
            require(re.fullmatch("[a-f0-9]{64}", row["source_sha256"]))
            require(datetime.fromisoformat(row["observed_at"]).utcoffset() is not None)
            facts = row["facts"]
            require(isinstance(facts, dict) and set(facts) == set(FIELDS[name]))
            require(all(type(n) is int and 0 <= n < 2**53 for n in facts.values()))
    except (TypeError, ValueError, KeyError) as exc:
        raise LabError("Invalid field guide data.") from exc


def validate(rows):
    """The field guide always replays its original source selections."""
    validate_trials(rows)
    pins = read_pins(ROOT / "engines.lock.json")
    for name, engine in LIVE.items():
        pin, row = pins[engine], rows[name]
        require(pin["commit"] == row["commit"] and pin["files"]["bin/" + name] == row["source_sha256"])


def guide_template(name):
    """Embed shared styles and the project picker for portable, offline pages."""
    directory = ROOT / "duet_lab"
    template = (directory / name).read_text(encoding="utf-8")
    for marker, filename in (
        ("@@GUIDE_CSS@@", "guide.css"),
        ("@@NARROW_CSS@@", "guide-narrow.css"),
        ("@@PICKER_JS@@", "picker.js"),
    ):
        require(template.count(marker) == 1)
        template = template.replace(marker + "\n", (directory / filename).read_text(encoding="utf-8"))
    return template


def render(rows):
    validate(rows)
    from . import copies

    example = read_recording(copies.EXAMPLE)
    copies.replay(example)
    page = guide_template("catalog.html")
    for key, filename in (("@@COPY_SCRIPT@@", "copy-panel.js"), ("@@COPY_STYLE@@", "copy-panel.css")):
        require(page.count(key) == 1)
        page = page.replace(key + "\n", (ROOT / "duet_lab" / filename).read_text(encoding="utf-8"))
    page = prepare(page, portable_links=True).replace(
        "@@COPY_DATA@@", json.dumps(example["receipts"], sort_keys=True).replace("<", "\\u003c")
    )

    return page.replace("@@RECORDS@@", json.dumps(rows, sort_keys=True).replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--verify", action="store_true", help="check all referenced files against GitHub")
    choice.add_argument(
        "--refresh", nargs=2, metavar=("TOOL", "COMMIT"), help="replace a reviewed record from GitHub"
    )
    choice.add_argument("--build", action="store_true", help="regenerate docs/tools.html offline")
    args = parser.parse_args()
    rows = read_recording(TRIALS)
    if args.refresh:
        tool, commit = args.refresh
        rows[tool] = read_trial(tool, commit)
    page = render(rows)
    if args.refresh:
        publish(TRIALS, json.dumps(rows, indent=2, sort_keys=True) + "\n", replace=True, mode=0o644)
    if args.build or args.refresh:
        publish(OUTPUT, page, replace=True, mode=0o644)
    elif OUTPUT.read_text(encoding="utf-8") != page:
        raise LabError("The published field guide differs. Review the inputs and run with --build.")
    if args.verify:
        for tool, r in rows.items():
            if read_trial(tool, r["commit"]) != r:
                raise LabError("Field guide mismatch for " + tool)
            print(tool, r["commit"], "verified")


if __name__ == "__main__":
    try:
        main()
    except (LabError, OSError, ValueError) as exc:
        sys.exit(str(exc))
