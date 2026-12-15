"""Compare contested requests and an expired client budget on one PostgreSQL writer."""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as WaitExpired
from datetime import datetime, timezone
from pathlib import Path

from .__main__ import ensure_image
from .arena import Arena, LabError, preflight
from .postgres_control import GUEST_ENV, check_roles, start_physical, streaming
from .recovery_view import exact
from .report import ROOT, publish, read_recording
from .sources import read_pins
from .trials import Trial, until

SQL = ROOT / "examples/reservations.sql"
POLICY = "remote_apply"
BUDGET_MS = 250
# A transaction at the unique check must have blocked on this exact session
# before it can finish. Avoid trying to manufacture an overlap with a sleep.
GATE = """
DO $gate$
DECLARE
    deadline timestamptz := clock_timestamp() + interval '20 seconds';
BEGIN
    LOOP
        PERFORM pg_stat_clear_snapshot();
        IF EXISTS (
            SELECT FROM pg_stat_activity
            WHERE datname = current_database() AND application_name = 'duet_second'
              AND state = 'active' AND wait_event_type = 'Lock'
              AND pg_backend_pid() = ANY(pg_blocking_pids(pid))
        ) THEN
            RETURN;
        END IF;
        IF clock_timestamp() >= deadline THEN
            RAISE EXCEPTION 'Failed to observe a blocked client';
        END IF;
        PERFORM pg_sleep(0.04);
    END LOOP;
END
$gate$;
"""
PROBE = """
WITH inserted AS (
    INSERT INTO retry_probe VALUES ('r0')
    ON CONFLICT DO NOTHING RETURNING request_id
)
SELECT request_id FROM inserted
UNION ALL
SELECT request_id FROM retry_probe WHERE request_id = 'r0';
"""
PROJECTION = """
SELECT r.request_id, r.order_id, r.quantity, r.ticket, o.ticket IS NOT NULL
FROM duet_demo.reservations AS r LEFT JOIN duet_demo.outbox AS o USING (ticket)
ORDER BY r.request_id;
"""
# All SQL literals come from this fixed synthetic fixture. Replays never execute SQL.
REQUESTS = {
    "same_id": ("r3", "o3", 3),
    "changed_quantity": ("r3", "o3", 4),
    "changed_order": ("r3", "o4", 3),
    "changed_id": ("r4", "o3", 3),
    "new_id_new_order": ("r4", "o4", 3),
}
COUNTS = """
SELECT (SELECT count(*) FROM duet_demo.reservations),
       (SELECT count(*) FROM duet_demo.outbox),
       (SELECT remaining FROM duet_demo.inventory)
"""
TICKET = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")


def request_sql(name):
    request, order, quantity = REQUESTS[name]
    return f"SELECT * FROM duet_demo.reserve('{request}','{order}',{quantity})"


def require(value):
    if not value:
        raise LabError("Unexpected observation in the PostgreSQL reservation drill.")


def outcome(raw):
    result, _, ticket = raw.partition("|")
    require("|" in raw)
    if result in ("applied", "replayed"):
        require(TICKET.fullmatch(ticket))
    else:
        require(result in ("order_taken", "request_mismatch") and not ticket)
    return result, ticket


def race(trial, first, second, *, rollback=False):
    """Wait for a real lock conflict, then commit or roll back the first call."""
    end = "ROLLBACK" if rollback else "COMMIT"
    holder = "BEGIN; SET LOCAL application_name='duet_first'; " + first + ";" + GATE + end
    contender = "BEGIN; SET LOCAL application_name='duet_second'; " + second + "; COMMIT"

    def ready():
        if task.done():
            raise LabError("The first transaction left the concurrent trial too soon.")
        return (
            trial.query(
                "a",
                """
            SELECT count(*) FROM pg_stat_activity
            WHERE application_name='duet_first' AND datname=current_database()
              AND backend_xid IS NOT NULL AND state='active'
        """,
            )
            == "1"
        )

    with ThreadPoolExecutor(max_workers=1) as pool:
        task = pool.submit(trial.query, "a", holder)
        until(ready, "the first reservation to start", timeout=12)
        value = trial.query("a", contender)
        return task.result(), value


def contested(trial):
    trial.query("a", "CREATE TABLE retry_probe (request_id text PRIMARY KEY)")
    first, second = race(trial, "INSERT INTO retry_probe VALUES ('r0') RETURNING request_id", PROBE)
    require(first == "r0" and second == "")
    require(trial.query("a", "SELECT request_id FROM retry_probe") == first)
    result = dict(probe=dict(blocked=True, rows=len(second.splitlines())))
    tickets = []
    for index, key in enumerate(("committed", "rolled_back"), start=1):
        request = f"SELECT * FROM duet_demo.reserve('r{index}','o{index}',{index})"
        a, b = race(trial, request, request, rollback=(key == "rolled_back"))
        old, left = outcome(a)
        new, right = outcome(b)
        require(left and right)
        result[key] = dict(blocked=True, first=old, second=new, same_ticket=left == right)
        tickets.append(right)
    return result, tickets


