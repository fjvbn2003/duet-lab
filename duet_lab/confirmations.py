"""Check what a MariaDB or Valkey acknowledgement proves in three disposable two-server trials."""

import argparse
import json
import os
import re
import signal
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from . import bundle, clients
from .__main__ import ensure_image
from .arena import Arena, LabError, preflight
from .recovery_view import exact
from .report import ROOT, publish, read_recording
from .sources import load_source
from .trials import Trial, until

FILES = tuple(ROOT / "examples" / ("confirmations" + ext + ".json") for ext in ("", ".linux", ".guests"))
ENGINES = ("mariadb", "valkey")
SEMISYNC_MS = 2000
# Operations, source write ID, replica visibility, delivery counters, semi-sync state.
STEPS = (
    ("initial", 1, 1, 1, 0, "ON"),
    ("applier_paused", 2, 1, 2, 0, "ON"),
    ("applier_resumed", 2, 2, 2, 0, "ON"),
    ("disconnected", 3, 2, 2, 1, "OFF"),
    ("still_disconnected", 4, 2, 2, 2, "OFF"),
    ("reconnected", 4, 4, 2, 2, "ON"),
    ("final", 5, 5, 3, 2, "ON"),
)


def require(condition, message="Unexpected acknowledgement or replica content in the comparison."):
    if not condition:
        raise LabError(message)


def source(pin):
    return dict(commit=pin["commit"], image=pin["image"], sha256=pin["files"]["bin/" + pin["tool"]])


def sequence(gtid):
    # Only A, with domain and server ID 1, can produce test transactions.
    match = re.fullmatch(r"1-1-([1-9][0-9]{0,19})", gtid)
    require(match, "Expected one GTID from the writer in this trial.")
    return int(match[1])


def master_status(trial):
    rows = trial.query("a", "SHOW GLOBAL STATUS LIKE 'Rpl_semi_sync_master_%'")
    return dict(line.lower().split("\t", 1) for line in rows.splitlines())


def maria_rows(trial, node):
    result = trial.query(node, "SELECT id,value FROM app.events ORDER BY id")
    values = []
    for i, row in enumerate(result.splitlines(), 1):
        key, value = row.split("\t")
        require(key == str(i) and value == f"v{i}")
        values.append(value)
    return values


def mariadb(trial, pin):
    # One-way semi-sync on this disposable pair. Keep the SQL and IO threads
    # distinct so that an IO acknowledgement can precede the first read.
    trial.start()
    until(lambda: trial.probe()["healthy"], "a healthy MariaDB control")
    version = trial.query("a", "SELECT VERSION()")
    require(version == trial.query("b", "SELECT VERSION()") and version.startswith("11.8.10-"))
    trial.query(
        "a",
        f"SET GLOBAL rpl_semi_sync_master_timeout={SEMISYNC_MS}; "
        "SET GLOBAL rpl_semi_sync_master_wait_no_slave=ON; SET GLOBAL rpl_semi_sync_master_enabled=ON",
    )
    trial.query(
        "b",
        "STOP SLAVE IO_THREAD; SET GLOBAL sync_relay_log=1; SET GLOBAL rpl_semi_sync_slave_enabled=ON; "
        "START SLAVE IO_THREAD; SET GLOBAL read_only=ON",
    )
    prefix = "rpl_semi_sync_master_"
    until(lambda: master_status(trial)[prefix + "clients"] == "1", "one semi-sync replica")
    config_a = trial.query(
        "a",
        "SELECT @@global.rpl_semi_sync_master_wait_point,@@global.rpl_semi_sync_master_timeout,"
        "@@global.rpl_semi_sync_master_wait_no_slave,@@global.sync_binlog,@@global.innodb_flush_log_at_trx_commit",
    )
    require(config_a == f"AFTER_COMMIT\t{SEMISYNC_MS}\t1\t1\t1")
    config_b = trial.query(
        "b", "SELECT @@global.sync_relay_log,@@global.read_only,@@global.rpl_semi_sync_slave_enabled"
    )
    require(config_b == "1\t1\t1")
    steps = []
    last_id = 0
    gtid = None
    for phase, number, *_ in STEPS:
        if phase == "applier_paused":
            trial.query("b", "STOP SLAVE SQL_THREAD")
        elif phase == "applier_resumed":
            trial.query("b", "START SLAVE SQL_THREAD")
        elif phase == "disconnected":
            trial.cut()
        elif phase == "reconnected":
            trial.heal()
        elapsed = None
        if number != last_id:
            started = time.monotonic()
            # The session variable must come from the connection that inserted this row.
            gtid = trial.query(
                "a", f"INSERT INTO app.events VALUES ({number},'v{number}'); SELECT @@last_gtid"
            )
            elapsed = int(1000 * (time.monotonic() - started))
            sequence(gtid)
            last_id = number
        # Wait for application, not just receipt by the IO thread. Bound each client call.
        limit = "0.25" if phase in ("applier_paused", "disconnected", "still_disconnected") else "30"
        query = f"SELECT MASTER_GTID_WAIT('{gtid}', {limit})"
        if phase == "reconnected":
            until(
                lambda query=query: trial.query("b", query) == "0", "GTID after reconnection", timeout=150
            )
            until(lambda: master_status(trial)[prefix + "status"] == "on", "semi-sync to resume")
        applied = trial.query("b", query)
        require(applied in ("-1", "0"))
        status = master_status(trial)
        steps.append(
            dict(
                phase=phase,
                gtid=gtid,
                elapsed_ms=elapsed,
                wait=int(applied),
                status=status[prefix + "status"].upper(),
                yes=int(status[prefix + "yes_tx"]),
                no=int(status[prefix + "no_tx"]),
                a=maria_rows(trial, "a"),
                b=maria_rows(trial, "b"),
            )
        )
    return dict(
        **source(pin),
        version=version.split("-")[0],
        sync_relay_log=1,
        wait_point="AFTER_COMMIT",
        timeout_ms=SEMISYNC_MS,
        steps=steps,
    )


