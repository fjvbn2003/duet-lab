"""Revoke the app's grants with order 2 still open on a disposable PostgreSQL pair."""
import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from postgres import APP_RIGHTS, INDEX, Pair, require, save_report, stage


def valid_nodes(result):
    if not isinstance(result, dict):
        return False
    nodes = result.get("nodes")
    return isinstance(nodes, dict) and nodes.get("a") is True and nodes.get("b") is True


def probe(pair, opened):
    command = pair.tool + ["check", "--json", "--app-role", "app", "--writer", "none", "--check-drain"]
    status = subprocess.run(command, env=pair.env, cwd=pair.root, input="", capture_output=True,
                            text=True, timeout=35, check=False)
    try:
        result = json.loads(status.stdout)
    except ValueError:
        raise RuntimeError("Invalid drain report") from None
    reasons = ["a_app_sessions"] if opened else []
    require(status.returncode == int(opened) and not status.stderr and valid_nodes(result)
            and result.get("healthy") is (not opened) and result.get("reasons") == reasons,
            "Unexpected drain result or unavailable node")
    return result


def refused(pair, node):
    # Probe with a separate login each time. The app in the experiment stays open.
    with pair.connect(pair.data[node]) as connection:
        connection.execute("BEGIN")
        try:
            connection.execute("INSERT INTO public.orders VALUES (3, 7)")
        except pair.driver.errors.InsufficientPrivilege as error:
            require(error.sqlstate == "42501", "Expected insufficient_privilege")
            return error.sqlstate
        finally:
            connection.execute("ROLLBACK")
    raise RuntimeError(f"Order 3 was accepted on {node}")


def observe(pair, phase, opened, expected):
    grants = json.loads(pair.pg("check", "--app-role", "app", "--writer", "none", "--json"))
    require(valid_nodes(grants) and grants.get("healthy") is True and grants.get("reasons") == [],
            "The grants check must pass on both nodes")
    drain = probe(pair, opened)
    # Collect independent observations before opening the two short-lived test connections.
    count = ("SELECT count(*) FROM pg_catalog.pg_stat_activity "
             "WHERE datname=current_database() AND usename='app'")
    sessions = {node: int(pair.sql(node, count)) for node in pair.nodes}
    orders = {node: [int(value) for value in pair.sql(
        node, "SELECT id FROM public.orders ORDER BY id").splitlines()] for node in pair.nodes}
    require(sessions == {"A": int(opened), "B": 0}, "Unexpected app connection count")
    require(orders == {"A": expected, "B": expected}, "Unexpected order numbers")
    return {
        "phase": phase, "writer_none_healthy": grants["healthy"],
        "drain_healthy": drain["healthy"], "drain_reasons": drain["reasons"],
        "order_3_insert_sqlstate": {node: refused(pair, node) for node in pair.nodes},
        "login_sessions": sessions, "visible_orders": orders,
    }


def replay(pair, lang):
    rows = []

    def record(phase, en, ko, opened, expected):
        row = observe(pair, phase, opened, expected)
        rows.append(row)
        outcome = " / ".join(row["drain_reasons"]) or ("통과" if lang == "ko" else "pass")
        ids = ",".join(map(str, row["visible_orders"]["A"]))
        if lang == "ko":
            print(f"{len(rows)}. {ko} · 양쪽 주문 {ids} · 앱 연결 {int(opened)}개 · {outcome}", flush=True)
        else:
            print(f"{len(rows)}. {en} · orders {ids} · app sessions {int(opened)} · {outcome}", flush=True)

    with pair.connect(pair.data["A"]) as old:
        old.execute("BEGIN")
        old.execute("INSERT INTO public.orders VALUES (2, 7)")
        require(old.execute("SELECT id FROM public.orders ORDER BY id").fetchall() == [(1,), (2,)],
                "The original app connection must see its own order")
        pair.sql("A", f"SET lock_timeout = '3s'; REVOKE {APP_RIGHTS} FROM app;")
        record("after_revoke_before_commit", "Revoke access", "권한 회수", True, [1])
        old.execute("COMMIT")
        pair.verify("1,2")
        record("committed_and_replicated_connection_idle", "Commit order 2, wait for B",
               "2번 커밋 후 복제 완료", True, [1, 2])
    record("connection_closed", "Disconnect", "앱 연결 종료", False, [1, 2])
    with pair.connect(pair.data["A"]):
        record("new_connection_after_check", "Connect again", "같은 계정으로 재접속", True, [1, 2])
    pair.verify("1,2")
    record("closed_again", "Disconnect again", "다시 종료", False, [1, 2])
    return {
        "version": pair.results["version"], "driver": pair.driver.__version__, "image": pair.image,
        "stages": rows, "foreign_keys": pair.results["foreign_keys_ok"],
        "pgduet_sha256": hashlib.sha256((pair.root / "bin/pgduet").read_bytes()).hexdigest(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--pgduet", type=Path, required=True, help="pgduet checkout from the guide")
    parser.add_argument("--major", type=int, required=True, choices=sorted(INDEX))
    parser.add_argument("--lang", choices=("en", "ko"), default="en")
    parser.add_argument("--report", type=Path, help="save the five observations in a new file after cleanup")
    args = parser.parse_args(argv)
    if args.report and (args.report.is_symlink() or args.report.exists() or not args.report.parent.is_dir()):
        parser.error("choose a new report file in an existing directory")
    for key in list(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    import psycopg

    with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-drain-") as tmp:
        root = Path(tmp)
        stage(args.pgduet, root)
        pair = Pair(root, psycopg, args.major)
        print("Scratch label", pair.label, flush=True)
        try:
            pair.create()
            result = replay(pair, args.lang)
        except psycopg.Error as error:
            raise RuntimeError(f"PostgreSQL client error ({error.sqlstate or type(error).__name__})") from None
        finally:
            pair.clean()
    if args.report:
        save_report(args.report, result)
    print("PASS · cleaned", flush=True)


if __name__ == "__main__":
    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Stopped: {error}")
