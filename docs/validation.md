# Reproduce the experiment

[한국어](validation.ko.md) · [Duet Lab](../README.md) · [Replay the sample](https://fjvbn2003.github.io/duet-lab/) · [Source pins](../engines.lock.json)

## Question and controls

Can a write succeed on A while a separate read from B still sees the
previous value? Every trial uses two new service nodes and one test client.
Only A receives application writes. No third voter, automatic promotion,
load balancer or application retry changes the write destination.

1. Start the pinned pair. Write `v1` on A. Require two reads of `v1` and a healthy `check --json`.
2. Disconnect the replication network while retaining the client path. Write `v2` to A. Require A to read `v2`, B to read `v1`, and the health check to return degraded.
3. Reconnect the same endpoints. Require two reads of `v2`, a healthy check and a successful engine-specific `verify`.

Run `./duet-lab run all --json trial.json --report trial.html` on a disposable
host. Repeat one engine with `./duet-lab run etcd`, for example. A failed
assertion or timeout exits with an error. The tool publishes a recording
only after every requested trial passes. Replay checks the structure, order
and required measurements. File validation cannot authenticate who made
a recording. Keep the checkout hash and original JSON with your results.

## What a time means

The [last Valkey scene](https://fjvbn2003.github.io/duet-lab/?engine=valkey&lang=en&step=2)
shows two times. Find `steps[].elapsed_ms` and `duration_ms` in the
[sample recording](../examples/results.json). Both clocks start just before the first write attempt.

| Time since start | What the trial had observed |
| ---: | --- |
| 415 ms | Both nodes returned `v1`. |
| 4,019 ms | With the link down, A returned `v2` and B still returned `v1`. |
| 6,197 ms | After reconnecting, both returned `v2`. This was the last observation. |
| 6,604 ms | The subsequent `verify` command passed. The trial recorded `duration_ms` here. |

Each `elapsed_ms` marks the point when the probe and both reads met
the conditions for that phase. [The trial](../duet_lab/trials.py) runs
the final check after the last observation. The 2,178 ms between 4,019
and 6,197 ms includes reconnecting the nodes, polling and command overhead.
That interval cannot tell you service downtime or replication lag.

In the [restore exercise](restore.md), `restore_ms` starts over for each
backup. It includes file checks, starting and removing the isolated
container and comparing the restored contents. Neither exercise can
rank engines or predict a production recovery time.

## Two different test environments

The sample comes from a local Docker network. The same pinned trial was
exercised on arm64 macOS with Docker Desktop and amd64 Linux with Docker.
A separate test in each engine repository uses two Rocky Linux guests on
different Kubernetes workers with rootless Podman, SELinux enforcing and
an interruption of traffic between the guests. An observer can still read
the endpoints independently. Its role is limited to making observations.
See the evidence links in the [engine table](../README.md#run-your-own-drill).

A container network disconnect can fail quickly. A dropped packet can
instead make an operation wait until a timeout. PostgreSQL uses shorter
network timeouts in the lab. The SeaweedFS test shortens the heartbeat
interval. The etcd learner is queried using a serializable read. These
choices make the effect observable with a small fixture. The lab does
not test linearizable reads from an etcd learner.

## Repeatable inputs

The lock file pairs each source commit with expected SHA-256 hashes and
a container image by digest. The tag is for display. The lab downloads
only the files listed for that engine, verifies them before execution,
and records the source ID and image in each run. For development only,
`--source-dir DIR` uses local files in `DIR/<tool>/` and labels them
`local`. This option executes code without checking a digest.

The engine must use a local Unix socket. Avoid a socket forwarded to
another machine. Inspect any leftovers after a hard kill by matching
the random run name printed at startup. Confirm the container IDs and
volume and network labels before manual cleanup. Never prune a shared host.

The lab binds published ports only to loopback. Docker assigns host ports
at container startup, except for SeaweedFS filer HTTP and ClickHouse Keeper.
Their tools need an explicit port before they start. The lab checks a
random loopback port between 12000 and 27999 just before each startup.
A different process may still acquire it first. If Docker reports a port
collision, check cleanup and start a fresh trial. Never stop an unknown
process to free a test port.

## Before returning real traffic

Record which requests the application acknowledged. Stop writes, isolate
the old writer through an independent control plane and check the isolation
from the client network. Reconstruct a candidate in a separate environment.
Look for missing records, duplicates, unresolved conflicts and missing
privileges. Preserve both originals until the owner accepts the outcome.
A named operator must approve routing changes and verify both sides.
A timeout, stale heartbeat or healthy dashboard alone cannot authorize this.

## Field guide

The [guide](tools.html) covers twelve projects. The six replication examples
use measurements from the two-host trials in each repository. The replay
uses a separate recording from two Docker containers. Even when the
sources match, timings, probe reasons and host topology can differ.

The [current archive](../clients.lock.json) has its own [two-guest observations](../examples/client-trials.json).
During packaging each raw report and client file must hash to the reviewed lock,
then the loader recomputes the measurements from those exact files. A change
to one report, the SQL file, the PostgreSQL probe, a commit or a measured value blocks publication.
[Check one tool](deployment.md#check-the-record-behind-one-tool) in a locally extracted ZIP.

For the Ubuntu recordings, a partition run and a reboot run start with
separate databases. The first run follows one write through a broken link.
In the other run we moved the services to Quadlet and restarted B,
then A. At each step we read the previous value from both sides before
writing the next one. The PostgreSQL unit in this test belongs to the lab.
Valkey stayed down on the rebooted host until we started its original role
by hand. No operator selected a new writer. Elapsed times include the test
controller and host load. They do not predict recovery time.

The PostgreSQL [order drill](../examples/approved_route/README.md)
is a separate test of the HTTP probes and proxy. The kit builder checks
the CLI, SQL and helper hashes against `approved-route.json`. The probe on
each VM used that host’s database. With the proxy held, a direct connection
with write privileges could still insert a row. We rolled it back on each
server. Test every route into the database before reopening traffic.

In the SeaweedFS run, both hosts read the expected file after a restart.
The next stop still ended in `SIGKILL` on each host. Check the server’s
[exit status and both timers](https://github.com/fjvbn2003/weedduet/blob/main/docs/operations.md#did-seaweedfs-finish-shutting-down).
In [the report](https://github.com/fjvbn2003/weedduet/blob/main/test/results/ubuntu/quadlet-start.json),
`shutdown.previous` shows the earlier limit. Under `shutdown.guests`,
`paired` records the stop after the reboot test. We forced a separate
failure for `forced_exit`. Both attempts to remove that server returned
1 and left it available for inspection.

Each [guide entry](../examples/fieldwork.json) identifies a commit, the hash
of its executable, the UTC observation time and a small set of measured
values. The numbers describe synthetic tests, including deliberate errors.
A blocked operation in one phase and a verified copy in another phase
can appear side by side. These samples do not establish a service-level objective.

```sh
python3 -m duet_lab.catalog
python3 -m duet_lab.catalog --verify
```

The first check is offline. The second retrieves the pinned JSON and CLI
from each GitHub repository, checks the executable digest and derives
the displayed facts again. For PostgreSQL it also checks the SQL file.
The six replication entries require a separate record of two verified
guest reboots. Inspect the generator in [catalog.py](../duet_lab/catalog.py)
and the exact linked observations before relying on any result. A digest
links inputs to a recording. Reproducing the trial provides stronger evidence.

The [B-only exercise](standby.md) for transfer tools requires a successful
audit and a deliberate refusal. Four service drills stopped A before the audit.
Git detached the source path and removed the bundles from B. SQLite used an
authenticated snapshot tied to a request from B and tested replay refusal.
The CLI hash and observation time refer to each independent trial.

To update an entry after reviewing a revised trial, run

```sh
python3 -m duet_lab.catalog --refresh natsduet "$REVIEWED_COMMIT"
```

Use the full 40-character ID from the project. For live engines update
the corresponding source pin and rerun the replay trial as well.
For a layout-only change edit [the template](../duet_lab/catalog.html)
and run `python3 -m duet_lab.catalog --build` to regenerate the standalone page.

<a id="pgduet-pair"></a>
## Both nodes have order 43. Do the values match?

We preloaded two orders on each node. Order 41 read `first` on both. Order 43 read `next` on one and `changed` on the other.
Both builds exited 0 on `init --all --assume-synced`. The next command, `verify --wait 20`, exited 2. We read order 43 again. It still differed.

**Preserve both copies and keep writes paused.** The `--assume-synced` option copies no existing rows.
Check order IDs and values against application receipts even when the counts match. Never empty one copy to make a check pass.

### Which file do I have?

Compare the SHA-256 of your `bin/pgduet` with `clients` in the [pair results](../examples/pgduet-pair.json).
`lab` is [2f2f344](https://github.com/fjvbn2003/pgduet/tree/2f2f344259a765bc8b1cfa88d4e8bb856da5f3d1)
from [Duet Lab baaa188e](https://github.com/fjvbn2003/duet-lab/blob/baaa188efd32d6ffb02eba531ded769c836ece42/clients.lock.json).
`pg` is [2c71666](https://github.com/fjvbn2003/pgduet/tree/2c7166684c6856bb67e7af6fdb4bd83077d3b25f).
The numbers below are exit codes in execution order. For any other build, check its help and repeat the trial before relying on it.

| Test | `lab` | `pg` |
| --- | --- | --- |
| Initialize and verify with one side empty · `one_empty` | 0 → 2 | Stopped at 1 |
| Same keys, different values · `changed` | 0 → 2 | 0 → 2 |
| Matching data · `matched` | 0 → 0 | 0 → 0 |
| Add an unmanaged table, verify by default, then with `--all-managed` · `payments` | 0 → 1 (unknown option) | 0 (note) → 2 (missing coverage) |

We added `payments` only to the newer server after the initial copy. A check of orders alone cannot tell you whether the payments arrived.
Compare your list of required tables with the actual tables and the replication inventory on both sides.
Stop if a table or option is missing. A table excluded by `--allow-unmanaged` remains unchecked.

### Repeat the checks in isolation

1. Use two disposable hosts and synthetic data. We placed the VMs on separate hosts and ran all six pairings of PostgreSQL 16.16, 17.12, 18.7 and 19.0 in both directions on Linux amd64. We used `psql` and `pg_dump` from the higher version in each pair.
2. For the preload checks, we created `public.orders(id integer PRIMARY KEY, note text NOT NULL)` on both nodes in fresh databases. We ran `changed` and `matched` in four placements each, swapping 16.16 and 17.12 with 19.0. We ran the other checks in all twelve placements.
3. In separate fresh databases, `init --all --copy-schema` copied the older schema forward. It refused the reverse direction before installing a schema. See [PostgreSQL’s limits on restoring a dump to an earlier version](https://www.postgresql.org/docs/current/app-pgdump.html).
4. We prepared a transaction for order 42 as the app role, then revoked writes. The command `check --app-role orders_app --writer none --json` exited 0. Adding `--check-drain` returned 1 and named the node holding the prepared transaction. Replace the example name `orders_app` with the actual role. Confirm the coordinator’s decision and [check the outcome](manual.md).

### What if both copies agree?

For [orders 52 and 53](https://fjvbn2003.github.io/duet-lab/cases/pgduet.html#two-clocks), we ran a separate trial with `pg`, A on 16.16 and B on 19.0.
We paused both subscriptions and let both servers accept the same key. The VM clocks were out of sync when sampled just before the trial.
Keep this exercise out of production.

In the [two plotted observations](../handbook/clock_order.json), `after_ack_us` is the wait on a single client from A’s acknowledgment to the start of B’s request.
`stamp_gap_us` subtracts A’s row timestamp from B’s. Both fields use microseconds.
The two waits were about 100 ms, but the timestamp differences had opposite signs. They cannot establish an exact clock offset or a safe delay.
After resuming replication we checked both final reads and each entry’s `resolution` and `lost_row` in `pgduet.conflict_log`.
Keep a single writer in service. An operator must confirm the old path is closed and account for each order before switching.

<a id="receipt-inventory"></a>
## Only one node has a receipts table

[Receipt 43](https://fjvbn2003.github.io/duet-lab/cases/pgduet.html#missing-receipt) uses a different fixture from the order status experiment above.
We compared the tables selected by `init --all` with the actual catalogs on
[pgduet 2c716668](https://github.com/fjvbn2003/pgduet/tree/2c7166684c6856bb67e7af6fdb4bd83077d3b25f).
The observations apply to this revision. We did not test RC2 in this experiment.

1. We ran two containers inside one disposable Linux amd64 VM per run. We swapped PostgreSQL 16.16 and 19.0 and repeated each setup in fresh containers, for four runs.
2. Both nodes had `public.orders`. Only B had `public.receipts`. Both tables used `id integer PRIMARY KEY, amount integer`. B held receipt 43 for 700. Application writes and migrations stayed paused.
3. We ran `init --all` with empty orders. In a separate run we inserted order 43 for 700 on both nodes and ran `init --all --assume-synced`. The diagram shows this second case. All four initializations exited 0. Both `pgduet.managed` lists contained only `orders`.
4. We ran `pgduet wait --timeout 30` separately. It writes heartbeats. We then captured the output and exit status of [three commands](../wiki/Operations.md) in sequence. Heartbeat rows on both nodes were unchanged across those three checks.
5. We queried both catalogs and both managed lists again. B still had receipt 43 for 700. A had no receipts table. [Four records and the image references](../handbook/receipt_inventory.json)

Plain `verify` printed a `NOTE` and exited 0. Adding `--all-managed` gave 2.
Also requiring both tables with `--require-table` gave 1 because neither managed list included `receipts`.
Read the message together with the exit status. Hold the handoff and reconcile the ledger, backups and required tables.

<a id="replica-window"></a>
## Valkey accepted 208 and refused 209

[Compare four runs](https://fjvbn2003.github.io/duet-lab/cases/valkeyduet.html#replica-window) · [Counts for 2,784 writes in 24 runs and timings for three requests](../examples/valkey-receipts.json)

In `f8` A replied `OK` to request 208 at 10,350.454 ms after the cut. About 50 ms later request 209 got `NOREPLICAS`.
B had neither key. We replayed a copy of A’s files and found 208.
If you could only read B, how would you tell those two requests apart?

### Find the last accepted request

We ran Valkey 9.2.2 on two Ubuntu 24.04 KubeVirt guests on different workers.
For each run we started A on a fresh volume, then connected B. A preliminary simultaneous start stopped with exit 78 before the exercise.
The completed standalone controls therefore retain the names `h2` and `h3`.

1. We read a seed key on both nodes. For that key `WAIT` returned 1 and `WAITAOF` returned `[1, 1]`. The counts exclude the seed.
2. For the cut runs we dropped all packets leaving A on the dedicated tunnel. Each write used `SET … NX` once with a fresh key. We timed requests and replies on A’s monotonic clock.
3. At two or fifteen seconds we killed only A’s container. We read keys and values on B and checked that B refused writes. It remained read-only after the link returned. We left A stopped and did not promote B.
4. We mounted A’s volume read-only and copied the append-only files to a memory filesystem. A separate process replayed that copy with networking disabled. We found all 2,424 writes that returned OK. Power loss and disk loss remain untested.

These four runs used `--require-replica` at 20 writes per second for 15 seconds.
The lag setting was 10 seconds. Admission depends on [recent replies from the replica](https://valkey.io/topics/replication/). The first refusal varied between runs.

| Client and run | First refusal | OK | NOREPLICAS |
| --- | ---: | ---: | ---: |
| [RC2](../examples/rc2/clients.lock.json) · `f7` | 10,350.300 ms | 207 | 93 |
| [Lab 1879619f](https://github.com/fjvbn2003/duet-lab/tree/1879619f2a1047c829271032398c11bb52c9027d) · `f8` | 10,400.265 ms | 208 | 92 |
| [a6ffdb36](https://github.com/fjvbn2003/valkeyduet/tree/a6ffdb364e46608d8fc50d73d4a3b349d6cdcfb1) · `f1` | 10,900.380 ms | 218 | 82 |
| a6ffdb36 · `f2` | 10,350.268 ms | 207 | 93 |

Without the option, `d1`, `d2`, `d7` and `d8` accepted all 300 writes each. B had zero new keys across all eight runs.
At the same rate for two seconds, A accepted 40 each time. B had all 40 with the link up (`h`) and zero with the link down (`c`).

### When WAIT returns zero

We ran `p` and `w` separately at four writes per second. Each successful `SET` was followed by [`WAIT 1 100`](https://valkey.io/commands/wait/) on the same connection.
All 32 waits on a healthy link returned 1. All 32 during a cut returned 0. The first wait in `w8` took 178.876 ms. The range during cuts was 100.663–192.847 ms.
A missing acknowledgement leaves the original write in place. Check [file synchronization](https://valkey.io/commands/waitaof/) separately from replica receipt.

The `acknowledged` field counts writes with a replica acknowledgement. A `null` means no wait was requested. The fields `on_b` and `on_a` count matching keys read on B and in A’s file copy respectively.
If the outcome is uncertain, reconcile both copies and the business ledger by request ID. Hold automated retries and promotion until an operator resolves any gaps.

<a id="saved-invoice"></a>
## A missing file cost us zero bytes

[Follow invoice 43](https://fjvbn2003.github.io/duet-lab/cases/s3duet.html#saved-invoice) · [Two-VM readings](../examples/s3-invoice.json) · [Source for the exercise](https://github.com/fjvbn2003/s3duet/tree/02c060f7da7d384bf144a4db4269a2fe81a48ff2)

Store 7 closes the day by putting an empty object, `daily/closed`, next to `daily/invoice-43.json`.
The invoice takes 28 bytes including a final newline. The store number lives in `x-amz-meta-label`.
Here the accountant needs the amount, the right store and proof that the day closed.

We ran one RustFS 1.0.7 instance on each of two Ubuntu 24.04.5 VMs. We read both stores from B.
After the initial copy we checked the plan’s `standby_sha256` and kept it separately. We used that same
value throughout. `verify` compared both stores as they were. `audit` used only B’s credentials and the saved value.

| Change we made | Store on A / B | Objects on B | Bytes on B | `verify` | `audit` |
| --- | --- | ---: | ---: | --- | --- |
| At close | 7 / 7 | 2 | 28 | Match | Match |
| Change B’s label | 7 / 9 | 2 | 28 | Mismatch | Mismatch |
| Change A’s label too | 9 / 9 | 2 | 28 | Match | Mismatch |
| Restore both labels | 7 / 7 | 2 | 28 | Match | Match |
| Remove both closing files | 7 / 7 | 1 | 28 | Match | Mismatch |

We stopped the service on A after the last row. B alone still returned `verified` as `false`.
Keep the first checkpoint. Pause writes and reconcile the archive with the closing ledger.
The operator decides whether to recover.

### Replay without a cloud account

Run these commands at the root of the [pinned s3duet checkout](https://github.com/fjvbn2003/s3duet/tree/02c060f7da7d384bf144a4db4269a2fe81a48ff2). The VMs ran `d34c1480`.
Commit `02c060f7` adds the recordings and replay test with the same executable.

```sh
python3 -B -m unittest discover -s tests -p test_objects.py -k same_28_bytes
python3 -B -m unittest discover -s tests -p test_objects.py -k missing_metadata -k incomplete_retained
```

The first command replays the five rows on two local HTTP servers. The second supplies synthetic
[GetObject responses](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html) that report
omitted metadata. We changed actual labels on the VMs. Only the simulated responses exercised the missing metadata header.

This check accepts an absent `x-amz-missing-meta` header or a single `0`. Other values and repeated headers stop the operation.
If the first scan stops, uploads have yet to begin. A failure during readback can leave a new object on B.
Keep it and reconcile the keys with the original plan. This exercise cannot account for later writes,
historical versions or retention policies.

<a id="saved-refs"></a>
## Today’s amount is 900. Can we recover the original 700?

[Follow three steps](https://fjvbn2003.github.io/duet-lab/cases/gitduet.html#saved-refs) · [Full commit and tag IDs](../examples/git-kept.json) · [Exercise source](../examples/git_kept.py)

**Use [standalone gitduet 18b6ed22](https://github.com/fjvbn2003/gitduet/tree/18b6ed221c238f481fea33a2ce40ff99648700ed) for this exercise.**
RC2 and the Lab kit used here contain earlier revisions. Leave the installed tools in place.

1. On A we recorded 700 for order 43 and annotated `cut/43` with `reviewed 700`. After copying to B we created a separate history on A showing 900. The old commit was unreachable from the new one.
2. The first replacement was refused. Both refs on B stayed unchanged. We approved a plan naming only `main` and `cut/43` for replacement. B retained the originals under `refs/gitduet/kept/`.
3. The default bundle contained the two active refs. We created a separate [Git bundle](https://git-scm.com/docs/git-bundle) with just the two reviewed, saved refs.
4. We restored only the active bundle into an empty repository. The current refs passed `audit`. Neither previous object existed there. We checked the second bundle in another empty repository, then [fetched the saved refs under their saved names](https://git-scm.com/docs/git-fetch). The old tag type, target, text and amount matched. The current amount remained 900.

### Try this without touching a working repository

On Linux or macOS, start at the Lab repository root, or `Duet/duet-lab` in the extracted kit.
Use Python 3.9 or later, `curl` and a Git build that supports SHA-256 repositories. We tested Git 2.43 and 2.50.1.
The following downloads a single file to a temporary directory. The exercise checks its SHA-256 before running it against temporary repositories.
Offline, bring a verified copy and run just `python3 -IB examples/git_kept.py /path/to/gitduet`.

```sh
(
  set -eu
  work=$(mktemp -d)
  trap 'rm -f "$work/gitduet" && rmdir "$work"' EXIT
  rev=18b6ed221c238f481fea33a2ce40ff99648700ed
  curl --fail --silent --show-error --max-time 45 \
    "https://raw.githubusercontent.com/fjvbn2003/gitduet/$rev/bin/gitduet" \
    -o "$work/gitduet"
  python3 -IB examples/git_kept.py "$work/gitduet"
)
```

```text
sha1 plain active refs 2 kept 0 receipt 43 900 previous absent
sha1 both active refs 2 kept 2 receipt 43 900 previous 43 700
sha256 plain active refs 2 kept 0 receipt 43 900 previous absent
sha256 both active refs 2 kept 2 receipt 43 900 previous 43 700
```

Expect two lines ending in `previous absent` and two ending in `previous 43 700`. A mismatched client exits with status 2 before execution.
For real data, keep the pre-change plan and full IDs separately. Prevent concurrent edits on B during the backup. If refs or annotations differ, preserve the originals and stop.
This exercise does not cover uncommitted files, Git LFS objects, separate submodule repositories or the approver’s identity.

<a id="etcd-space"></a>
## A marker arrived and the next three orders failed

[Replay the sequence](https://fjvbn2003.github.io/duet-lab/cases/etcdduet.html#etcd-space) · [Measurements and SHA-256 digests](../handbook/etcd_space.json) · [RC2 client list](../examples/rc2/clients.lock.json)

We ran the Darwin arm64 binaries from [etcd 3.7.4](https://github.com/etcd-io/etcd/releases/tag/v3.7.4), including the matching etcdctl, on one Mac.
We loaded the unchanged `bin/etcdduet` from the [RC2 tools archive](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) and called `cmd_check` and `cmd_status`.
Two local processes used loopback, in-memory client state and a fixed certificate expiry for `check`.
This exercise did not cover container startup, TLS or host recovery.

1. A was the sole voter. B joined as a learner. Each had a 16 MiB quota. Both held order 42 and the initial `check` and `status` passed.
2. We wrote 120,000-byte values to distinct keys until B raised the alarm. We compacted history, defragmented A alone and cleared the alarm. **These steps recreate an incident in an isolated lab. Never use them as a production recovery procedure.**
3. The alarm list was empty. Both copies held order 42. After `check` exited 0, `status` wrote one marker.

| Observation | Revision on both | In use on each | File A | File B | Alarm source |
| --- | ---: | ---: | ---: | ---: | --- |
| Before marker | 129 | 15,120 KiB | 15,120 KiB | 17,296 KiB | None |
| After marker | 130 | 15,488 KiB | 15,488 KiB | 17,296 KiB | B |

4. `status` reported healthy. The next alarm list showed `NOSPACE` on B. The following `check` exited 1 with `endpoint_error`.
5. A refused orders 43, 44 and 45. We read each key on both nodes. All three were absent and order 42 remained. Membership and the write destination stayed the same.

B’s 17,296 KiB file exceeded its 16,384 KiB quota by 912 KiB. Clearing the alarm left the file size unchanged.
File sizes and which member raises the alarm can vary. As the [etcd quota guide](https://etcd.io/docs/v3.6/op-guide/maintenance/#space-quota) explains, a write that returns an error may still take effect. Check each value before retrying.

<a id="etcd-space-vms"></a>
### The same failure on two hosts

We recorded [a second set of measurements](../examples/etcd-quota-vms.json) on two Ubuntu 24.04.5 VMs on separate physical hosts.
Each VM ran the RC2 `etcdduet` client and one etcd 3.7.4 container. A held the only vote. B was a learner.
From each VM we presented certificates to the other VM and verified TLS 1.3 on both the client and peer ports.

After saving order 42, we wrote 120,000 bytes per key. The first 127 writes succeeded. The next one hit the quota.
We reproduced the fault as above and ran `etcdduet check --json` on both machines. Both reported zero lag and exited 0.

| Observation | Revision on both | In use on each | File A | File B | `NOSPACE` on both reports |
| --- | ---: | ---: | ---: | ---: | --- |
| Before `status` on A | 131 | 15,008 KiB | 15,012 KiB | 16,612 KiB | No |
| After B received the marker | 132 | 15,364 KiB | 15,364 KiB | 16,612 KiB | Yes |

On A, `status` also exited 0. The next `check` failed with `endpoint_error`.
A refused orders 43, 44 and 45. Reading all four orders on each machine returned only order 42.

B was **228 KiB** over quota. The amount differed from the first run. The decision stayed the same.
Keep writes paused and **compare the file size on each member with its own quota**. This run did not measure a host outage or a handover.

## Operator exercise

The [four decisions](manual.html) teach two different recovery procedures.
[The guide](manual.md) explains what to record and when to stop. The
[raw observations](../examples/handovers.json) come from separate two-host
tests. Answers describe operator actions. The page cannot execute them.

```sh
python3 -m duet_lab.tabletop
python3 -m duet_lab.tabletop --verify
```

The offline check validates the six engine records and compares the generated
page with the checked-in version. The second command also retrieves each
test record and executable from its exact commit and checks the SQL digest
for PostgreSQL. It compares parsed JSON values, types and array order.

To update a record, rerun the affected drill first. Retrieve the reviewed
JSON from the path in [tabletop.py](../duet_lab/tabletop.py) at the new
commit. Replace the complete entry under its engine name. Review the scope
of the trial, the refusals and the observed outcome against both translations
in [the template](../duet_lab/tabletop.html). Run
`python3 -m duet_lab.tabletop --build --verify` and the offline tests.

For Valkey, etcd and ClickHouse both trials required independent confirmation
that A was off, a denied promotion without approval, a new write on B and a
verified rejoin. The page shows both intervals from operator confirmation
to a checked test write. The first trial required another guest start during
rejoin. The intervals exclude that work, detection and operator deliberation.

The PostgreSQL and MariaDB trials used one application login. SeaweedFS
used scoped S3 keys. The hosts stayed manageable while replication was
interrupted. The tests covered a closed interval, confirmation of matching
data, a manual switch and an additional write. They cannot establish
protection against other credentials or a direct path to an unrestricted
storage interface.

## When the disk fills up

**Can I still use the previous copy?** In this exercise both previous copies passed
verification. Neither included order 43. A successful Git retry also left 1.5 MiB
of unfinished transfers. [Use the recovery checklist](deployment.md#if-a-copy-stops-partway-through)
before retrying.

### Reproduce in an isolated lab

Use only synthetic data on a disposable Linux host. Never fill a shared filesystem.
We used a network-disabled arm64 container with Python 3.12.16, SQLite 3.54.1 and
Git 2.56.1. The two clients in the [RC2 tools archive](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)
matched RC1 byte for byte. A and B were separate
[tmpfs filesystems](https://www.kernel.org/doc/html/latest/filesystems/tmpfs.html),
each limited to 48 MiB and 768 inodes, with 124 MiB of separate scratch space.

1. Save order 42 on A, copy it to B and record the verified digest. Commit order 43
   on A. Use a 6 MiB payload to make the next transfer larger than the remaining space.
2. Use disposable filler data to leave 512 KiB free on B. Try the copy and check the
   original digest and data. Release only the filler. In a separate run leave free bytes
   but exhaust B's inodes with empty files. Check the same digest and data again.
3. Restore capacity and review the new request or plan. Verify the copied data,
   old checkpoint and remaining space separately.

| Test | Observation |
| --- | --- |
| SQLite with WAL and a signed receipt | Snapshot, receive and restore refused a full destination. Receive also failed with no free inode. The old snapshot restored order 42. A fresh copy restored 42 and 43, excluding uncommitted order 44. |
| SQLite receiver killed mid-stream | A 1 MiB partial image remained under `.sqliteduet-`. No final database or receipt appeared. Checking that new path reported `receipt_invalid`. The previous path still passed. |
| Git, both SHA-1 and SHA-256 | Three attempts with 512 KiB available each time left three `tmp_pack_` files in the object store for each format. All three original refs still passed the previous audit. A fresh plan preserved a deleted branch on B and the new bundle verified with four refs. |

Before Git recovery, `missing_refs`, `retained_refs` and `different_refs` all appeared.
After copying, only `retained_refs` remained. When we moved A out of reach,
`check` reported `source_unavailable` and B still passed its new audit.
[Git's ref transaction](https://git-scm.com/docs/git-update-ref) covers reference changes.
Space used to transfer objects needs separate monitoring. [SQLite can run out of space](https://sqlite.org/rescode.html#full)
while writing temporary files too.

These observations cover a local process kill and limited memory-backed filesystems.
They do not establish persistence across a power loss, a minimum disk size or a safe retry count.