class Pair(Trial):
    def __init__(self, arena, binary, image, rdb):
        super().__init__(arena, binary, image)
        self.rdb = rdb

    def up_args(self, node, peer):
        args = super().up_args(node, peer)
        if self.rdb and node == "b":
            require(self.engine == "valkey")
            args.extend(["--persistence", "rdb"])
        return args


def valkey_reply(reply):
    require(re.fullmatch(r"OK\n[01]\n[01]\n[01]", reply))
    wait, primary, replica = (int(x) for x in reply.splitlines()[1:])
    return wait, [primary, replica]


def pipeline(trial, number):
    """SET, WAIT and WAITAOF run sequentially on the same client connection."""
    require(number in (1, 2, 3))
    ops = f"SET job:{number} v{number}\nWAIT 1 {500 if number == 2 else 5000}\nWAITAOF 1 1 5000\n"
    a = trial.a
    reply = a.docker(
        "exec", "-i", a.name("a"), "sh", "/etc/valkeyduet/cli.sh", "local", "--raw", stdin=ops, timeout=20
    )
    return valkey_reply(reply)


def valkey(trial, rdb):
    trial.start()
    until(lambda: trial.probe()["healthy"], "a healthy Valkey control")
    for node in ("a", "b"):
        lines = trial.query(node, "--raw", "INFO", "server").splitlines()
        require("valkey_version:9.2.2" in lines)
        fields = trial.query(node, "--raw", "CONFIG", "GET", "appendonly", "appendfsync").splitlines()
        require(len(fields) == 4)
        values = {fields[0]: fields[1], fields[2]: fields[3]}
        require(values == dict(appendfsync="everysec", appendonly="no" if rdb and node == "b" else "yes"))

    def get(node, number):
        return trial.query(node, "--raw", "GET", f"job:{number}")

    def write(number):
        wait, fsync = pipeline(trial, number)
        return dict(wait=wait, fsync=fsync, a=get("a", number), b=get("b", number))

    initial = write(1)
    if rdb:
        return dict(rdb=initial)
    trial.cut()
    isolated = write(2)
    trial.heal()

    # Observe what the first healthy *sample* means without assuming that the key is there.
    def healthy():
        sample = trial.probe()
        return sample if sample["healthy"] else None

    ready = until(healthy, "a healthy link", timeout=180)
    first = dict(lag_bytes=ready["metrics"]["lag_bytes"], b=get("b", 2))
    until(lambda: get("b", 2) == "v2", "the second value on B", timeout=160)
    final = write(3)
    caught_up = all(get(n, i) == f"v{i}" for n in "ab" for i in (1, 2, 3))
    return dict(aof=[initial, isolated, final], first_healthy=first, caught_up=caught_up)


def measure(context, *, runtime, hosts, pins=None):
    if pins is None:
        pins = clients.live_pins()
    record = dict(
        schema=2,
        recorded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        runtime=runtime,
        hosts=hosts,
        transport="WireGuard" if hosts == 2 else "bridge",
    )
    with context("mariadb", False) as pair:
        record["mariadb"] = mariadb(pair, pins["mariadb"])
    with context("valkey", False) as pair:
        aof = valkey(pair, False)
    with context("valkey", True) as pair:
        rdb = valkey(pair, True)
    record["valkey"] = dict(**source(pins["valkey"]), version="9.2.2", **aof, **rdb)
    validate(record)
    return record