def snapshot(trial, tickets):
    """Check each full business row and each queued ticket on both copies."""
    require(len(set(tickets)) == len(tickets))
    expected = [f"r{i}|o{i}|{i}|{ticket}|t" for i, ticket in enumerate(tickets, start=1)]
    nodes = {}
    for node in "ab":
        seen = trial.query(node, PROJECTION).splitlines()
        require(seen == expected)
        counts = trial.query(node, COUNTS)
        values = [int(s) for s in counts.split("|")]
        require(values == [len(seen), len(seen), 10 - sum(range(1, len(seen) + 1))])
        nodes[node] = dict(zip(("reservations", "pending", "remaining"), values))
    return nodes


def wait_event(trial):
    return trial.query(
        "a",
        """
        SELECT wait_event FROM pg_stat_activity
        WHERE application_name='duet_late_reply' AND datname=current_database()
          AND state='active' AND wait_event_type='IPC' AND wait_event='SyncRep'
    """,
    )


def late_reply(trial, tickets):
    """The client wait expires. The observer keeps the original connection open."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        trial.cut()
        try:
            pending = pool.submit(
                trial.query, "a", "SET application_name='duet_late_reply'; " + request_sql("same_id")
            )
            event = until(lambda: wait_event(trial), "the synchronous replay wait", timeout=15)
            try:
                pending.result(timeout=BUDGET_MS / 1000)
            except WaitExpired:
                pass
            else:
                raise LabError("Expected the reply to miss the local wait budget.")
            before = snapshot(trial, tickets)
            require(not pending.done() and wait_event(trial) == event == "SyncRep")
        finally:
            trial.heal()
        result, ticket = outcome(pending.result())
    require(result == "applied" and ticket)
    tickets.append(ticket)
    until(lambda: streaming(trial, POLICY), "the synchronous standby to return")
    return dict(
        wait_event=event,
        budget_ms=BUDGET_MS,
        budget_elapsed=True,
        before=before,
        late_reply=result,
        after=snapshot(trial, tickets),
    )


def fail_orders(trial):
    """Exercise the stock and queue errors after three successful reservations."""
    trial.query(
        "a",
        """
      DO $test$
      DECLARE origin text;
      BEGIN
        BEGIN
          PERFORM * FROM duet_demo.reserve('r5','o5',5);
          RAISE EXCEPTION 'A reservation exceeded available inventory';
        EXCEPTION WHEN SQLSTATE 'P0002' THEN
          IF SQLERRM <> 'Insufficient inventory' THEN RAISE; END IF;
        END;
        -- This is a temporary fault inside an isolated test database.
        -- The constraint checks new messages and leaves existing ones in place.
        ALTER TABLE duet_demo.outbox ADD CONSTRAINT reject_next CHECK (false) NOT VALID;
        BEGIN
          PERFORM * FROM duet_demo.reserve('r6','o6',1);
          RAISE EXCEPTION 'The synthetic queue failure was ignored';
        EXCEPTION WHEN check_violation THEN
          GET STACKED DIAGNOSTICS origin = CONSTRAINT_NAME;
          IF origin IS DISTINCT FROM 'reject_next' THEN RAISE; END IF;
        END;
        ALTER TABLE duet_demo.outbox DROP CONSTRAINT reject_next;
      END
      $test$;
    """,
    )
    return dict(insufficient="P0002", outbox="23514")


def measure(trial):
    start_physical(trial, POLICY)
    check_roles(trial, POLICY)
    server = trial.query("a", "SHOW server_version")
    require(server == trial.query("b", "SHOW server_version"))
    require(trial.query("a", "SHOW synchronous_commit") == POLICY)
    require(trial.query("a", "SHOW synchronous_standby_names") == "FIRST 1 (duet_b)")
    sql = SQL.read_bytes()
    trial.query("a", sql.decode("utf-8"))
    cases, tickets = contested(trial)
    interrupted = late_reply(trial, tickets)
    # Observe both copies before attempting any synthetic duplicate.
    results = {}
    transactions = {}
    for name, (request, order, quantity) in REQUESTS.items():
        end = "ROLLBACK" if name == "new_id_new_order" else "COMMIT"
        sql_command = f"BEGIN; {request_sql(name)}; {COUNTS}; {end}"
        value, inside = trial.query("a", sql_command).splitlines()
        reply, ticket = outcome(value)
        reservations, pending, remaining = (int(x) for x in inside.split("|"))
        transactions[name] = dict(
            request=request,
            order=order,
            quantity=quantity,
            reservations=reservations,
            pending=pending,
            remaining=remaining,
            end=end.lower(),
        )
        results[name] = reply
        if name == "same_id":
            results["same_ticket"] = ticket == tickets[-1]
        if name == "new_id_new_order":
            require(ticket and ticket not in tickets)
        require(snapshot(trial, tickets) == interrupted["after"])
    failed = fail_orders(trial)
    check_roles(trial, POLICY)
    require(streaming(trial, POLICY))
    return dict(
        server=server,
        sql_sha256=hashlib.sha256(sql).hexdigest(),
        **cases,
        interrupted=interrupted,
        requests=results,
        transactions=transactions,
        failed_orders=failed,
        final=snapshot(trial, tickets),
    )


def record(local_only):
    pin = read_pins(ROOT / "engines.lock.json")["postgres"]
    docker = preflight()
    ensure_image(pin, local_only=local_only)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-lab-") as folder:
        with Arena(Path(folder), "postgres") as arena:
            print("Checking synthetic reservations on", arena.prefix + "-*", flush=True)
            trial = Trial(arena, None, pin["image"])
            result = measure(trial)
    return dict(
        schema=1,
        docker=docker,
        image=pin["image"],
        observed_at=datetime.now(timezone.utc).isoformat(),
        **result,
    )


def validate(data):
    """Allow only the observed fields and exact types. Never display raw input."""
    try:
        stamp = datetime.fromisoformat(data["observed_at"])
        require(stamp.utcoffset() == timezone.utc.utcoffset(None))
        require(stamp.isoformat() == data["observed_at"])
        if "guests" in data:
            environment = {"guests": GUEST_ENV}
            for key, minimum in (("packet_drop_ms", BUDGET_MS), ("packets_dropped", 1)):
                require(type(data[key]) is int and minimum <= data[key] < 2**53)
                environment[key] = data[key]
        else:
            require(re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?[a-zA-Z0-9.+_-]*", data["docker"]))
            pin = read_pins(ROOT / "engines.lock.json")["postgres"]
            environment = dict(docker=data["docker"], image=pin["image"])
        before = {n: dict(reservations=2, pending=2, remaining=7) for n in "ab"}
        after = {n: dict(reservations=3, pending=3, remaining=4) for n in "ab"}
        expected = dict(
            schema=1,
            **environment,
            observed_at=data["observed_at"],
            server="16.16 (Debian 16.16-1.pgdg13+1)",
            sql_sha256=hashlib.sha256(SQL.read_bytes()).hexdigest(),
            probe=dict(blocked=True, rows=0),
            committed=dict(blocked=True, first="applied", second="replayed", same_ticket=True),
            rolled_back=dict(blocked=True, first="applied", second="applied", same_ticket=False),
            interrupted=dict(
                wait_event="SyncRep",
                budget_ms=BUDGET_MS,
                budget_elapsed=True,
                before=before,
                late_reply="applied",
                after=after,
            ),
            requests=dict(
                same_id="replayed",
                same_ticket=True,
                changed_quantity="request_mismatch",
                changed_order="request_mismatch",
                changed_id="order_taken",
                new_id_new_order="applied",
            ),
            transactions={
                name: dict(
                    request=request,
                    order=order,
                    quantity=quantity,
                    **(
                        dict(reservations=4, pending=4, remaining=1, end="rollback")
                        if name == "new_id_new_order"
                        else dict(**after["a"], end="commit")
                    ),
                )
                for name, (request, order, quantity) in REQUESTS.items()
            },
            failed_orders=dict(insufficient="P0002", outbox="23514"),
            final=after,
        )
        require(exact(data, expected))
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        raise LabError("Invalid reservation drill recording.") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", type=Path, help="use two new disposable local PostgreSQL containers")
    mode.add_argument("--replay", type=Path, help="check a saved result without Docker")
    parser.add_argument(
        "--local-only", action="store_true", help="require the pinned Docker image to be preloaded"
    )
    args = parser.parse_args()
    if args.local_only and not args.record:
        parser.error("--local-only requires --record")
    if args.record:
        if not args.record.parent.is_dir() or os.path.lexists(args.record):
            parser.error("choose a new output file in an existing directory")
        data = record(args.local_only)
    else:
        data = read_recording(args.replay or ROOT / "examples/reservations.json")
    validate(data)
    if args.record:
        publish(args.record, json.dumps(data, indent=2) + "\n")
    print("One statement returned 0 rows while the conflicting insertion committed.")
    print(
        "After commit, the second call returned the original ticket. After rollback, it created a new one."
    )
    print(
        f"The client wait expired after {BUDGET_MS} ms in SyncRep. The original request completed after reconnection."
    )
    print("A changed payload or another request for the same order was refused.")
    print("Changing both IDs left 1 unit before rollback. The extra reservation was rolled back.")
    print("Insufficient stock and a failed outbox insert both left all three tables unchanged.")
    print(
        "Both copies have 3 reservations, 3 pending messages, 4 remaining units. No messages were sent."
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, LabError, ValueError) as exc:
        print(f"Reservation drill failed. {exc}", file=sys.stderr)
        sys.exit(1)
