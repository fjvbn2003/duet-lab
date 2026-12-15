"""Compare the client acknowledgement boundary on fresh disposable PostgreSQL pairs."""

import re
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from .arena import LabError, run
from .recovery_view import exact
from .trials import until

LEGACY_MODES = ("async", "remote_apply", "local_override", "pgduet")
MODES = (*LEGACY_MODES, "cancel_wait")
SYNCHRONOUS_STANDBY = ("remote_apply", "local_override", "cancel_wait")
# The signal is restricted to one fresh local container and one known request.
# Check the same pid, statement and wait event again in the cancellation query.
APP = "duet_lab_sync_cancel"
INSERT = "INSERT INTO events VALUES (2, 'v2')"
PENDING = f"""
FROM pg_stat_activity
WHERE datname = current_database() AND pid <> pg_backend_pid()
  AND backend_type = 'client backend' AND state = 'active'
  AND wait_event_type = 'IPC' AND wait_event = 'SyncRep'
  AND query = $${INSERT}$$
"""
WAIT_SQL = "SELECT count(*) " + PENDING
TARGET = PENDING + f" AND application_name = '{APP}'"
WAIT_WARNING = "WARNING:  canceling wait for synchronous replication due to user request"
LOCAL_DETAIL = (
    "DETAIL:  The transaction has already committed locally, "
    "but might not have been replicated to the standby."
)


def valid_pid(value):
    return isinstance(value, str) and re.fullmatch("[1-9][0-9]{0,9}", value) and int(value) < 2**31


def waiting_pid(trial):
    result = trial.query("a", "SELECT pid " + TARGET)
    if result != "" and not valid_pid(result):
        raise LabError("Expected a single identified synchronous wait.")
    return result


def cancel_target(trial, pid):
    if not valid_pid(pid) or waiting_pid(trial) != pid:
        raise LabError("The original wait is no longer identifiable.")
    sql = "SELECT pg_cancel_backend(pid) " + TARGET + f" AND pid = {int(pid)}"
    if trial.query("a", sql) != "t":
        raise LabError("Could not cancel the test wait exactly once.")


def send_cancellable(trial):
    a = trial.a
    return run(
        [
            "docker",
            "exec",
            "-e",
            "PGAPPNAME=" + APP,
            a.ids[a.name("a")],
            "psql",
            "-X",
            "-U",
            "postgres",
            "-d",
            "app",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            INSERT,
        ],
        env=a.env,
        cwd=a.root,
        timeout=45,
        purpose="disposable synchronous commit",
    )


def cancel_reply(p):
    if (
        p.returncode != 0
        or p.stdout != "INSERT 0 1"
        or p.stderr.splitlines() != [WAIT_WARNING, LOCAL_DETAIL]
    ):
        raise LabError(
            "Expected the synchronous wait warning and local commit detail with INSERT success."
        )
    return dict(exit=p.returncode, status=p.stdout, local_commit_warning=True)


