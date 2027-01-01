"""Read the archived trials before drawing any of the five handovers."""

import json
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from .. import fieldnotes, receipts, route
from ..sources import ROOT, require

KST = timezone(timedelta(hours=9))
ARCHIVE = ROOT / "examples/upgrade-rc2.json"
TRIAL_SHA256 = "12c13da0ed76ee01d059e95bb17b3e9281b6a3da9724de95d0c86c57855d7ddf"


def installation(pair):
    """Preserve the two different moments with the same selected clients."""
    before = ["RC2", "RC2"]
    during = ["RC2", "candidate"]
    stages = pair["selections"]
    require(
        pair["guests"] == 2
        and pair["selection_only"] is True
        and pair["synthetic"] is True
        and pair["pgduet_version_both"] == "0.1.0"
        and [entry["selected"] for entry in stages]
        == [before, during, ["candidate", "candidate"], during, before],
        "Review the client selections before updating the two handover notes.",
    )
    observed = [datetime.fromisoformat(entry["checked"]) for entry in stages]
    require(all(t.utcoffset() is not None for t in observed), "Missing time zone in the change log.")
    times = [t.astimezone(KST) for t in observed]
    require(
        all(t.date() == times[0].date() and not t.microsecond for t in times)
        and all(a < b for a, b in zip(times, times[1:])),
        "Check the day and ordering of the five handover readings.",
    )
    versions = {
        "client": "pgduet " + pair["pgduet_version_both"],
        "date_kst": times[0].date().isoformat(),
        "selected_kst": [
            [time.strftime("%H:%M:%S"), *entry["selected"]] for time, entry in zip(times, stages)
        ],
        "tools_tar_sha256": pair["archive_sha256"],
    }
    backups = pair["restores"]
    orders = {
        "acknowledged": backups[0]["acknowledged"],
        "restored": [r["restored"] for r in backups],
        "integrity": [r["integrity"] for r in backups],
        "replay_refused": backups[0]["replay_refused"],
        "published_on_replay": backups[0]["published"],
    }
    require(
        orders["acknowledged"] == [42, 43]
        and orders["restored"] == [[42], [42, 43], [42, 43]]
        and orders["integrity"] == ["ok"] * 3
        and orders["replay_refused"] is True
        and orders["published_on_replay"] == 0,
        "Repeat the restore and compare orders before changing the exercise.",
    )
    return versions, orders


def postgres():
    sample = json.loads((route.EXAMPLE / "observed.json").read_bytes())
    route.validate(sample)
    index = 3  # A has returned. Routing is held but the same login can still insert.
    require(route.ROUTE[index] == route.PERMISSION[index] == "A", "Review step four of the proxy drill.")
    return [
        {
            "postgres": run["version"],
            "scene": index + 1,
            "via_proxy": run["states"][index],
            "target": route.ROUTE[index],
            "connections_closed": run["closed"][route.SAMPLES[index]],
            "direct_rollbacks": run["direct_rollbacks"],
        }
        for run in sample["runs"]
    ]


def files():
    # The name lookup failure was on one host. Do not combine it with the two-host run.
    gap, _ = fieldnotes.partition_records()
    case = gap["reproduction"]["named"]
    missing = case["a_get_404_for_b"]
    require(
        gap["version"] == "3.85"
        and gap["attempts"]["files_per_site"] == 50
        and gap["attempts"]["wait_seconds"] == 120
        and missing == case["a_distinct_b_ids_with_lookup_failure"] == [28, *range(33, 51)]
        and (case["files_a"], case["files_b"]) == (81, 100),
        "Review the two GET results for file 28 and the other missing paths.",
    )
    return {
        "seaweedfs": gap["version"],
        "expected": gap["attempts"]["distinct_paths"],
        "after_seconds": gap["attempts"]["wait_seconds"],
        "a": case["files_a"],
        "b": case["files_b"],
        "a_get_404_for_b": missing,
        "paths_with_lookup_error": len(case["a_distinct_b_ids_with_lookup_failure"]),
    }


def payments():
    result, lines = receipts.observe()
    return {
        **{name: result[name] for name in ("acknowledged", "nodes_disagree", "exceptions")},
        "columns": lines[0].split("\t"),
        "rows": [line.split("\t") for line in lines[1:]],
    }


def records():
    raw = ARCHIVE.read_bytes()
    require(sha256(raw).hexdigest() == TRIAL_SHA256, "Review the archived installation trial.")
    return (*installation(json.loads(raw)), postgres(), files(), payments())
