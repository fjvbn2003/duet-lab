"""Compare a missing Valkey replica acknowledgement with a ClickHouse quorum timeout."""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from . import bundle, ledger
from .__main__ import ensure_image
from .arena import Arena, LabError, preflight, run
from .recovery_view import exact
from .report import ROOT, publish, read_recording
from .sources import load_source, read_pins
from .trials import Trial, until

CASES = {"valkey": ("WAIT 1", "WAIT 0"), "clickhouse": ("Quorum 2", "UNKNOWN_STATUS_OF_INSERT (319)")}
PHASES = ("cut", "cut_again", "reconnected", "later")
FIRST = ["v1"]
BOTH = ["v1", "v2"]


def require(ok, reason="Unexpected request or observation in the two-node receipt drill."):
    if not ok:
        raise LabError(reason)


def classify(report, nodes):
    stats = report["uncertain"]
    require(report["acknowledged"] == report["exceptions"] == stats["records"] == 1)
    require(not report["matched" if nodes == 2 else "matches_client"])
    choices = [k for k in ("absent", "partial", "present", "different") if stats[k] == 1]
    require(len(choices) == 1)
    return choices[0]


def reconcile(sample):
    """Seal new synthetic journals on each replay, then check A+B and B independently."""
    for node in ("a", "b"):
        require(sample[node] in (FIRST, BOTH))
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        key = os.urandom(32)
        scope = (key, "orders", "cut")
        paths = {}
        hashes = {}
        for role, values in (
            ("client", FIRST),
            ("uncertain", ["v2"]),
            ("a", sample["a"]),
            ("b", sample["b"]),
        ):
            raw = root / "events.tsv"
            raw.write_text(
                "".join(
                    "tx-" + v[1:] + "\t" + hashlib.sha256(v.encode("ascii")).hexdigest() + "\n"
                    for v in values
                )
            )
            paths[role] = root / role
            hashes[role] = ledger.seal(raw, paths[role], *scope, role, len(values))
        flags = dict(
            client_sha256=hashes["client"],
            uncertain=paths.pop("uncertain"),
            uncertain_sha256=hashes["uncertain"],
        )
        both = ledger.reconcile(paths, *scope, **flags)
        one = ledger.inspect_survivor(paths["client"], "b", paths["b"], *scope, **flags)
    return dict(both=classify(both, 2), b_only=classify(one, 1))


def write(trial, number):
    """One attempt only. WAIT and SET must use the same connection."""
    require(number in (1, 2))
    a = trial.a
    if trial.engine == "valkey":
        command = f"SET tx-{number} v{number}\nWAIT 1 {5000 if number == 1 else 100}\n"
        reply = a.docker(
            "exec",
            "-i",
            a.name("a"),
            "sh",
            "/etc/valkeyduet/cli.sh",
            "local",
            "--raw",
            stdin=command,
            timeout=18,
        )
        require(
            reply == ("OK\n1" if number == 1 else "OK\n0"),
            "Expected SET success and the specified WAIT result.",
        )
        return "WAIT " + reply[-1]
    require(trial.engine == "clickhouse")
    sql = (
        "INSERT INTO app.events SETTINGS insert_quorum=2, insert_quorum_timeout=5000 "
        + f"VALUES ({number},'v{number}')"
    )
    p = run(
        [
            "docker",
            "exec",
            a.name("a"),
            "clickhouse-client",
            "--config-file",
            "/etc/clickduet/client.xml",
            "--async_insert",
            "0",
            "-q",
            sql,
        ],
        env=a.env,
        cwd=a.root,
        timeout=20,
        accept=range(256),
        purpose="disposable quorum insert",
    )
    if number == 1:
        require(p.returncode == 0, "The initial quorum write failed.")
        return "Quorum 2"
    require(
        p.returncode != 0
        and re.search(r"\bCode: 319\b", p.stderr)
        and "UNKNOWN_STATUS_OF_INSERT" in p.stderr,
        "The client did not report an insert with unknown status (319).",
    )
    return "UNKNOWN_STATUS_OF_INSERT (319)"


def read_values(trial, node):
    if trial.engine == "valkey":
        # Read both keys on the same connection, including an explicit count for a missing value.
        result = trial.a.docker(
            "exec",
            "-i",
            trial.a.name(node),
            "sh",
            "/etc/valkeyduet/cli.sh",
            "local",
            "--raw",
            stdin="MGET tx-1 tx-2\nEXISTS tx-1 tx-2\n",
            timeout=16,
        )
        require(result in ("v1\n\n1", "v1\nv2\n2"), "Unexpected key contents on the test pair.")
        return result.splitlines()[:-1] if result.endswith("2") else FIRST
    rows = trial.query(node, "SELECT id, value FROM app.events ORDER BY id FORMAT TSV")
    require(rows in ("1\tv1", "1\tv1\n2\tv2"), "Unexpected row contents on the test pair.")
    return [line.split("\t")[1] for line in rows.splitlines()]


def observe(trial):
    return {node: read_values(trial, node) for node in ("a", "b")}


