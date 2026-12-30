"""Replay two fixed coordinator decisions on fresh, disposable PostgreSQL pairs."""
import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from check_drain import refused, valid_nodes
from postgres import APP_RIGHTS, INDEX, PINNED, REVISION, Pair, require, save_report, stage, wait

# These statements run only on A in a new scratch database, as the original app.
DECISIONS = {
    "commit": ("COMMIT PREPARED 'duet_order_2'", "1,2"),
    "rollback": ("ROLLBACK PREPARED 'duet_order_2'", "1"),
}
COUNT = """BEGIN READ ONLY;
SET LOCAL ROLE probe;
SELECT (SELECT count(*) FROM pg_catalog.pg_stat_activity
        WHERE datname = current_database() AND usesysid = app.oid),
       (SELECT count(*) FROM pg_catalog.pg_prepared_xacts
        WHERE database = current_database())
FROM pg_catalog.pg_roles AS app
WHERE app.rolname = 'app' AND app.rolcanlogin
  AND EXISTS (SELECT FROM pg_catalog.pg_stat_activity
              WHERE pid = pg_backend_pid() AND datname = current_database());
COMMIT;"""


def drain(pair, pending):
    cmd = pair.tool + ["check", "--json", "--app-role", "app", "--writer", "none", "--check-drain"]
    status = subprocess.run(cmd, env=pair.env, cwd=pair.root, input="", capture_output=True,
                            text=True, timeout=35, check=False)
    try:
        result = json.loads(status.stdout)
    except ValueError:
        raise RuntimeError("Invalid drain reply") from None
    expected = ["a_prepared_transactions"] if pending else []
    require(valid_nodes(result) and result.get("tool") == "pgduet"
            and type(result.get("schema")) is int and result["schema"] == 1
            and status.returncode == int(pending) and not status.stderr
            and result.get("healthy") is (not pending) and result.get("reasons") == expected,
            "Unexpected drain result on the scratch pair")
    return result["reasons"]


def record(pair, pending, expected):
    counts = {"A": "0|1" if pending else "0|0", "B": "0|0"}
    # Wait for the backend of the original client to disappear, even on a busy host.
    wait(lambda: all(pair.sql(n, COUNT) == counts[n] for n in pair.nodes),
         "Unexpected app sessions or prepared transactions")
    grant = json.loads(pair.pg("check", "--app-role", "app", "--writer", "none", "--json"))
    require(valid_nodes(grant) and grant.get("healthy") is True and grant.get("reasons") == [],
            "Unexpected app rights on the scratch pair")
    reasons = drain(pair, pending)
    values = {node: pair.sql(node, COUNT) for node in pair.nodes}
    require(values == counts, "The check changed a count")
    ids = {node: pair.sql(node, "SELECT string_agg(id::text, ',' ORDER BY id) FROM orders")
           for node in pair.nodes}
    require(ids == dict(A=expected, B=expected), "Unexpected orders")
    # Each fresh connection must fail to insert 3. It is closed before the next reading.
    errors = {node: refused(pair, node) for node in pair.nodes}
    return {
        "sessions": {k: int(v.split("|")[0]) for k, v in values.items()},
        "prepared": {k: int(v.split("|")[1]) for k, v in values.items()},
        "writer_none_healthy": grant["healthy"], "drain_reasons": reasons,
        "orders": {k: list(map(int, v.split(","))) for k, v in ids.items()},
        "order_3_sqlstate": errors,
    }


def replay(pair, decision):
    if decision not in DECISIONS:
        raise ValueError("Choose a recorded outcome")
    statement, expected = DECISIONS[decision]
    with pair.connect(pair.data["A"]) as old:
        old.execute("BEGIN")
        old.execute("INSERT INTO public.orders VALUES (2, 7)")
        old.execute("PREPARE TRANSACTION 'duet_order_2'")
    pair.sql("A", f"SET lock_timeout = '3s'; REVOKE {APP_RIGHTS} FROM app;")
    before = record(pair, True, "1")
    # A predetermined outcome simulates a coordinator. pgduet never makes this decision.
    with pair.connect(pair.data["A"]) as other:
        other.execute(statement)
    pair.verify(expected)
    after = record(pair, False, expected)
    return {"before": before, "after": after, "foreign_keys": pair.results["foreign_keys_ok"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--pgduet", type=Path, required=True)
    parser.add_argument("--major", type=int, required=True, choices=sorted(INDEX))
    parser.add_argument("--report", type=Path, help="new file for both decisions, written after cleanup")
    args = parser.parse_args(argv)
    if args.report and (args.report.is_symlink() or args.report.exists() or not args.report.parent.is_dir()):
        parser.error("choose a new report file in an existing directory")
    for key in list(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    import psycopg

    branches = {}
    result = {}
    for decision in DECISIONS:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-prepared-") as tmp:
            root = Path(tmp)
            stage(args.pgduet, root)
            pair = Pair(root, psycopg, args.major)
            print("Scratch label", pair.label, flush=True)
            try:
                pair.create(prepared=True)
                meta = {"version": pair.results["version"], "driver": psycopg.__version__, "image": pair.image,
                        "pgduet": REVISION, "pgduet_sha256": PINNED["bin/pgduet"]}
                require(not result or result == meta, "Use the same versions in both trials")
                result = meta
                branches[decision] = replay(pair, decision)
            except psycopg.Error as error:
                raise RuntimeError(f"PostgreSQL client error ({error.sqlstate or type(error).__name__})") from None
            finally:
                pair.clean()
        print(decision, "· A and B", branches[decision]["after"]["orders"]["A"], "· cleaned", flush=True)
    require(branches["commit"]["before"] == branches["rollback"]["before"], "Different starting points")
    if args.report:
        save_report(args.report, dict(result, decisions=branches))
    print("PASS · no app sessions at either reading", flush=True)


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