def validate(data):
    """Recreate both expected histories. Timing and first-read races are observations."""
    try:
        pins = clients.measurement_pins(data["schema"])
        require(datetime.fromisoformat(data["recorded_at"]).tzinfo == timezone.utc)
        hosts = data["hosts"]
        require(type(hosts) is int and hosts in (1, 2))
        require(
            re.fullmatch(
                ("Podman" if hosts == 2 else "Docker") + r" [0-9]+\.[0-9]+\.[0-9]+", data["runtime"]
            )
        )
        steps = data["mariadb"]["steps"]
        first = sequence(steps[0]["gtid"])
        expected = []
        previous = 0
        for index, (phase, number, seen, yes, no, status) in enumerate(STEPS):
            elapsed = steps[index]["elapsed_ms"]
            if number != previous:
                require(type(elapsed) is int and 0 <= elapsed < 120000)
                if phase == "disconnected":
                    require(elapsed >= SEMISYNC_MS)
            else:
                require(elapsed is None)
            previous = number
            expected.append(
                dict(
                    phase=phase,
                    gtid=f"1-1-{first + number - 1}",
                    elapsed_ms=elapsed,
                    wait=0 if number == seen else -1,
                    status=status,
                    yes=yes,
                    no=no,
                    a=[f"v{i}" for i in range(1, number + 1)],
                    b=[f"v{i}" for i in range(1, seen + 1)],
                )
            )
        probe = data["valkey"]["first_healthy"]
        require(set(probe) == {"lag_bytes", "b"} and probe["b"] in ("", "v2"))
        require(type(probe["lag_bytes"]) is int and 0 <= probe["lag_bytes"] < 2**63)
        approved = dict(
            schema=data["schema"],
            recorded_at=data["recorded_at"],
            runtime=data["runtime"],
            hosts=hosts,
            transport="WireGuard" if hosts == 2 else "bridge",
            mariadb=dict(
                **source(pins["mariadb"]),
                version="11.8.10",
                sync_relay_log=1,
                wait_point="AFTER_COMMIT",
                timeout_ms=SEMISYNC_MS,
                steps=expected,
            ),
            valkey=dict(
                **source(pins["valkey"]),
                version="9.2.2",
                aof=[
                    dict(wait=1, fsync=[1, 1], a="v1", b="v1"),
                    dict(wait=0, fsync=[1, 0], a="v2", b=""),
                    dict(wait=1, fsync=[1, 1], a="v3", b="v3"),
                ],
                first_healthy=probe,
                caught_up=True,
                rdb=dict(wait=1, fsync=[1, 0], a="v1", b="v1"),
            ),
        )
        require(exact(data, approved))
    except (KeyError, IndexError, ValueError, TypeError, RecursionError) as exc:
        raise LabError("Malformed acknowledgement comparison.") from exc


def record(directory, digest):
    runtime = preflight()
    pins = clients.live_pins()
    files = None
    if directory is not None:
        files = bundle.drill_files(directory, digest, [pins[k]["tool"] for k in ENGINES])
    for engine in ENGINES:
        ensure_image(pins[engine], local_only=files is not None)

    @contextmanager
    def context(engine, rdb):
        require(engine in ENGINES)
        print("Starting", engine, "with", "RDB on B" if rdb else "two test nodes", flush=True)
        pin = pins[engine]
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-ack-") as folder:
            root = Path(folder)
            binary = load_source(pin, root, bundled=files)
            with Arena(root, engine) as arena:
                yield Pair(arena, binary, pin["image"], rdb)

    return measure(context, runtime="Docker " + runtime, hosts=1, pins=pins)


def show(data):
    validate(data)
    print(data["runtime"], data["transport"])
    print("MariaDB · applied GTID wait, semi-sync, elapsed command ms, rows on B")
    for row in data["mariadb"]["steps"]:
        print(
            f"{row['phase']:>19}",
            row["wait"],
            row["status"],
            row["elapsed_ms"] if row["elapsed_ms"] is not None else "—",
            *row["b"],
        )
    print("Valkey · WAIT, WAITAOF [A, B], read on B")
    vk = data["valkey"]
    for label, row in zip(("AOF", "disconnected", "caught up", "RDB on B"), [*vk["aof"], vk["rdb"]]):
        print(f"{label:>19}", row["wait"], row["fsync"], row["b"] or "absent")
    print("After first healthy sample, read of v2 on B:", vk["first_healthy"]["b"] or "absent")


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--record", type=Path, help="run disposable Docker pairs and save a new recording"
    )
    parser.add_argument("--bundle-dir", type=Path, help="use the unpacked tool bundle and local images")
    parser.add_argument("--expect-sha256", help="independent bundle SHA-256")
    args = parser.parse_args()
    if (args.bundle_dir is None) != (args.expect_sha256 is None) or (args.bundle_dir and not args.record):
        parser.error("use --bundle-dir with --record and --expect-sha256")
    if args.record:
        if os.path.lexists(args.record) or not args.record.parent.is_dir():
            parser.error("choose a fresh file in an existing directory")
        signal.signal(signal.SIGTERM, interrupt)
        data = record(args.bundle_dir, args.expect_sha256)
        publish(args.record, json.dumps(data, indent=2) + "\n")
        show(data)
    else:
        records = [read_recording(p) for p in FILES]
        require([r.get("hosts") if isinstance(r, dict) else None for r in records] == [1, 1, 2])
        for data in records:
            show(data)
    print("No retry, promotion or traffic change.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, LabError, KeyboardInterrupt) as exc:
        print(
            "Comparison stopped.",
            str(exc) if isinstance(exc, LabError) else "Check the local inputs and Docker.",
            file=sys.stderr,
        )
        sys.exit(1)
