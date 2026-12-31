"""Build an offline operator exercise from two-node drills at the reviewed revisions."""

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime

from . import incident
from .arena import LabError
from .portable import prepare
from .protocol import TOOLS, parse_json
from .recovery_view import exact
from .report import ROOT, publish, read_recording
from .sources import fetch, read_pins

PINS = ROOT / "engines.lock.json"
RECORDS = ROOT / "examples/handovers.json"
PAGE = ROOT / "docs/manual.html"
FILES = {
    "valkey": "manual-recovery",
    "etcd": "manual-recovery",
    "clickhouse": "manual-recovery",
    "postgres": "application-writer",
    "mariadb": "application-writer",
    "seaweedfs": "s3-access",
}


def require(test):
    if not test:
        raise ValueError


def observed(record, **expected):
    require(isinstance(record, dict))
    for field, value in expected.items():
        require(exact(record[field], value))


def timestamp(value):
    stamp = datetime.fromisoformat(value)
    require(stamp.utcoffset() is not None)
    return stamp


def fenced(engine, trial, digest):
    observed(
        trial,
        schema=1,
        engine=engine,
        guests=2,
        separate_workers=True,
        transport="WireGuard",
        supervisor="none",
        tool=TOOLS[engine],
    )
    times = []
    first, current = trial["drills"]
    # The first etcd drill ran before a Podman compatibility fix. The last
    # drill must match the executable in the pin. Keep both measurements.
    observed(current, source_sha256=digest)
    require(timestamp(first["killed"]) < timestamp(current["killed"]))
    for run in (first, current):
        require(re.fullmatch("[0-9a-f]{64}", run["source_sha256"]))
        rows = run["observations"]
        names = [
            "baseline",
            "connected",
            "writer_halted",
            "missing_approval",
            "review",
            "manual_confirmation",
            "power_return",
        ]
        if engine == "valkey":
            names.append("old_primary_inspection")
        names += ["manual_rejoin", "post_rejoin", "post_write"]
        require([row["step"] for row in rows] == names)
        phases = {row["step"]: row for row in rows}
        order = [timestamp(row["at"]) for row in rows]
        require(order == sorted(order))
        require(order[1] <= timestamp(run["killed"]) <= timestamp(run["power_off_verified"]) <= order[2])
        for step, writer, number in (
            ("baseline", "a", 1),
            ("post_rejoin", "b", 2),
            ("post_write", "b", 3),
        ):
            observed(
                phases[step],
                writer=writer,
                role_and_health_checked_both=True,
                verified_both=True,
                matched_values_per_node=number,
            )
        observed(phases["connected"], plan_refused=True, role_unchanged=True)
        observed(
            phases["writer_halted"],
            role_unchanged=True,
            still_readable=True,
            check_exit=1,
            peer_unavailable=True,
        )
        observed(phases["missing_approval"], promotion_refused=True, role_unchanged=True)
        observed(phases["review"], role_unchanged=True)
        confirmed = phases["manual_confirmation"]
        observed(
            confirmed,
            original_writer_off=True,
            operator_confirmed=True,
            prior_values_retained=1,
            new_value_acknowledged=True,
        )
        observed(phases["power_return"], stale_containers_running=0)
        if engine == "valkey":
            observed(phases["old_primary_inspection"], published_ports=0, old_value_retained=True)
        for seconds in (confirmed["confirmation_to_new_write_s"], phases["manual_rejoin"]["elapsed_s"]):
            require(type(seconds) in (int, float) and math.isfinite(seconds) and 0 < seconds < 86400)
        times.append(confirmed["confirmation_to_new_write_s"])
    return {"matched": 3, "writes": times}


def databases(engine, trial, pin, digest):
    observed(trial, schema=1)
    runs = trial["observations_by_run"]
    maria = engine == "mariadb"
    require(len(runs) == (2 if maria else 1))
    for i, run in enumerate(runs):
        observed(
            run, engine=engine, tool=TOOLS[engine], guests=2, transport="WireGuard", source_sha256=digest
        )
        require(timestamp(run["started"]) < timestamp(run["finished"]))
        if not maria:
            observed(run, sql_sha256=pin["files"]["sql/pgduet.sql"])
        elif i:
            observed(run, quadlet=True, new_container=True)
        names = ["freeze", "first_write", "incorrect_expectation"]
        if maria:
            names.append("isolated_writer")
        names += ["partition", "reconnected", "operator_handoff"]
        if maria:
            names += ["restart", "after_restart"]
        require([row["event"] for row in run["observations"]] == names)
        phases = {row["event"]: row for row in run["observations"]}
        for name, expected in (
            ("freeze", "none"),
            ("first_write", "a"),
            ("reconnected", "none"),
            ("operator_handoff", "b"),
        ):
            observed(phases[name], healthy=True, verified=True, writer=expected)
        observed(phases["freeze"], insert_denied=["a", "b"])
        observed(phases["first_write"], insert_denied=["b"], rows=[1, 1])
        observed(phases["incorrect_expectation"], specified_writer="b", actual_writer="a")
        observed(
            phases["partition"],
            health_exit=1,
            insert_denied=["b"],
            old_writer_revoked=True,
            frozen_nodes=["a", "b"],
            rows=[1, 1],
        )
        observed(phases["operator_handoff"], insert_denied=["a"], rows=[2, 2])
        if maria:
            observed(phases["restart"], writer="none", verified=True, healthy=True)
            observed(phases["after_restart"], insert_denied=["a", "b"], rows=[2, 2])
    return {"matched": 2}