def measure(trial, pin):
    trial.start()
    until(lambda: trial.probe()["healthy"], "a healthy baseline")
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    initial = write(trial, 1)
    baseline = observe(trial)
    require(baseline == dict(a=FIRST, b=FIRST))
    trial.cut()
    start = time.monotonic()
    response = write(trial, 2)
    elapsed = int((time.monotonic() - start) * 1000)
    samples = []
    for phase, delay in zip(PHASES, (0, 4, 2, 15)):
        if phase == "reconnected":
            trial.heal()
            until(lambda: trial.probe()["healthy"], "a recovered link", timeout=180)
        time.sleep(delay)
        values = observe(trial)
        samples.append(
            dict(phase=phase, **values, healthy=trial.probe()["healthy"], observation=reconcile(values))
        )
    return dict(
        engine=trial.engine,
        source=pin["commit"],
        image=pin["image"],
        started=started,
        first_response=initial,
        baseline=baseline,
        response=response,
        elapsed_ms=elapsed,
        samples=samples,
    )


def record(directory, expected):
    pins = read_pins(ROOT / "engines.lock.json")
    bundled = None
    if directory is not None:
        bundled = bundle.drill_files(directory, expected, [pins[k]["tool"] for k in CASES])
    result = dict(schema=1, docker=preflight(), pairs=[])
    for engine in CASES:
        ensure_image(pins[engine], local_only=bundled is not None)
    for engine in CASES:
        pin = pins[engine]
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-lab-") as folder:
            root = Path(folder)
            binary = load_source(pin, root, bundled=bundled)
            with Arena(root, engine) as arena:
                print("Checking", engine, "on", arena.prefix + "-*", flush=True)
                result["pairs"].append(measure(Trial(arena, binary, pin["image"]), pin))
    return result


def validate(data, *, replay=True):
    pins = read_pins(ROOT / "engines.lock.json")
    try:
        require(
            isinstance(data, dict)
            and set(data) == {"schema", "docker", "pairs"}
            and exact(data["schema"], 1)
            and re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?[a-zA-Z0-9.+_-]*", data["docker"])
        )
        require(isinstance(data["pairs"], list) and len(data["pairs"]) == len(CASES))
        for engine, pair in zip(CASES, data["pairs"]):
            samples = pair["samples"]
            elapsed = pair["elapsed_ms"]
            pin = pins[engine]
            require(datetime.fromisoformat(pair["started"]).utcoffset() is not None)
            require(type(elapsed) is int and 0 < elapsed < 2**53)
            require(
                exact(
                    pair,
                    dict(
                        engine=engine,
                        source=pin["commit"],
                        image=pin["image"],
                        started=pair["started"],
                        first_response=CASES[engine][0],
                        baseline=dict(a=FIRST, b=FIRST),
                        response=CASES[engine][1],
                        elapsed_ms=elapsed,
                        samples=samples,
                    ),
                )
            )
            require(isinstance(samples, list) and len(samples) == len(PHASES))
            for phase, sample in zip(PHASES, samples):
                require(type(sample["healthy"]) is bool)
                a, b = sample["a"], sample["b"]
                require(a in (FIRST, BOTH) and b in (FIRST, BOTH))
                expected = dict(
                    both=("absent", "partial", "present")[int(a == BOTH) + int(b == BOTH)],
                    b_only="present" if b == BOTH else "absent",
                )
                if replay:
                    require(reconcile(sample) == expected)
                if phase.startswith("cut"):
                    require(sample["b"] == FIRST)
                    require(phase == "cut" or not sample["healthy"])
                else:
                    require(sample["healthy"])
                require(
                    exact(
                        sample,
                        dict(
                            phase=phase,
                            a=sample["a"],
                            b=sample["b"],
                            healthy=sample["healthy"],
                            observation=expected,
                        ),
                    )
                )
    except (ValueError, KeyError, AttributeError, TypeError, OverflowError) as exc:
        raise LabError("Malformed receipt drill.") from exc
    return len(CASES) * len(PHASES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    which = parser.add_mutually_exclusive_group()
    which.add_argument(
        "--record", type=Path, help="break two fresh local Docker links and write a new file"
    )
    which.add_argument("--replay", type=Path, help="recheck a recording without Docker or a network")
    parser.add_argument(
        "--bundle-dir", type=Path, help="use verified local tools and preloaded images for a new drill"
    )
    parser.add_argument("--expect-sha256", help="approved bundle hash")
    args = parser.parse_args()
    if (args.bundle_dir is None) != (args.expect_sha256 is None) or (
        args.bundle_dir is not None and args.record is None
    ):
        parser.error("use --bundle-dir with --record and --expect-sha256")
    if args.record:
        if not args.record.parent.is_dir() or os.path.lexists(args.record):
            parser.error("choose a new recording file in an existing directory")
        data = record(args.bundle_dir, args.expect_sha256)
    else:
        data = read_recording(args.replay or ROOT / "examples/attempts.json")
    validate(data)
    if args.record:
        publish(args.record, json.dumps(data, indent=2) + "\n")
    for row in data["pairs"]:
        print(row["engine"], row["response"], row["elapsed_ms"], "ms")
        print("Phase         A and B      B alone")
        for sample in row["samples"]:
            item = sample["observation"]
            print(f"{sample['phase']:<14}{item['both']:<13}{item['b_only']}")
    print("One unresolved attempt per pair. Review application effects before retrying.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, LabError, ValueError) as exc:
        print(f"Receipt drill failed. {exc}", file=sys.stderr)
        sys.exit(1)
