"""Contrast native Git mirroring and SQLite integrity checks with two tiny Duet drills."""

import argparse
import hashlib
import json
import os
import platform
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from . import catalog
from .arena import LabError
from .protocol import parse_json
from .report import ROOT, publish, read_recording
from .sources import fetch

TOOLS = ("gitduet", "sqliteduet")
EXAMPLE = ROOT / "examples" / "controls.json"
EXPECTED = {
    "gitduet": {
        "mirror_kept_branch": False,
        "duet_kept_branch": True,
        "mirror_moved_tag": True,
        "duet_moved_tag": False,
        "duet_blocked_tag": True,
        "both_advanced_main": True,
    },
    "sqliteduet": {
        "old_rows": 1,
        "new_rows": 2,
        "old_integrity": "ok",
        "new_integrity": "ok",
        "fresh_request_accepted_old": False,
        "fresh_request_accepted_new": True,
    },
}


def require(ok):
    if not ok:
        raise LabError("The Git or SQLite control did not establish the reported outcome.")


def pins():
    rows = read_recording(catalog.TRIALS)
    catalog.validate(rows)
    return {name: {k: rows[name][k] for k in ("commit", "source_sha256")} for name in TOOLS}


def validate(result):
    try:
        require(set(result) == {"schema", "source", "time", "runtime", *TOOLS})
        require(type(result["schema"]) is int and result["schema"] == 1)
        require(datetime.fromisoformat(result["time"]).utcoffset() is not None)
        require(result["source"] == pins())
        runtime = result["runtime"]
        require(set(runtime) == {"git", "sqlite", "python", "system", "machine"})
        for value in runtime.values():
            require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_. -]{1,48}", value))
        for name in TOOLS:
            require(result[name] == EXPECTED[name])
            for key, value in EXPECTED[name].items():
                require(type(result[name][key]) is type(value))
    except (TypeError, KeyError, ValueError) as exc:
        raise LabError("Malformed Git or SQLite control report.") from exc


def environment(root):
    # No inherited Git directory, templates, credentials, global rewrites or network remotes.
    return dict(
        PATH=os.environ.get("PATH", os.defpath),
        HOME=str(root),
        LC_ALL="C",
        TMPDIR=str(root),
        GIT_ALLOW_PROTOCOL="file",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_AUTHOR_NAME="Example",
        GIT_COMMITTER_NAME="Example",
        GIT_AUTHOR_EMAIL="example@example.invalid",
        GIT_COMMITTER_EMAIL="example@example.invalid",
        GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",
        GIT_COMMITTER_DATE="2026-01-01T00:00:00Z",
    )


