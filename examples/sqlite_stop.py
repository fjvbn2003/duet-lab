"""Stop a disposable SQLite backup at three known points. No service or network required."""

import argparse
import hashlib
import json
import os
import platform
import secrets
import signal
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

# These exact editions publish the image and receipt with two directory syncs.
CLIENTS = {
    "e0840c73068432165a995982defdd0584aa46a6c7ce0858a9829191546f22361": "f673fdbd379f277a4cac2f283d52ab90e8fce9d4",
    "3ca61cd8d65fb3ae589310d8717ed7b7fb73a57a8b5ac8d02deeffcd460a4509": "036f662c57b1c823d8b05003934a3af8f4c56cd5",
}

# This third build has separate observations. The film uses the two builds above.
CLEANUP = {
    "5aad78f048cb0df85ea9c97255422d0e63b2a39437ed3079305be3d70a9a368e": "775bdcea53c5308727eef1804fd60824f0504bb0",
}
KNOWN = {**CLIENTS, **CLEANUP}

# Run inside the new child only. Keep the original writes and fsync calls.
# The saved digest is an observation for this fixture, never an operator approval.
CHILD = """
import os, runpy, signal, sys
client, step, reason = sys.argv[1:4]
sys.argv = [client] + sys.argv[4:]
module = runpy.run_path(client)
scope = module["main"].__globals__
signum = int(reason)
signal.signal(signum, signal.SIG_DFL)
count = 0

def stop():
    global count
    if count == int(step):
        os.kill(os.getpid(), signum)
    count += 1

def publish(stage, out, record):
    with open("digest", "x", encoding="ascii") as f:
        f.write(record["sha256"])
    stop()
    return module["publish"](stage, out, record)

def syncdir(directory):
    module["syncdir"](directory)
    stop()

scope.update(publish=publish, syncdir=syncdir)
sys.exit(module["main"]())
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def orders(path):
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        require(db.execute("PRAGMA integrity_check(1)").fetchone() == ("ok",), "integrity check failed")
        return [x for (x,) in db.execute("SELECT id FROM orders ORDER BY id")]


def trial(folder, client, verb, signum, step):
    with closing(sqlite3.connect(folder / "A.db")) as db:
        db.executescript(
            "PRAGMA journal_mode=WAL; CREATE TABLE orders(id INTEGER PRIMARY KEY);"
            "INSERT INTO orders VALUES(42),(43);"
        )
    key = folder / "key"
    key.write_bytes(secrets.token_bytes(32))
    key.chmod(0o600)
    args = ["--pair", "shop", "--key-file", "key", "--challenge", secrets.token_hex(32)]

    def run(*cmd, data=b""):
        return subprocess.run(
            [sys.executable, "-I", "-B", *cmd, *args],
            cwd=folder, input=data, capture_output=True, timeout=15
        )

    data = b""
    if verb == "receive":
        stream = run(client, "snapshot", "A.db", "--out", "-")
        require(stream.returncode == 0, "could not prepare the input stream")
        data = stream.stdout
    source = ["A.db"] if verb == "snapshot" else []
    result = run(
        "-c", CHILD, client, str(step), str(int(signum)), verb, *source, "--out", "B.db", data=data
    )
    require(result.returncode == -signum, "child did not end on the requested signal")
    output = folder / "B.db"
    receipt = (folder / "B.db.duet.json").is_file()
    work = list(folder.glob(".sqliteduet-*"))
    require(len(work) <= 1, "unexpected working directory count")
    image = work[0] / "image" if work else None
    require(image is None or image.is_file(), "incomplete working directory")
    digest = (folder / "digest").read_text(encoding="ascii")
    check = run(client, "check", "B.db", "--json")
    expected = ["--expect-sha256", digest]
    verify = run(client, "verify", "B.db", *expected)
    restore = run(client, "restore", "B.db", *expected, "--out", "restored.db")
    status = json.loads(check.stdout)
    require(
        check.returncode == verify.returncode == restore.returncode == int(step != 2)
        and status["healthy"] == (step == 2)
        and status["reasons"] == ([] if step == 2 else ["receipt_invalid"]),
        "unexpected verification result",
    )
    return dict(
        orders=orders(output),
        receipt=receipt,
        work_image=orders(image) if image else None,
        same_file=bool(image and output.exists() and output.samefile(image)),
        check="healthy" if status["healthy"] else status["reasons"][0],
        verify=verify.returncode,
        restore=restore.returncode,
        restored=orders(folder / "restored.db"),
    )


def exercise(source):
    digest = hashlib.sha256(source).hexdigest()
    require(digest in KNOWN, "unrecognized sqliteduet. Use one of the three recorded editions")
    commands = ["snapshot", "receive"]
    signals = [signal.SIGTERM, signal.SIGHUP]
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        client = base / "sqliteduet"
        client.write_bytes(source)
        stops = []
        for step in range(3):
            results = []
            for verb in commands:
                for signum in signals:
                    with tempfile.TemporaryDirectory(dir=base) as work:
                        results.append(trial(Path(work), client, verb, signum, step))
            require(all(row == results[0] for row in results), "outcome depends on command or signal")
            stops.append(results[0])
    return dict(
        client_sha256=digest,
        commit=KNOWN[digest],
        python=platform.python_version(),
        sqlite=sqlite3.sqlite_version,
        runs=len(stops) * len(commands) * len(signals),
        commands=commands, signals=[s.name for s in signals], stops=stops,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", type=Path, help="path to a recorded sqliteduet executable")
    args = parser.parse_args()
    try:
        if not args.client.is_file() or args.client.stat().st_size > 1 << 20:
            parser.error("expected a small regular file")
        print(json.dumps(exercise(args.client.read_bytes()), sort_keys=True))
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"{exc}\n")
