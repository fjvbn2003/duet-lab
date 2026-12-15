# When does PostgreSQL return success?

[한국어](postgres.ko.md) · [Compare the tools](compare.md#pgduet) · [Test code](../duet_lab/postgres_control.py) · [macOS recording](../examples/postgres.json) · [Ubuntu recording](../examples/postgres.linux.json)

We used the same PostgreSQL 16.16 image for four fresh pairs on each
Docker host. Both sides could read `v1`. We disconnected the replication
link, inserted `v2` on A exactly once and asked both nodes for the latest
value from other sessions. B stayed available for reads. We reconnected
the same two nodes and verified both original rows and both roles.
No node was promoted. The results matched on macOS arm64 and Ubuntu amd64.

| Setup | Values on A / B while disconnected | When the client got success | First read on B after success |
| --- | --- | --- | --- |
| Built-in asynchronous streaming | v2 / v1 | During partition | v1 |
| Streaming with a named standby and `remote_apply` | v1 / v1 | After reconnect | v2 |
| Same named standby, transaction set to `local` | v2 / v1 | During partition | v1 |
| pgduet with one client writing on A | v2 / v1 | During partition | v1 |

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
still saw the server default. The last pair used bidirectional logical
replication on the same table and wrote only on A.

We identified the outstanding INSERT by its exact statement in
[pg_stat_activity](https://www.postgresql.org/docs/16/monitoring-stats.html).
Two samples at least one second apart had to show the `IPC` wait
`SyncRep` with the client still waiting. A timeout, a slow query or a
client error fails the test. After reconnect we required the original
command to succeed without retry. The first read on B then had to return
`v2`. In the other three cases we required a successful acknowledgement
and checked B **before** restoring the link. All four ended on `v2 / v2`.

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

Each pair ran on one machine. This measures acknowledgement and visibility
for one INSERT through a network partition. It does not measure crash
durability, throughput, maximum lag, transactions in flight at power loss
or the behavior of a failover manager.