def source(name, pin, checkouts):
    require(name in TOOLS)
    commit = pin["commit"]
    catalog.check_revision(name, commit)
    if checkouts is None:
        data = fetch(f"https://raw.githubusercontent.com/fjvbn2003/{name}/{commit}/bin/{name}")
    else:
        data = (checkouts / name / "bin" / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != pin["source_sha256"]:
        raise LabError("Wrong source digest for " + name)
    return data


def command(root, *args, expected=0):
    proc = subprocess.run(
        args, cwd=root, env=environment(root), timeout=60, stdin=subprocess.DEVNULL, capture_output=True
    )
    if proc.returncode != expected:
        raise LabError(
            f"Control command {Path(args[0]).name} returned {proc.returncode}, expected {expected}."
        )
    return proc.stdout.decode("utf-8").strip()


def git_pair(root, binary, use_duet):
    """Use a new source and bare destination for each run. Never accept remote arguments."""
    a, b = root / "A", root / "B.git"

    def git(repo, *args):
        return command(root, "git", "-c", "core.hooksPath=" + os.devnull, "-C", repo, *args)

    def plan(blocked=False):
        return parse_json(
            command(root, sys.executable, "-I", binary, "plan", a, b, "--json", expected=int(blocked))
        )

    def apply(record):
        # Only these synthetic refs are approved, inside the disposable pair.
        require(not record["blocked"] and record["approval"])
        command(root, sys.executable, "-I", binary, "apply", a, b, "--approve", record["approval"])

    def mirror():
        git(a, "push", "--mirror", str(b))

    git(root, "init", "--quiet", "--initial-branch=main", str(a))
    git(root, "init", "--quiet", "--bare", "--initial-branch=main", str(b))
    git(a, "commit", "--allow-empty", "-m", "release")
    git(a, "branch", "retired")
    git(a, "tag", "stable")
    old = git(a, "rev-parse", "HEAD")
    mirror()
    require(git(b, "rev-parse", "refs/heads/retired") == git(b, "rev-parse", "refs/tags/stable") == old)
    git(a, "branch", "-d", "retired")
    git(a, "commit", "--allow-empty", "-m", "next")
    new = git(a, "rev-parse", "HEAD")
    require(old != new)
    if use_duet:
        record = plan()
        require(record["retain"] == ["refs/heads/retired"] and record["advance"] == ["refs/heads/main"])
        apply(record)
    else:
        mirror()
    advanced = git(b, "rev-parse", "refs/heads/main") == new
    git(a, "tag", "-f", "stable")
    require(git(a, "rev-parse", "refs/tags/stable") == new)
    blocked = False
    if use_duet:
        record = plan(blocked=True)
        blocked = record["blocked"] == ["refs/tags/stable"]
        command(
            root, sys.executable, "-I", binary, "apply", a, b, "--approve", record["approval"], expected=1
        )
    else:
        mirror()
    tag = git(b, "rev-parse", "refs/tags/stable")
    require(tag in (old, new))
    refs = git(b, "for-each-ref", "--format=%(refname)")
    kept = "refs/heads/retired" in refs.splitlines()
    if kept:
        require(git(b, "rev-parse", "refs/heads/retired") == old)
    return kept, tag == new, blocked, advanced


def git_control(root, binary):
    def sample(duet):
        with tempfile.TemporaryDirectory(dir=root) as scratch:
            return git_pair(Path(scratch), binary, duet)

    native, duet = sample(False), sample(True)
    return dict(
        mirror_kept_branch=native[0],
        duet_kept_branch=duet[0],
        mirror_moved_tag=native[1],
        duet_moved_tag=duet[1],
        duet_blocked_tag=duet[2],
        both_advanced_main=native[3] and duet[3],
    )


def sqlite_control(root, binary):
    db, key = root / "A.db", root / "sample.key"
    with key.open("xb") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(secrets.token_bytes(32))
    first, second = secrets.token_hex(32), secrets.token_hex(32)
    require(first != second)
    policy = ("--pair", "orders", "--key-file", key)
    cli = (sys.executable, "-I", binary)
    old, new = root / "B-1.db", root / "B-2.db"
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY)")
        for index, (target, request) in enumerate(((old, first), (new, second)), 1):
            conn.execute("INSERT INTO orders VALUES (?)", (index,))
            conn.commit()
            command(root, *cli, "snapshot", db, "--out", target, *policy, "--challenge", request)
            command(root, *cli, "verify", target, *policy, "--challenge", request)

    def inspect(db, rejected):
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as con:
            (integrity,) = con.execute("PRAGMA integrity_check").fetchall()
            count = con.execute("SELECT count(*) FROM orders").fetchone()[0]
        result = parse_json(
            command(
                root, *cli, "check", db, *policy, "--challenge", second, "--json", expected=int(rejected)
            )
        )
        if rejected:
            require(result["reasons"] == ["receipt_invalid"])
        else:
            require(result["reasons"] == [])
        return count, integrity[0], result["healthy"]

    previous, current = inspect(old, True), inspect(new, False)
    return dict(
        old_rows=previous[0],
        new_rows=current[0],
        old_integrity=previous[1],
        new_integrity=current[1],
        fresh_request_accepted_old=previous[2],
        fresh_request_accepted_new=current[2],
    )


def run(checkouts):
    recorded = pins()
    with tempfile.TemporaryDirectory(prefix="duet-control-") as directory:
        root = Path(directory).resolve()
        for name in TOOLS:
            (root / name).write_bytes(source(name, recorded[name], checkouts))
        version = re.match(r"git version ([0-9]+\.[0-9]+\.[0-9]+)", command(root, "git", "--version"))
        require(version)
        report = dict(
            schema=1,
            time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            source=recorded,
            runtime=dict(
                git=version[1],
                python=platform.python_version(),
                sqlite=sqlite3.sqlite_version,
                system=platform.system(),
                machine=platform.machine(),
            ),
            gitduet=git_control(root, root / "gitduet"),
            sqliteduet=sqlite_control(root, root / "sqliteduet"),
        )
        validate(report)
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument(
        "--fetch", action="store_true", help="run both drills with two pinned scripts from GitHub"
    )
    select.add_argument(
        "--checkouts", type=Path, help="run offline with pinned gitduet and sqliteduet siblings here"
    )
    parser.add_argument("--json", type=Path, help="save new observations in a new file")
    args = parser.parse_args()
    if args.fetch or args.checkouts is not None:
        output = json.dumps(run(args.checkouts), indent=2, sort_keys=True)
        if args.json:
            publish(args.json, output + "\n")
        else:
            print(output)
    elif args.json:
        parser.error("--json requires --fetch or --checkouts")
    else:
        validate(read_recording(EXAMPLE))
        print("Verified the recorded Git and SQLite control outcomes.")


if __name__ == "__main__":
    try:
        main()
    except (LabError, OSError, ValueError, sqlite3.Error, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