def gateways(trial, digest):
    observed(trial, guests=2, tool="weedduet", source_sha256=digest, transport="WireGuard")
    require(timestamp(trial["started"]) < timestamp(trial["finished"]))
    steps = trial["steps"]
    expect = (
        "configured before partition restored verified s3duet restored quadlet policy_edit "
        "restored verified approved_file_restored verified frozen verified handoff"
    ).split()
    require([step["event"] for step in steps] == expect)
    for step in steps:
        if step["event"] == "verified":
            observed(step, filer_byte_comparison=True)
        elif step["event"] in ("before", "restored"):
            observed(step, signed_reads_verified=True, read_only_rejected=["PUT", "DELETE"])
    phases = {step["event"]: step for step in steps}
    observed(
        phases["configured"],
        unauthenticated_root=[403, 403],
        access=["read-write", "read-only"],
        distinct_credentials=True,
        ro_mounts=True,
    )
    observed(
        phases["partition"],
        writer_put=200,
        reader_get_previous=200,
        reader_get_new=404,
        reader_put=403,
        reader_delete=403,
        check_exit=1,
    )
    observed(phases["s3duet"], status=0, requested_page_size=1)
    observed(phases["quadlet"], policy_enforced=True)
    observed(phases["policy_edit"], unit_start_refused=True, server_absent=True)
    observed(phases["approved_file_restored"], policy_enforced=True)
    observed(phases["frozen"], writer_key_revoked=True, put=[403, 403], delete=[403, 403])
    observed(
        phases["handoff"],
        access=["read-only", "read-write"],
        revoked_old_keys=2,
        reader_put=403,
        reader_delete=403,
        writer_put=200,
        matching_objects=[3, 3],
    )
    return {"matched": 3}


def summarize(records):
    pins = read_pins(PINS)
    cases = {}
    try:
        require(isinstance(records, dict) and set(records) == set(TOOLS))
        for engine, tool in TOOLS.items():
            pin = pins[engine]
            digest = pin["files"]["bin/" + tool]
            row = records[engine]
            if engine == "seaweedfs":
                facts = gateways(row, digest)
            elif engine in ("postgres", "mariadb"):
                facts = databases(engine, row, pin, digest)
            else:
                facts = fenced(engine, row, digest)
            cases[engine] = dict(facts, tool=tool, commit=pin["commit"], file=FILES[engine])
    except (AttributeError, ValueError, KeyError, IndexError, TypeError, OverflowError) as exc:
        raise LabError("The records do not establish all six operator decisions.") from exc
    return cases


def verify(records):
    cases = summarize(records)
    pins = read_pins(PINS)
    for engine, case in cases.items():
        base = "https://raw.githubusercontent.com/fjvbn2003/{tool}/{commit}/".format(**case)
        raw = fetch(base + "test/results/" + case["file"] + ".json")
        if not exact(records[engine], parse_json(raw.decode("utf-8"))):
            raise LabError("The drill record differs for " + engine)
        for path, digest in pins[engine]["files"].items():
            if hashlib.sha256(fetch(base + path)).hexdigest() != digest:
                raise LabError("Source hash mismatch for " + engine)
        print(engine, case["commit"], "verified")


def render(records):
    cases = summarize(records)
    for engine, drill in incident.replay(read_recording(incident.SAMPLE)).items():
        cases[engine]["incident"] = drill
    facts = json.dumps(cases, sort_keys=True).replace("<", "\\u003c")
    template = (ROOT / "duet_lab/tabletop.html").read_text(encoding="utf-8")
    return prepare(template, portable_links=True).replace("@@CASES@@", facts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="regenerate the offline page")
    parser.add_argument("--verify", action="store_true", help="compare the reviewed files with GitHub")
    args = parser.parse_args()
    records = read_recording(RECORDS)
    page = render(records)
    if args.verify:
        verify(records)
    if args.build:
        publish(PAGE, page, replace=True, mode=0o644)
    elif PAGE.read_text(encoding="utf-8") != page:
        raise LabError("Operator exercise differs from the validated evidence. Review and run --build.")


if __name__ == "__main__":
    try:
        main()
    except (LabError, OSError, ValueError) as exc:
        sys.exit(str(exc))
