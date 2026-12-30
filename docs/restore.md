# The restore finished. Where are 03 and 04?

[한국어](restore.ko.md) · [Compare the two backups](https://fjvbn2003.github.io/duet-lab/recovery.html?engine=etcd&lang=en&after=both) · [Duet Lab](../README.md)

We had two etcd snapshots. Both were 20,512 bytes. Each matched the SHA-256
we recorded when we took it. Then we restored them one at a time.

| Snapshot | Bytes | Restored IDs | Acknowledged IDs missing from this copy |
| --- | ---: | --- | --- |
| After 02 | 20,512 | 01, 02 | 03, 04 |
| After 04 | 20,512 | 01, 02, 03, 04 | None |

The diagram uses two digits for each ID. The [test](../duet_lab/events.py)
writes 03 under the key `event/3` with the value `v3`.

A accepted 03 and 04 after the first backup. That snapshot was intact,
but it could never contain those two writes. The two files have different
digests. Look for `"engine": "etcd"` in the [macOS](../examples/restores.json)
and [Ubuntu](../examples/restores.linux.json) recordings. Your file sizes
and digests may differ.

**For a handover drill**, open the [comparison](https://fjvbn2003.github.io/duet-lab/recovery.html?engine=etcd&lang=en&after=both)
and choose **Print both restores**. Suppose only the first backup survived.
Write down the missing IDs. Can you show your teammate where to find the original replies?

## Run on a disposable host

From the repository root, use a local Docker Engine with a Unix socket on
Linux or macOS, Python 3.9+, Bash and OpenSSL. Reserve space for the images
and two temporary nodes. The command downloads and checks the
[pinned clients](../clients.lock.json) and [images](../engines.lock.json). It accepts no external DSN,
backup path or production target. Use fresh filenames.

```sh
./duet-lab restore postgres --json pg.json --report pg.html
./duet-lab restore all --json drills.json --report restores.html
./duet-lab replay drills.json --report reviewed.html
cmp restores.html reviewed.html
```

To repeat just the etcd case, use the same setup and run these commands. A silent `cmp` means the live report and the replay match.

```sh
./duet-lab restore etcd --json etcd.json --report etcd.html
./duet-lab replay etcd.json --report etcd-replay.html
cmp etcd.html etcd-replay.html
```

For an offline replay, use either the [macOS recording](../examples/restores.json)
or the [Ubuntu recording](../examples/restores.linux.json).

```sh
./duet-lab replay examples/restores.linux.json --report linux.html
```

### If the isolated server does not start

A failed readiness check stops the drill. Keep the original backups and
do not redirect traffic. Check the engine name and the two exit codes.

```text
Cannot start isolated mariadb (container exited, exit 37, OOMKilled=false, probe exit 1).
```

This example uses a deliberately stopped test process. `37` came from
the process, `1` from the probe. Even exit 0 from a server that stopped
before the probe succeeded is a failure. If `OOMKilled=true`, check the
memory limit and host pressure. If `running` appears after 120 seconds,
the process was still running when checked. Check free disk space,
storage latency and available memory before repeating the drill on an
idle host with fresh output filenames. A timeout alone cannot identify
the cause or tell you whether a backup is usable.

The lab polls readiness, never restarts a failed server and never retries
the import. A Docker error can end the test earlier. The message omits
server logs, credentials and container IDs. [Docker inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
supplies the selected state fields. Keep local diagnostics private.

## What happens

1. Start A and B and write immutable events 01 and 02 on A. Record a
   client receipt only after the server accepts the operation. Confirm both
   payloads on both nodes, then take a checkpoint of A.
2. Disconnect replication. Acknowledge 03 and 04 on A, observe a failed
   health check and compare three authenticated event exports. A has four
   rows. B is missing the last two.
3. Reconnect. Wait for both nodes to agree with the client. Take a second
   checkpoint on A and run each tool's verification. Remove **both**
   service nodes and their lab resources. A cleanup failure stops the drill.
4. Read each checkpoint back in a separate, disposable container using
   [Docker's none network](https://docs.docker.com/engine/network/drivers/none/).
   Shut it down before reading the next. Check size and SHA-256 against the
   values recorded at backup time. Compare every restored ID and payload
   with the expected rows and the four independent receipts.

No promotion or traffic change takes place. Each trial uses a single writer.
An earlier copy can be technically valid and still require later events
to meet a recovery objective. Exit 0 means that the **experiment** observed
both the expected shortfall and the complete later restore. It never approves
a production cutover.

## What each backup includes

| Engine argument | How the checkpoint is read back | Outside the test |
| --- | --- | --- |
| `postgres` | [Custom pg_dump archive](https://www.postgresql.org/docs/16/app-pgdump.html) of `app`, restored with [pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html) in a single transaction | Global roles, replication publications and subscriptions, WAL recovery |
| `mariadb` | [mariadb-dump](https://mariadb.com/docs/server/clients-and-utilities/backup-restore-and-import-clients/mariadb-dump) of the InnoDB test database using a consistent transaction, loaded into a fresh instance | Accounts, replication state and binlog replay |
| `valkey` | Synchronous [RDB snapshot](https://valkey.io/topics/persistence/) checked by `valkey-check-rdb` and loaded into an empty server | AOF recovery, expiry during downtime, application caches |
| `etcd` | `etcdduet backup`, [etcdutl snapshot restore](https://etcd.io/docs/v3.7/op-guide/recovery/) and authenticated TLS reads in an isolated member | Live membership changes, revision bump and external watches |
| `clickhouse` | [Native](https://clickhouse.com/docs/interfaces/formats/Native) rows of `app.events` loaded into a new MergeTree table using [clickhouse local](https://clickhouse.com/docs/operations/utilities/clickhouse-local) | Other tables, original DDL, Keeper state and permissions |
| `seaweedfs` | The four possible numbered text files under `/events` and their names, copied via the [Filer API](https://github.com/seaweedfs/seaweedfs/wiki/Filer-Server-API) into a fresh filer | File metadata, volume layout, ACLs, versions and other objects |

The two recordings used macOS arm64 with Docker Desktop and Ubuntu amd64
with Docker in KubeVirt. Each recording covers six independent pairs.
Restore time includes starting and removing the isolated container, reading
the fixture and checking its digest. It excludes the initial pair setup and
image downloads. A small four-event trial cannot predict service recovery
time or maximum data loss.

The [fixture](../duet_lab/events.py), [orchestration](../duet_lab/restore.py),
[isolated readers](../duet_lab/isolated.py) and [evidence validator](../duet_lab/recovery_view.py)
are available for review. Only counts, timings, digests and public version
references remain after success. The replay validates the structure and
expected outcomes. A JSON file alone cannot establish who ran the trial.

## Before using this pattern in a service

Set a tolerated loss and outage duration. Protect independent historical
backups off the two hosts. Rehearse the actual schema, permissions, secrets,
restore path and production-sized workload in a separate environment.
Record and investigate unknown outcomes, [reconcile client receipts](reconciliation.md)
and confirm the old writer is independently fenced. Require a named operator
to review the differences and approve recovery before restoring traffic.
