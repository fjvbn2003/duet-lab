# When does PostgreSQL return success?

[한국어](postgres.ko.md) · [Compare the tools](compare.md#pgduet) · [Test code](../duet_lab/postgres_control.py) · [macOS recording](../examples/postgres.json) · [Ubuntu recording](../examples/postgres.linux.json) · [Two separate hosts](../examples/postgres.guests.json)

If both servers accept the same order ID, [compare orders 52 and 53](https://fjvbn2003.github.io/duet-lab/cases/pgduet.html#two-clocks).
In that [separate trial](validation.md#pgduet-pair), B received the second write both times. Its value survived for just one of the two orders.

The orders can match while only one node has a receipts table.
[Compare exit codes 0, 2 and 1 for receipt 43](https://fjvbn2003.github.io/duet-lab/cases/pgduet.html#missing-receipt)
and [check the two setup paths](validation.md#receipt-inventory).

[Try five retries after a timeout](https://fjvbn2003.github.io/duet-lab/orders.html?lang=en)
or inspect the [single-writer reservation function](reservations.md). The
function checks both request ID and order ID in a separate experiment.

We used the same PostgreSQL 16.16 image for six fresh pairs on each
Docker host. Both sides could read `v1`. We disconnected the replication
link, inserted `v2` on A exactly once and asked both nodes for the latest
value from other sessions. B stayed available for reads. We reconnected
the same two nodes and verified both original rows and both roles.
No node was promoted. The results matched on macOS arm64, Ubuntu amd64 and
a second setup with the two replicas on separate Rocky Linux VMs.

| Setup | Values on A / B while disconnected | Client response | First read on B after the response |
| --- | --- | --- | --- |
| Built-in asynchronous streaming | v2 / v1 | During partition | v1 |
| Streaming with a named standby and `remote_apply` | v1 / v1 | After reconnect | v2 |
| Same named standby, transaction set to `local` | v2 / v1 | During partition | v1 |
| pgduet with one client writing on A | v2 / v1 | During partition | v1 |
| Same synchronous setup, wait cancelled | v2 / v1 | Exit 0 with warning during partition | v1 |
| Same synchronous setup, 5 s statement timeout | v1 / v1 | After reconnect | v2 |

**For a debit that must reach the other node before success**, investigate
a single writer and [synchronous streaming replication](https://www.postgresql.org/docs/16/warm-standby.html#SYNCHRONOUS-REPLICATION).
Keep promotion manual. A missing standby can leave commits waiting, so set a
budget for depleted connections and uncertain client outcomes. If independent
edits during an outage matter more and one complete version can win each
row, test [pgduet](https://github.com/fjvbn2003/pgduet) with your own conflicts.
Restricting application grants to one writer leaves pgduet asynchronous.

## How to repeat it

Use a disposable local Docker engine, Python 3.9 or newer and Bash.
The lab downloads [pinned sources and an image](../engines.lock.json).
It uses fresh databases, synthetic rows, random credentials and private
replication addresses. It accepts no production DSN and exposes no host port.
Run from a trusted checkout. Choose a new path for the optional JSON file.

```sh
./duet-lab compare-postgres --json commits.json
```

For the first three runs we took a [base backup](https://www.postgresql.org/docs/16/app-pgbasebackup.html)
of A into B, started B in recovery and checked that A had one streaming
receiver called `duet_b`. The first run had no named synchronous standby.
For the next two, we verified `synchronous_standby_names = 'FIRST 1 (duet_b)'`
and `synchronous_commit = 'remote_apply'`. In the third run just the `v2`
transaction changed its own setting. We checked that a new connection
still saw the server default. The fourth pair used bidirectional logical
replication on the same table and wrote only on A.

We identified the outstanding INSERT by its exact statement in
[pg_stat_activity](https://www.postgresql.org/docs/16/monitoring-stats.html).
In the uninterrupted synchronous case two samples at least one second apart had to show the `IPC` wait
`SyncRep` with the client still waiting. A timeout, a slow query or a
client error fails the test. After reconnect we required the original
command to succeed without retry. The first read on B then had to return
`v2`. For async, local override and pgduet we required a successful acknowledgement
and checked B **before** restoring the link. All six pairs showed `v2 / v2` after reconnecting and before testing duplicate IDs.

## Exit code 0 with a warning

On a fifth pair we repeated the named synchronous configuration. This
time we explicitly cancelled **the wait for replication** on A. We
identified one test backend by application name, database, exact statement
and `IPC/SyncRep`. Separate sessions read `v1` from A and B. We checked
the same backend ID and wait again before calling
[pg_cancel_backend](https://www.postgresql.org/docs/16/functions-admin.html#FUNCTIONS-ADMIN-SIGNAL)
on that one test session. No host or production database can be supplied.

The process returned status **0** with `INSERT 0 1`. The client also
received a warning about the cancelled wait and a detail describing the
local commit. We checked both messages against
[the cancellation branch of `SyncRepWaitForLSN` in PostgreSQL 16.16](https://github.com/postgres/postgres/blob/REL_16_16/src/backend/replication/syncrep.c).
A could read `v2` while B still showed `v1`. B got the row after the link
healed, without a retry. The server setting was still `remote_apply`.
A silent disconnect or a timeout at another stage can behave differently.
If you need a second copy, preserve driver notices and confirm the original
operation on B before treating that condition as met.

### Could the same request run twice?

Only after verifying both original rows on both nodes did we try three
more inserts on that last disposable pair. We used a primary key on
`id` and [ON CONFLICT (id) DO NOTHING RETURNING id](https://www.postgresql.org/docs/16/sql-insert.html#SQL-ON-CONFLICT).
For each conflict we read back the stored payload separately.

| Submitted after recovery | Returned ID | Stored result |
| --- | --- | --- |
| ID 2, v2 again | None | Same ID and same value. Two rows remain. |
| ID 2, different payload | None | Old v2 stays. The application must detect the mismatch. |
| New ID 3, v2 again | 3 | Three rows. Both nodes now have two rows carrying v2. |

A uniqueness constraint protects a specific key. It cannot identify a
second business action with another ID. Preserve the original ID, include
the intended payload in the check and investigate any external effects
before retrying. This example has no concurrent writers, payment system
or message publisher. The two checks are separate SQL statements.
[Keep uncertain outcomes separate](attempts.md) when reviewing an incident.

## Is a five-second query timeout enough?

We set [statement_timeout](https://www.postgresql.org/docs/16/runtime-config-client.html#GUC-STATEMENT-TIMEOUT)
to 5,000 ms. It cancelled a nine-second `pg_sleep` query. Then on the same
primary with a new connection, we checked the setting in the session
that sent a single, implicit-transaction INSERT. We interrupted replication
before the INSERT. The client had no response when the same backend was
observed in `SyncRep` again, more than six seconds after the first sample.

| Deployment | Interval between wait checks | A / B at second check | B after client success |
| --- | ---: | --- | --- |
| macOS Docker | 6,229 ms | v1 / v1 | v2 |
| Ubuntu Docker | 6,109 ms | v1 / v1 | v2 |
| Rocky Linux, two hosts | 6,375 ms | v1 / v1 | v2 |

These intervals measure when we looked. The client was still waiting.
We then restored the link and got a successful response without a warning.
In [`finish_xact_command` in PostgreSQL 16.16](https://github.com/postgres/postgres/blob/REL_16_16/src/backend/tcop/postgres.c),
the server disables the statement timer before calling `CommitTransactionCommand`.
This client used psql with separate simple commands. Check your driver's
query protocol, transaction boundaries and cancellation behavior separately.
Set an application deadline, bound the number of waiting requests, and
retain their IDs if the client gives up before learning the outcome.

## How we checked the second host

The Docker command above creates two containers per run on one machine.
We also repeated each case on a new pair of rootless Podman containers on
two Rocky Linux 9.8 guests on separate Kubernetes workers with SELinux
enforcing. PostgreSQL communicated over WireGuard. On B we dropped only
the PostgreSQL packets exchanged with A and checked counters for every
case. Each node remained readable locally. We removed the packet filter,
observed the original pair and removed each test pair and its volumes.
The [host recording](../examples/postgres.guests.json) includes the
image digest, observed values and packet counts. The `packet_drop_ms`
measurement includes managing the test filter. It cannot predict how long
a production network disruption will last.

Schema 3 retains the client response and retry control from `cancel_wait`,
and the effective setting, timeout control and elapsed observation in
`statement_timeout`. We still validate four-case schema 1 and five-case
schema 2 inputs. Rebuilding the comparison requires all three schema 3
recordings to agree on every outcome, except for the interval between polls.

## Check the real write path

- Verify A's current streaming receiver, standby name and synchronous
  state. Confirm B is still in recovery. Check the
  [commit policy](https://www.postgresql.org/docs/16/runtime-config-wal.html#GUC-SYNCHRONOUS-COMMIT)
  **inside the application's actual transaction** after any pooler or
  session initialization. `on` with no synchronous standby waits only for
  local flush. With a synchronous standby, remote flush and replay
  give different read visibility.
- If a client stops waiting, preserve its request ID. Check whether the
  transaction committed before any replay. A missing response is
  inconclusive. Compare [independent receipts](reconciliation.md) as well.
- For recovery, fence the old writer externally and verify your backups,
  logs and business records before an operator approves any role change.

This experiment measures acknowledgement and visibility
for one INSERT through a network partition. It does not measure crash
durability, throughput, maximum lag, transactions in flight at power loss
or the behavior of a failover manager.