def cancel_and_observe(trial):
    """Cancel a confirmed SyncRep wait on this disposable pair only. Never reissue an uncertain write."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        trial.cut()
        try:
            write = pool.submit(send_cancellable, trial)

            def waiting():
                pid = waiting_pid(trial)
                if write.done():
                    raise LabError("The disposable INSERT returned before cancellation.")
                return pid

            pid = until(waiting, "the test INSERT to reach IPC/SyncRep", timeout=15)
            before = trial.read()
            if before != ("v1", "v1"):
                raise LabError("The transaction became visible before cancellation.")
            cancel_target(trial, pid)
            try:
                reply = cancel_reply(write.result(timeout=12))
            except FutureTimeout as exc:
                raise LabError("No client response after cancelling the test wait.") from exc
            during = trial.read()
            if during != ("v2", "v1"):
                raise LabError("Expected the locally committed event on A only.")
        finally:
            trial.heal()
    until(lambda: trial.read() == ("v2", "v2"), "standby replay after cancellation")
    after = trial.read()
    if after != ("v2", "v2"):
        raise LabError("The original event is missing after reconnecting.")
    return dict(
        ack="warning_during_cut",
        during=list(during),
        before_cancel=list(before),
        first_read_b=during[1],
        after=list(after),
        sync_rep_waits=2,
        client=reply,
    )


def retry_control(trial):
    """After recovery, try fake duplicates with and without the original ID. No outside side effects."""
    statement = "INSERT INTO events VALUES ({}, '{}') ON CONFLICT (id) DO NOTHING RETURNING id"
    outcomes = {}
    for label, body in (("same_id", "v2"), ("changed_body", "different")):
        if trial.query("a", statement.format(2, body)) != "":
            raise LabError("The original ID unexpectedly allowed another insert.")
        original = trial.query("a", "SELECT value FROM events WHERE id = 2")
        if original != "v2":
            raise LabError("The stored payload changed after an ID conflict.")
        outcomes[label] = "existing_match" if body == original else "existing_mismatch"
    check_rows(trial)
    if trial.query("a", statement.format(3, "v2")) != "3":
        raise LabError("Expected one extra event under the new ID.")
    outcomes["new_id"] = "inserted"
    counts = []
    for node in "ab":
        values = trial.query(node, "SELECT id, value FROM events ORDER BY id")
        if values != "1|v1\n2|v2\n3|v2":
            raise LabError("Expected the second payload twice after using a new ID.")
        counts.append(sum(row.endswith("|v2") for row in values.splitlines()))
    return dict(copies_of_v2=counts, **outcomes)


def write_once(trial, mode):
    if mode != "local_override":
        trial.write("v2")
        return
    # Same named synchronous standby and same INSERT. Only the client
    # transaction's own commit setting changes.
    policy = trial.query(
        "a",
        "BEGIN; SET LOCAL synchronous_commit = 'local'; SHOW synchronous_commit; "
        "INSERT INTO events VALUES (2, 'v2'); COMMIT",
    )
    if policy != "local":
        raise LabError("Expected a transaction-local commit setting.")


def cut_and_observe(trial, mode):
    """Reconnect on failure too. Never cancel or retry an uncertain transaction."""
    if mode not in LEGACY_MODES:
        raise LabError("Unknown PostgreSQL policy.")
    waits = 0
    with ThreadPoolExecutor(max_workers=1) as pool:
        trial.cut()
        try:
            write = pool.submit(write_once, trial, mode)
            if mode == "remote_apply":

                def waiting():
                    result = trial.query("a", WAIT_SQL)
                    if write.done():
                        write.result()
                        raise LabError("Synchronous COMMIT returned before reconnecting.")
                    return result == "1"

                until(waiting, "the application INSERT to reach IPC/SyncRep", timeout=15)
                waits += 1
                time.sleep(1)
                during = trial.read()
                if not waiting():
                    raise LabError("The server left IPC/SyncRep before reconnection.")
                waits += 1
            else:
                write.result()
                during = trial.read()
                if during[0] != "v2":
                    raise LabError("The acknowledged INSERT is missing on A.")
            if during[1] != "v1":
                raise LabError("Expected a stale standby during the link cut.")
        finally:
            trial.heal()
        write.result()
    first_read_b = trial.read()[1] if waits else during[1]
    if waits and first_read_b != "v2":
        raise LabError("B was stale on the first read after remote_apply acknowledgement.")
    until(lambda: trial.read() == ("v2", "v2"), "replay of the original transaction")
    after = trial.read()
    if after != ("v2", "v2"):
        raise LabError("The reconnected copies disagree.")
    return {
        "ack": "after_heal" if waits else "during_cut",
        "during": list(during),
        "first_read_b": first_read_b,
        "after": list(after),
        "sync_rep_waits": waits,
    }


def check_roles(trial, mode):
    sql = "SELECT pg_is_in_recovery(), current_setting('transaction_read_only')"
    expected_b = "f|off" if mode == "pgduet" else "t|on"
    if [trial.query(n, sql) for n in "ab"] != ["f|off", expected_b]:
        raise LabError("Unexpected PostgreSQL roles or access policy.")
    return mode != "pgduet"


def streaming(trial, mode):
    state = "sync" if mode in SYNCHRONOUS_STANDBY else "async"
    receivers = trial.query("a", "SELECT application_name, state, sync_state FROM pg_stat_replication")
    return receivers == "duet_b|streaming|" + state


def check_rows(trial):
    for node in "ab":
        if trial.query(node, "SELECT id, value FROM events ORDER BY id") != "1|v1\n2|v2":
            raise LabError("Expected exactly two original events in both copies.")


def start_physical(trial, mode):
    a = trial.a
    a.env["POSTGRES_PASSWORD"] = a.env["PGPASSWORD"] = secrets.token_hex(24)
    a.claimed.append(a.name("a"))
    trial.postgres("a")
    a.identify(a.name("a"))

    def accepting(node):
        return (
            run(
                [
                    "docker",
                    "exec",
                    a.ids[a.name(node)],
                    "pg_isready",
                    "-h",
                    "127.0.0.1",
                    "-U",
                    "postgres",
                    "-d",
                    "app",
                ],
                env=a.env,
                timeout=5,
                accept=(0, 1, 2),
            ).returncode
            == 0
        )

    until(lambda: accepting("a"), "the primary to start")
    trial.query("a", "CREATE TABLE events(id integer PRIMARY KEY, value text NOT NULL)")
    # A fresh, replication-only password for this pair. Keep it out of argv,
    # files on the host, the observation record and error messages.
    a.env["PGPASSWORD"] = secrets.token_hex(24)
    primary = a.ids[a.name("a")]
    a.docker(
        "exec",
        "-i",
        "-e",
        "PGPASSWORD",
        primary,
        "psql",
        "-Xq",
        "-U",
        "postgres",
        "-d",
        "app",
        "-v",
        "ON_ERROR_STOP=1",
        stdin="\\getenv pw PGPASSWORD\nCREATE ROLE duet_stream LOGIN REPLICATION PASSWORD :'pw';\n",
    )
    a.docker(
        "exec",
        "-u",
        "postgres",
        primary,
        "sh",
        "-ec",
        r'''printf '\nhost replication duet_stream %s/32 scram-sha-256\n' "$1" >> "$PGDATA/pg_hba.conf"''',
        "sh",
        a.ip("b"),
    )
    if trial.query("a", "SELECT pg_reload_conf()") != "t":
        raise LabError("Failed to load the temporary replication access rule.")

    b = a.name("b")
    a.claimed.append(b)
    # Copy into a new anonymous volume belonging to B. The same B container
    # then starts in recovery. No third service or published port is needed.
    a.docker(
        "run",
        "-d",
        "--name",
        b,
        "--network",
        a.lan("b"),
        "--network",
        "name=%s,ip=%s" % (a.link, a.ip("b")),
        "--sysctl",
        "net.ipv4.tcp_syn_retries=2",
        "-e",
        "PGPASSWORD",
        "-e",
        "PGDATA=/var/lib/postgresql/data/standby",
        trial.image,
        "sh",
        "-ec",
        r"""
            mkdir -m 700 "$PGDATA"
            chown postgres:postgres "$PGDATA"
            gosu postgres pg_basebackup -w -R -D "$PGDATA" \
                -d "host=$1 user=duet_stream application_name=duet_b connect_timeout=3"
            exec docker-entrypoint.sh postgres -c wal_level=logical \
                -c wal_retrieve_retry_interval=1s -c wal_receiver_timeout=5s
        """,
        "sh",
        a.ip("a"),
    )
    a.identify(b)
    until(lambda: accepting("b"), "the streaming standby to start")
    until(lambda: streaming(trial, "async"), "one streaming standby")
    if mode in SYNCHRONOUS_STANDBY:
        trial.query("a", "ALTER SYSTEM SET synchronous_commit = 'remote_apply'")
        trial.query("a", "ALTER SYSTEM SET synchronous_standby_names = 'FIRST 1 (duet_b)'")
        if trial.query("a", "SELECT pg_reload_conf()") != "t":
            raise LabError("Failed to load synchronous standby settings.")
        until(lambda: streaming(trial, mode), "selection of the synchronous standby")


def measure(trial, mode):
    if mode == "pgduet":
        trial.start()
    else:
        start_physical(trial, mode)
    standby = check_roles(trial, mode)
    commit = trial.query("a", "SHOW synchronous_commit")
    names = trial.query("a", "SHOW synchronous_standby_names")
    if (commit, names) != (
        ("remote_apply", "FIRST 1 (duet_b)") if mode in SYNCHRONOUS_STANDBY else ("on", "")
    ):
        raise LabError("Unexpected commit policy on A.")
    server = trial.query("a", "SHOW server_version")
    if trial.query("b", "SHOW server_version") != server:
        raise LabError("The two PostgreSQL versions differ.")
    trial.write("v1")
    until(lambda: trial.read() == ("v1", "v1"), "the initial event on A and B")
    result = cancel_and_observe(trial) if mode == "cancel_wait" else cut_and_observe(trial, mode)
    if mode == "pgduet":
        trial.verify()
    else:
        until(lambda: streaming(trial, mode), "the original streaming policy")
    check_roles(trial, mode)
    check_rows(trial)

    if mode == "cancel_wait":
        # Only after both copies have the original two rows and roles.
        result["retry"] = retry_control(trial)
        check_roles(trial, mode)
    if trial.query("a", "SHOW synchronous_commit") != commit:
        raise LabError("The original server commit policy changed.")
    return dict(
        mode=mode,
        server=server,
        synchronous_commit=commit,
        synchronous_standby_names=names,
        b_in_recovery=standby,
        **result,
    )


def compare(root, binary, image):
    """Use a fresh pair per policy. A is the only application writer."""
    from .arena import Arena
    from .trials import Trial

    rows = []
    for mode in MODES:
        with Arena(root, "postgres") as arena:
            print(f"  {mode} on {arena.prefix}-*", flush=True)
            trial = Trial(arena, binary, image)
            rows.append(measure(trial, mode))
    return rows


def check_recording(data, pin):
    """Check the complete control before rendering a conclusion from it."""
    from datetime import datetime

    try:
        modes = MODES if data["schema"] == 2 else LEGACY_MODES
        if (
            set(data) != {"schema", "docker", "observed_at", "source", "image", "policies"}
            or type(data["schema"]) is not int
            or data["schema"] not in (1, 2)
            or data["image"] != pin["image"]
            or data["source"] != pin["commit"]
            or not re.fullmatch(r"\d+\.\d+(?:\.\d+)?[a-zA-Z0-9.+_-]*", data["docker"])
            or datetime.fromisoformat(data["observed_at"]).utcoffset() is None
            or not isinstance(data["policies"], list)
            or len(data["policies"]) != len(modes)
        ):
            raise ValueError
        server = data["policies"][0]["server"]
        if not re.fullmatch(r"\d+\.\d+[ a-zA-Z0-9.+()~_-]{0,127}", server):
            raise ValueError
        for mode, row in zip(modes, data["policies"]):
            named = mode in SYNCHRONOUS_STANDBY
            waiting = mode == "remote_apply"
            expected = dict(
                mode=mode,
                server=server,
                synchronous_commit="remote_apply" if named else "on",
                synchronous_standby_names="FIRST 1 (duet_b)" if named else "",
                b_in_recovery=mode != "pgduet",
                ack="after_heal" if waiting else "during_cut",
                during=["v1" if waiting else "v2", "v1"],
                first_read_b="v2" if waiting else "v1",
                after=["v2", "v2"],
                sync_rep_waits=2 if waiting else 0,
            )
            if mode == "cancel_wait":
                expected.update(
                    ack="warning_during_cut",
                    sync_rep_waits=2,
                    before_cancel=["v1", "v1"],
                    client=dict(exit=0, status="INSERT 0 1", local_commit_warning=True),
                    retry=dict(
                        same_id="existing_match",
                        changed_body="existing_mismatch",
                        new_id="inserted",
                        copies_of_v2=[2, 2],
                    ),
                )
            if not exact(row, expected):
                raise ValueError
    except (ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
        raise LabError(
            "Invalid or incomplete PostgreSQL comparison. Check the policy, pins and receipts."
        ) from exc
