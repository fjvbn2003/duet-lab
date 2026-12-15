"""Compare two requested snapshots with a continuously replicated SQLite history."""

import hashlib
import os
import platform
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from . import controls
from .arena import LabError
from .protocol import parse_json


def require(condition):
    if not condition:
        raise LabError("Could not verify the SQLite recovery points.")


def txid(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{16}", value))
    number = int(value, 16)
    require(number > 0)
    return number


def validate(result):
    """Bind each recorded recovery point to a distinct order history."""
    expected = {
        "first_snapshot": [1],
        "intermediate": [1, 2],
        "second_snapshot": [1, 3],
        "latest": [1, 3],
    }
    try:
        require(set(result) == {"schema", "time", "runtime", "source", "txids", *expected})
        require(type(result["schema"]) is int and result["schema"] == 1)
        require(result["source"] == controls.pins()["sqliteduet"])
        require(datetime.fromisoformat(result["time"]).utcoffset() is not None)
        platform_info = result["runtime"]
        require(set(platform_info) == {"system", "machine", "litestream", "python", "sqlite"})
        require(re.fullmatch(r"\d+\.\d+\.\d+", platform_info["litestream"]))
        for value in platform_info.values():
            require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_. -]{1,48}", value))
        require(isinstance(result["txids"], list))
        first, middle, last = map(txid, result["txids"])
        require(first < middle < last)
        for key, ids in expected.items():
            require(result[key] == ids and all(type(i) is int for i in result[key]))
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise LabError("Malformed SQLite recovery comparison.") from exc


def inspect(path):
    # Only use immutable reads for closed, freshly restored files in this
    # private directory. A live WAL could otherwise hide newer rows.
    require(path.is_file() and not path.is_symlink())
    for suffix in ("-journal", "-shm", "-wal"):
        require(not os.path.lexists(str(path) + suffix))
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
            require(conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
            return [r[0] for r in conn.execute("SELECT id FROM orders ORDER BY id")]
    except sqlite3.Error as exc:
        raise LabError("Invalid restored SQLite file.") from exc


@contextmanager
def replicating(root, exe, db, url):
    process = subprocess.Popen(
        [exe, "replicate", db, url],
        cwd=root,
        env=controls.environment(root),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
        try:
            status = process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            status = process.wait()
    if status:
        raise LabError("Litestream replication did not stop cleanly.")


def published(root, exe, url, process, previous):
    """Wait for a remote recovery point, without assuming a particular sync interval."""
    end = time.monotonic() + 30
    while time.monotonic() < end:
        if process.poll() is not None:
            raise LabError("Litestream exited before the replica was ready.")
        result = subprocess.run(
            [exe, "restore", "-dry-run", "-json", "-o", root / "preview.db", url],
            cwd=root,
            env=controls.environment(root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=10,
        )
        if result.returncode == 0:
            plan = parse_json(result.stdout.decode("utf8"))
            require(isinstance(plan, dict) and plan.get("replica") == "file")
            value = plan.get("max_txid")
            number = txid(value)
            require(number >= previous)
            if number > previous:
                return value
        time.sleep(0.2)
    raise LabError("No new Litestream recovery point appeared within 30 seconds.")


def restore(root, exe, url, dest, target, *, latest):
    flags = [] if latest else ["-txid", target]
    record = parse_json(controls.command(root, exe, "restore", "-json", "-o", dest, *flags, url))
    require(isinstance(record, dict) and record.get("replica") == "file" and record.get("txid") == target)
    return inspect(dest)


def snapshot(root, cli, db, name, key):
    path = root / "B" / (name + ".db")
    policy = ["--pair", "orders", "--key-file", key, "--challenge", secrets.token_hex(32)]
    controls.command(root, *cli, "snapshot", db, "--out", path, *policy)
    controls.command(root, *cli, "verify", path, *policy)
    return path, policy, hashlib.sha256(path.read_bytes()).hexdigest()


def open_snapshot(root, cli, saved):
    path, policy, digest = saved
    restored = path.with_suffix(".restored.db")
    controls.command(root, *cli, "restore", path, "--expect-sha256", digest, "--out", restored, *policy)
    return inspect(restored)


def exercise(root, exe, cli):
    for name in ("A", "B"):
        (root / name).mkdir()
    db = root / "A" / "orders.db"
    url = (root / "B" / "replica").as_uri()
    key = root / "example.key"
    with key.open("xb") as out:
        os.fchmod(out.fileno(), 0o600)
        out.write(secrets.token_bytes(32))
    # There is one writer. Both tools see exactly the same committed data.
    with closing(sqlite3.connect(db)) as conn:
        require(conn.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",))
        conn.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO orders VALUES(1)")
        conn.commit()
        with replicating(root, exe, db, url) as process:
            first = published(root, exe, url, process, 0)
            old = snapshot(root, cli, db, "first", key)
            conn.execute("INSERT INTO orders VALUES(2)")
            conn.commit()
            middle = published(root, exe, url, process, txid(first))
            conn.execute("DELETE FROM orders WHERE id=2")
            conn.execute("INSERT INTO orders VALUES(3)")
            conn.commit()
            last = published(root, exe, url, process, txid(middle))
            new = snapshot(root, cli, db, "second", key)
    # Check the archives without the original database at its old path.
    (root / "A").rename(root / "disconnected")
    return dict(
        txids=[first, middle, last],
        first_snapshot=open_snapshot(root, cli, old),
        second_snapshot=open_snapshot(root, cli, new),
        intermediate=restore(root, exe, url, root / "B" / "middle.db", middle, latest=False),
        latest=restore(root, exe, url, root / "B" / "latest.db", last, latest=True),
    )


def compare(executable, checkouts):
    pin = controls.pins()["sqliteduet"]
    code = controls.source("sqliteduet", pin, checkouts)
    exe = executable.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="duet-sqlite-", dir="/tmp") as temp:
        root = Path(temp).resolve()
        binary = root / "sqliteduet"
        binary.write_bytes(code)
        try:
            version = controls.command(root, exe, "version")
            result = dict(
                schema=1,
                source=pin,
                time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                runtime=dict(
                    system=platform.system(),
                    machine=platform.machine(),
                    python=platform.python_version(),
                    sqlite=sqlite3.sqlite_version,
                    litestream=version,
                ),
                **exercise(root, exe, [sys.executable, "-I", binary]),
            )
        except (sqlite3.Error, subprocess.TimeoutExpired) as exc:
            raise LabError("SQLite comparison interrupted before both restores completed.") from exc
        validate(result)
        return result
