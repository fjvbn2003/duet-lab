# Duet Lab

[한국어](README.ko.md) · [Try it in a browser](https://fjvbn2003.github.io/duet-lab/) · [Wiki](https://github.com/fjvbn2003/duet-lab/wiki) · [Search or save the guide](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en) · [Run a pilot](https://github.com/fjvbn2003/duet-lab/wiki/Pilot) · [CI](https://github.com/fjvbn2003/duet-lab/actions/workflows/ci.yml) · [Contribute](CONTRIBUTING.md)

Duet Lab is a collection of reproducible experiments for two-node systems. Break replication, then check the writes your application acknowledged against the data on each host. There is no automatic promotion. An operator must isolate the old writer, reconcile the data and approve recovery.

[**Which copy brings back order 43?**](https://fjvbn2003.github.io/duet-lab/backup.html?lang=en) Read three drawings, predict the results and check the restored rows. Save the exercise, film and captions in one file. For a two-person drill, open [Shift notes](https://fjvbn2003.github.io/duet-lab/shift.html?lang=en).

## The backup passes its checks. Order 43 is missing.

We took a SQLite snapshot after order 42. Order 43 arrived a moment later. On the first restore, `PRAGMA integrity_check(1)` returns `ok`. Run `SELECT id FROM orders ORDER BY id` and the only row is 42.

[![The source has orders 42 and 43. Only 42 is present in the first restore.](docs/diagrams/sqliteduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en&step=1)

[Replay the restore](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en&step=1) · [23-second GIF](docs/animations/sqliteduet.gif) · [12 illustrated cases](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills) · [Results by tool](https://fjvbn2003.github.io/duet-lab/cases/)

### Restore both snapshots locally

Use Git and Python 3.9+ with SQLite 3.31+ on Linux or macOS. You can run this without Docker or a database server.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
python3 -B duet-lab demo --fetch
```

`--fetch` downloads [a pinned copy](clients.lock.json) of sqliteduet from GitHub and checks its hash. The demo removes its temporary databases and key when it finishes. Compare the two restores in the output.

```text
2. The backup passed its check. Only order 42 came back. Order 43 was missing.
3. The first backup was rejected for the second request.
4. A new backup restored both orders, 42 and 43.
```

The receipt binds the first backup to the first request. B refuses it for the second request. After a restore, compare the rows you can read with the orders your application accepted.

**What if the database bytes match exactly?** [See which files B keeps](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Same-data). Run `python3 -B duet-lab demo --same-data --fetch` in the checkout above to try it. RC1 and RC2 do not include this option.

You can read both orders and still have a backup that `restore` refuses. [Choose a stopping point](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#SQLite-stop) or compare 00:12 and 00:19 in the [36-second film](https://fjvbn2003.github.io/duet-lab/clips/backup.en.mp4).

### Run the exercise offline

**Using s3duet from RC1 or RC2?** Object data can match even when metadata such as a store number is missing. [Check the original record before recovery](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints).

**[Get the offline kit](https://fjvbn2003.github.io/duet-lab/download.html?lang=en)** · [v0.1.0-rc.2 prerelease](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) · [Verify the files](docs/release.md) · [Step by step](https://github.com/fjvbn2003/duet-lab/wiki/First-restore)

Verify `Duet-offline.zip`, extract it into an empty folder and open `Duet/START.en.html` for the recordings. For a real restore, use the same Python and SQLite requirements as above. Open a terminal **in the extracted `Duet` folder**.

```sh
python3 -B duet-lab/duet-lab doctor --evidence . &&
python3 -B duet-lab/duet-lab demo
```

The exercise creates a temporary database only after the client matches its trial
record and the local checks pass. If either check fails, stop and verify the download.
RC1 predates `--evidence`.

The illustrated cases and animations are on `main` and the website. They were added after RC2.
See [prerequisites, installation and rollback](docs/deployment.md).

**Two copies say `pgduet 0.1.0`.** [Find the file left behind after a rollback](https://fjvbn2003.github.io/duet-lab/identify.html?lang=en) or [check a folder without running its programs](docs/identify.md). The `identify` command is available on `main`. RC1 and RC2 predate it.

[What if both servers still use the old kit?](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Client-rollout) Try steps 1 and 3. On `main`, `deploy compare` checks each host’s installation record against the approved tar.

[Who signed the file for B?](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Signed-clients) Try [the handover exercise](docs/deployment.md#what-if-both-files-came-from-a) with two disposable keys.

For a team drill, [compare the results with your loss and recovery time limits](https://fjvbn2003.github.io/duet-lab/pilot.html?lang=en).

Using RC1 for a two-host trial? [Check the Python requirement, ClickHouse stop order and SeaweedFS file checks](docs/release.md#rc1-field-notes).
For a deployment review, [verify the build provenance and both SBOMs](docs/release.md).
The kit and client inventories list source commits, declared licenses and file hashes.

**Already using HAProxy?** [Check the destination and approval rules](docs/deployment.md#check-the-proxy-separately).
`deploy` does not replace a running proxy configuration.

## When is the built-in tool enough?

[Compare 12 workflows](https://fjvbn2003.github.io/duet-lab/compare.html)
or read the [decision table](docs/compare.md). Try a deleted branch, an
old SQLite snapshot or an uncertain ClickHouse insert. Each comparison
identifies what we ran, what comes from upstream docs and what can still
go wrong. The [Git and SQLite controls](examples/controls.json) run on a
laptop without containers.

[What did B confirm?](docs/confirmations.md) MariaDB acknowledged a row
before we could read it on B. With Valkey we could read a key without an
AOF sync on B. Replay both cases with `python3 -m duet_lab.confirmations`.

In our [PostgreSQL test](docs/postgres.md), the asynchronous writer
returned success while B still showed `v1`. With a named standby and
`remote_apply` the client waited until B had applied `v2`. Setting only
the application's transaction to `local` changed the result. Cancelling the
replication wait returned exit code 0 and a warning while B still showed
`v1`. A five-second statement timeout left the client waiting for replication.
Run `./duet-lab compare-postgres` to check all six cases and see
what happens when a retry uses a new ID.

[Orders 52 and 53](https://fjvbn2003.github.io/duet-lab/cases/pgduet.html#two-clocks) both went to A first and B second.
Only order 52 kept A’s value after replication resumed. Compare the two servers’ row timestamps.

[Try a second click](https://fjvbn2003.github.io/duet-lab/orders.html?lang=en)
after the app stops waiting. The same order with a new request ID was refused.
With two new IDs the test reserved three more units. See the
[SQL and two-host observations](docs/reservations.md) before adapting this
single-writer pattern.

[An order deleted between snapshots](docs/sqlite.md) appeared in a
Litestream restore to the intermediate transaction ID. Neither requested
file contained the order. We restored all four files and checked the
order IDs individually.

In the [SeaweedFS interruption test](docs/seaweed.md), B received new
heartbeats but could read just 2 of 12 expected files in one case.
Run `./duet-lab compare-seaweedfs` to try four interruption points.
[Compare two VM trials](https://fjvbn2003.github.io/duet-lab/scans.html?lang=en) where we killed A early. After a sync pause B read two files.
After a network cut B read twelve. Both trials used the same two hosts.

## Try it offline

Download this repository, open [docs/index.html](docs/index.html) locally,
or render the [recording](examples/results.json) yourself. The page is one
file. It works offline, has no analytics and switches between English and Korean.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
./duet-lab replay --report report.html
```

On `main`, open **View all readings** below the replay or the
[restore drill](docs/recovery.html) to print the times for every engine in your file.
Press Esc to return to the same step. If your browser blocks scripts, both
reports open directly to the bilingual table. RC2 predates this view.

## Take the tools offline

[Build or download a verified archive](docs/bundle.md) of the twelve tested
tools. You can select a subset, carry it into a restricted network and verify
the unpacked commands against a separate approved record. No package manager
or root installation is required. Bring Duet Lab and engine images separately.

```sh
./duet-lab bundle build --fetch --out duet-tools.tar
./duet-lab bundle verify duet-tools.tar --expect-sha256 "$(awk 'NR == 1 {print $1}' examples/duet-tools.sha256)"
```

**Already installed?** See [which host to switch first](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Client-rollout)
and the [update and rollback commands](docs/deployment.md). When moving
from RC2 to this build, use the newer Lab for rollback too.

## Run your own drill

The recording below shows Valkey during a partition. [Replay the six engines](https://fjvbn2003.github.io/duet-lab/) to compare health probes, returned values and elapsed times. The [tool guide](https://fjvbn2003.github.io/duet-lab/tools.html?lang=en) also covers backups and transfers.

[![Two local Valkey nodes during a partition. A serves v2 and B serves v1. Open the replay to switch engines and step through the experiment.](examples/preview.png)](https://fjvbn2003.github.io/duet-lab/)

Use a disposable Linux or macOS development host with Python 3.9+, Bash,
OpenSSL and a local Docker Engine via a Unix socket. No pip packages.
The first run downloads pinned images and hash-checked source files.

```sh
./duet-lab run valkey --json run.json --report valkey.html
./duet-lab run all --json all.json --report six.html
```

The lab creates separate networks, volumes and random container names.
It disconnects only the test replication link. It leaves the operator in
charge of write ownership throughout. Review the [drivers](clients.lock.json) and [images](engines.lock.json)
before executing. Use a fresh output name, or opt into replacement with `--replace`.

| Try `./duet-lab run …` | What B reads during a partition | Deployment tool and two-VM evidence |
| --- | --- | --- |
| `valkey` | A replica GET can lag the primary | [valkeyduet](https://github.com/fjvbn2003/valkeyduet) · [trial](https://github.com/fjvbn2003/valkeyduet/blob/main/test/results/operations.md) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=en&step=3) |
| `postgres` | A local row can precede logical apply | [pgduet](https://github.com/fjvbn2003/pgduet) · [trial](https://github.com/fjvbn2003/pgduet/blob/main/test/results/operations.md) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=pgduet&lang=en&step=3) |
| `mariadb` | A local InnoDB query can miss a binlog update | [mariaduet](https://github.com/fjvbn2003/mariaduet) · [trial](https://github.com/fjvbn2003/mariaduet/blob/main/test/results/operations.md) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=en&step=3) |
| `seaweedfs` | The second filer can serve the older file | [weedduet](https://github.com/fjvbn2003/weedduet) · [trial](https://github.com/fjvbn2003/weedduet/blob/main/test/results/operations.md) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=en&step=3) |
| `clickhouse` | A local SELECT can miss a replicated part | [clickduet](https://github.com/fjvbn2003/clickduet) · [trial](https://github.com/fjvbn2003/clickduet/blob/main/test/results/operations.md) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=clickduet&lang=en&step=3) |
| `etcd` | A serializable learner read can be stale | [etcdduet](https://github.com/fjvbn2003/etcdduet) · [trial](https://github.com/fjvbn2003/etcdduet/blob/main/test/results/operations.md) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=en&step=3) |

Compare the partition recordings from [macOS](examples/results.json) and
[Ubuntu](examples/results.linux.json). Both used the same source and image pins.

### What we nearly missed on two VMs

- **[The fourth NATS message differed.](https://fjvbn2003.github.io/duet-lab/cases/natsduet.html#ubuntu)** Both streams showed four messages and the pending count was zero.
- **[The SeaweedFS stop command succeeded.](https://fjvbn2003.github.io/duet-lab/cases/weedduet.html#ubuntu)** The server exited with code 137.
- **[The SQLite copy ended at row 1,505.](https://fjvbn2003.github.io/duet-lab/cases/sqliteduet.html#ubuntu)** The writer reached 1,834 before we stopped it.

Each of the [12 cases](https://fjvbn2003.github.io/duet-lab/cases/) links its second illustration to the trial logs.

## When can B take writes?

**[Where does the next order go when A returns?](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&step=4)**
A still has order 2 and the app still has its write grant. All 35 connection attempts close.
[Repeat the test with two PostgreSQL nodes](examples/approved_route/README.md)

**[Did order 2 go through twice?](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en)**
Both MariaDB servers showed one pending transaction. Compare the two outcomes.
The count fell to zero in both trials. Where did order 2 end up?

[Watch both trials in 36 seconds](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en&scene=1) · [Compare the final lists](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en&scene=6)

[![Both servers listed order 1 after rollback and orders 1 and 2 after commit.](docs/xa-mariadb.en.png)](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en)

[Try the four-decision exercise](https://fjvbn2003.github.io/duet-lab/manual.html).
A stopped answering. Does B have the last acknowledged order? What will
stop A from accepting another? Practice losing a Valkey, etcd or ClickHouse
host, or [switch an application login](https://fjvbn2003.github.io/duet-lab/manual.html?engine=postgres)
on PostgreSQL, MariaDB or SeaweedFS S3. Each answer explains its effect.

[![Practice a two-node incident. A stopped answering and B still reads the first value.](examples/manual.png)](https://fjvbn2003.github.io/duet-lab/manual.html)

[Operator guide and decision log](docs/manual.md) ·
[Offline exercise](docs/manual.html) · [Two-host evidence](examples/handovers.json)

In a [separate hard-stop drill](docs/isolated-writer.md), B had only two of
twelve acknowledged requests. Recheck all three pairs on your laptop with
`python3 -m duet_lab.incident`. No Docker daemon or credentials required.

[Valkey accepted order 208](https://fjvbn2003.github.io/duet-lab/cases/valkeyduet.html#replica-window).
We found it in a copy of A’s files. B had no record of it. What changed for 209?

## Which writes survived?

[Put two etcd snapshots side by side](https://fjvbn2003.github.io/duet-lab/recovery.html?engine=etcd&lang=en&after=both).
Both files are 20,512 bytes. One restored just 01 and 02. The other also
restored 03 and 04. Check both against the four writes the client logged.

To repeat the drill with PostgreSQL, [prepare a disposable host](docs/restore.md).
The lab removes both nodes before restoring each backup in isolation.

```sh
./duet-lab restore postgres --json checkpoints.json --report restore.html
```

[Read the scope of each backup](docs/restore.md) and compare
[macOS](examples/restores.json) with [Ubuntu](examples/restores.linux.json).

[Invoice 43 takes 28 bytes on both sides. Did the store close?](https://fjvbn2003.github.io/duet-lab/cases/s3duet.html#saved-invoice)
Losing the empty closing file leaves the total unchanged. [Replay all five steps locally](docs/validation.md#saved-invoice).

[Can you recover the first amount in Git?](https://fjvbn2003.github.io/duet-lab/cases/gitduet.html#saved-refs)
The branch and tag matched, but the earlier annotation was missing.
[Repeat the restore](docs/validation.md#saved-refs) with the specified standalone `gitduet` revision.

## Backup and transfer drills

[Explore the field guide](https://fjvbn2003.github.io/duet-lab/tools.html).
Switch between a failure and a verified case, then follow the evidence
to its source commit. Each of these six tools runs independently.

| Project | Try this | Look for this failure |
| --- | --- | --- |
| [sqliteduet](https://github.com/fjvbn2003/sqliteduet) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en&step=3) | [SQLite · Restore a snapshot taken while the writer kept running](https://fjvbn2003.github.io/duet-lab/tools.html?tool=sqliteduet) | A valid snapshot can miss later commits |
| [couchduet](https://github.com/fjvbn2003/couchduet) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=couchduet&lang=en&step=3) | [CouchDB · Carry over revisions and attachment data](https://fjvbn2003.github.io/duet-lab/tools.html?tool=couchduet) | Competing leaves block a batch |
| [natsduet](https://github.com/fjvbn2003/natsduet) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=natsduet&lang=en&step=3) | [NATS JetStream · Resume a small ordered replay](https://fjvbn2003.github.io/duet-lab/tools.html?tool=natsduet) | An unequal prefix blocks publishing |
| [s3duet](https://github.com/fjvbn2003/s3duet) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=s3duet&lang=en&step=3) | [S3 · Add missing keys to a second archive](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet) | Conflicting keys stop the batch |
| [ociduet](https://github.com/fjvbn2003/ociduet) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=ociduet&lang=en&step=3) | [OCI · Copy a multi-platform image by digest](https://fjvbn2003.github.io/duet-lab/tools.html?tool=ociduet) | A moved tag invalidates approval |
| [gitduet](https://github.com/fjvbn2003/gitduet) · [Walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=en&step=3) | [Git · Advance a local bare standby](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet) | A moved tag or divergent branch blocks the update |

**Can you check B when A is gone?** [Try the Git drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&view=standby)
or [verify a reviewed recovery point](docs/standby.md). Five tools audit B
against an independently stored hash. SQLite validates a challenged snapshot.
Use `checkpoint` for signed records and `audit-standby` to check one approved item on B.

[All six copies matched, yet six writes were missing.](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&view=standby&lang=en#copies)
Walk through the shutdown and recovery, or [reproduce it locally](docs/copies.md)
with `python3 -m duet_lab.copies --fetch`. The local version uses Git, SQLite
and temporary signing keys. It needs no containers.

[Two NATS mirrors reached zero lag with different messages.](docs/mirrors.md)
Compare what arrived before B stopped with what was published and deleted during the outage.

Recovery stays with the operator. Keep a separate historical backup
and reconcile acknowledged writes. [Verify the guide against the recorded trials](docs/validation.md#field-guide).

## Should we send 169 again?

The client log ends at 168. We checked B and found every key through 168.
What would have happened if we had retried at that point?

[![In the second trial the log stops at 168, but A and B each have a row for 169.](docs/reply.en.png)](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en)

[Look up the next key in trial 2](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en) · [Trial 1 result](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en&trial=1&step=3) · [Trial 3 result](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en&trial=3&step=3)

We stopped A during a series of inserts on MariaDB 11.8.10.
Each trial started with a fresh table. Print the page to compare the three
queries and their results on one sheet.

## Find writes missing from both nodes

[Where is payment r-003?](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=en) Lay the customer’s receipts over the two restored ledgers.

Compare the client's receipt log and two ordered exports, even when the
nodes agree with each other. [Reconcile a closed batch offline](docs/reconciliation.md).
Use `python3 examples/acknowledgements.py` to reproduce three discrepancies
without Docker, a network or real data. If one node is unavailable,
[check the survivor against a separately retained client digest](docs/reconciliation.md#check-one-surviving-node).
The result identifies the unchecked node and never grants permission to promote.

[Order 43 came back when I reversed the files](https://fjvbn2003.github.io/duet-lab/order-43.html?lang=en).
See which export the command read. Run `python3 -B examples/order_43.py`
to restore both SQLite backups and check them yourself.

Try `python3 examples/acknowledgements.py --signed` to check a
[signed client record](docs/signed-window.md) without keeping the reviewer’s
private key. The same record can bind a frozen SeaweedFS directory.

[An insert timed out. Would you retry?](docs/attempts.md) We found the
row on A after ClickHouse returned `UNKNOWN_STATUS_OF_INSERT`. It appeared
on B later without another INSERT. A Valkey client that required a replica
acknowledgement saw a similar outcome. Replay both cases offline with
`python3 -m duet_lab.attempts`. `--uncertain` separates unresolved requests from
confirmed success even when both copies have the same data.

## Use the checks on an existing pair

`collect` runs a read-only Duet check and atomically publishes a Prometheus
textfile. It reports a failed collector separately from a degraded pair.
See the [collector and eleven tested alerts](monitoring/README.md).
[Both targets say primary](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pair-roles).
Trace the two readings back to one Valkey host and try [three optional role alerts](monitoring/roles.md).

**Mismatch resolved. Is B back?** [Step through four messages](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Role-notices)
or [read the two-VM log](monitoring/notice.md). Both scrape targets answered while Valkey on A was stopped.

[Both servers are up but a value is missing](docs/metric-gap.md) shows where to
look for a dropped gauge. Filling the gap with zero can make a collection
problem look like a replication failure. See also
[why a half-order needs a different alert](monitoring/window.md#the-dashboard-shows-half-an-order).

[Three orders failed after the etcd alarm cleared](https://fjvbn2003.github.io/duet-lab/cases/etcdduet.html#etcd-space).
In our RC2 trial the marker sent by `status` brought back B’s space alarm. The command exited 0.

After `etcdduet expand` it also reports [the third voting member](monitoring/README.md#etcd-with-three-voting-members).
Update Duet Lab on all three hosts before you expand. The replay and the experiments stay with two nodes.
[Audit a signed window](monitoring/window.md) when both copies agree but
a customer has a confirmation missing from both. The same check flags
requests without a clear outcome even if their values appear on both nodes.
For a closed SeaweedFS prefix, [check every file against an approved reference](monitoring/README.md#verify-a-closed-seaweedfs-directory).

## What the experiment establishes

One writer, one deliberate partition, a stale read and convergence after
reconnection were observed for each recorded run. Results depend on the
specific settings, especially asynchronous writes and replica reads.
This experiment cannot certify a recovery time, zero loss, quorum or safety
under simultaneous writes. Timings include orchestration and polling.
[How to reproduce and interpret a result](docs/validation.md).

For a critical service, fence an unreachable writer independently, reconcile
acknowledged operations, restore a backup in isolation, and require a named
operator to approve returning traffic. An unhealthy probe never grants
permission to promote. [Report a security issue privately](SECURITY.md).

MIT-0 · [License](LICENSE)
