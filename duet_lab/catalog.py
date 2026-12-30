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
from .sources import fetch, read_pins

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


def evidence(tool, commit, read):
    """Validate the two-guest reports against files from the same immutable tree."""
    check_revision(tool, commit)
    folder = "test/results/" if tool in LIVE else "tests/"
    reports = {}

    def report(name):
        path = folder + name
        raw = read(path)
        reports[path] = hashlib.sha256(raw).hexdigest()
        return parse_json(raw.decode("utf-8"))

    try:
        trial = report("two-guest.json")
        source = trial["source_sha256"]
        if tool in LIVE:
            require(
                set(source)
                == ({"bin/" + tool, "sql/pgduet.sql"} if tool == "pgduet" else {"bin/" + tool})
            )
        else:
            require(type(trial["guests"]) is int and trial["guests"] == 2)
            source = {"bin/" + tool: source}
        for path, expected in source.items():
            if hashlib.sha256(read(path)).hexdigest() != expected:
                raise LabError("Trial digest does not match the source at this revision.")
        reboot = report("rolling-reboot.json") if tool in LIVE else None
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
    page = prepare(page).replace(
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
