# Do you need Duet?

[한국어](compare.ko.md) · [Interactive guide](https://fjvbn2003.github.io/duet-lab/compare.html?lang=en) · [Recovery drills](manual.md)

Start with the decision you would make after losing A. These tools assume exactly two service nodes and no automatic promotion. If you cannot isolate the old writer and account for missing writes, keep B closed to clients.

A matched test compares only the feature named in the observation. Other alternatives are described from the linked upstream sources. An engine drill compares stages or settings within a Duet deployment. Neither establishes a service level, zero loss or a speed ranking.

[Six approved copies passed while six writes were missing.](copies.md) Compare the copy checks with the application ledger before and after manual recovery.

| Project | Consider the alternative for | Consider Duet for |
| --- | --- | --- |
| [pgduet](#pgduet) | Every debit must count | Independent edits can overwrite one another |
| [mariaduet](#mariaduet) | Require a majority before serving writes | Inspect divergent rows before choosing a copy |
| [valkeyduet](#valkeyduet) | Automatically redirect clients after failure | Require manual approval to promote |
| [clickduet](#clickduet) | Both copies before success | Allow writes while B is offline |
| [etcdduet](#etcdduet) | Lose any one voter and keep a majority | A must work without B and can stop if A fails |
| [weedduet](#weedduet) | Refuse uploads when the second copy is unavailable | Keep uploading locally and reconcile later |
| [sqliteduet](#sqliteduet) | Restore many points in time | Accept only a requested snapshot on B |
| [couchduet](#couchduet) | Propagate deletes and changes continuously | Keep B’s copy and review conflicts first |
| [natsduet](#natsduet) | Keep a read-only stream current | Check every earlier message before appending |
| [s3duet](#s3duet) | Keep a mutable mirror or automate copies | Never replace an existing archive object |
| [ociduet](#ociduet) | Copy many tags or related artifacts | Recover one reviewed image by digest |
| [gitduet](#gitduet) | Match every ref, including deletions | Keep destination history and reject rewrites |

## pgduet

**Can both sites edit the same record while disconnected?**

- **Logical & streaming replication · Patroni**  Use one primary with synchronous streaming replication when every committed debit must reach a standby. Commits can wait if that standby disappears. Patroni can coordinate failover with a distributed configuration store.
- **pgduet**  Choose bidirectional logical replication for disconnected edits where one version per row is acceptable. pgduet logs losing rows for review. It can check whether an operator has granted application writes to just one side.
- **Trade-off**  Concurrent edits to different columns can still discard one entire update. A conflict log cannot reconstruct business intent. Avoid this path for money, stock counts or unique allocations.

**What to try first**

- Use one writer and synchronous streaming replication. Check the application transaction’s synchronous_commit setting, then disconnect B and observe a pending commit.
- Try simultaneous edits to different columns of the same row. Use pgduet only if the business can accept either complete row.

**Does exit code 0 mean B can read the new row?**

We disconnected B and wrote v2 to A once. With remote_apply and a named standby, the client waited for B unless we changed the transaction setting or cancelled its replication wait. In the cancellation test psql returned INSERT 0 1 and a warning. B still showed v1. A 5 s statement timeout cancelled a long query but did not bound the replication wait. The results matched on macOS, Ubuntu and two Rocky Linux guests.

| Condition | Client response | First read on B |
| --- | --- | --- |
| Async streaming | During cut | v1 |
| Sync remote_apply | After reconnect | v2 |
| Sync + local override | During cut | v1 |
| pgduet | During cut | v1 |
| Sync wait cancelled | Exit 0 with warning during cut | v1 |
| Sync + 5 s statement limit | After reconnect | v2 |

[Commit replies and duplicate IDs](postgres.md) · [Retry a reservation](https://fjvbn2003.github.io/duet-lab/orders.html?lang=en)

**Matched test**  PostgreSQL 16.16, one writer, pgbench simple updates. We ran all six mode orders. TPS is the median of the six medians. Change is the median of within-order differences against plain two-way logical replication. Caches and shared load vary. We measured commit behavior separately. The TPS comparison excludes streaming replication and Patroni.

| OS × hosts | Plain TPS | pgduet TPS | Change |
| --- | --- | --- | --- |
| macOS × 1 | 9,559 | 8,336 | -12.9% |
| Ubuntu × 1 | 1,323 | 1,271 | -0.6% |
| Rocky Linux × 2 | 1,334 | 1,348 | +0.2% |

[Test record or script](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/test/results/paired-benchmark.md) · [Two-host record](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/test/results/two-guest.json) · [ordered-benchmark.json](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/test/results/ordered-benchmark.json) · [Versioned guide](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/README.md)

Upstream sources  [Streaming replication](https://www.postgresql.org/docs/current/warm-standby.html) · [Logical conflicts](https://www.postgresql.org/docs/current/logical-replication-conflicts.html) · [Patroni modes](https://patroni.readthedocs.io/en/latest/replication_modes.html) · [Commit settings](https://www.postgresql.org/docs/16/runtime-config-wal.html#GUC-SYNCHRONOUS-COMMIT) · [Wait events](https://www.postgresql.org/docs/16/monitoring-stats.html)

## mariaduet

**Who decides which row survives a split?**

- **GTID replication · Galera**  Galera requires both of two equal votes for a primary component. A third vote from garbd can change availability, but breaks the two-participant constraint. MariaDB also ships asynchronous GTID replication.
- **mariaduet**  With two GTID peers, start read-only, authorize one application writer and preview exactly which rows a bounded repair would copy from the chosen side. A restart closes that writer gate.
- **Trade-off**  Privileged clients can bypass read-only mode. Without the gate both sides may accept conflicting updates. Save both versions before repair. A discarded row will not be merged or archived for you.

**What to try first**

- Test Galera with two equal votes. Both sides must stop accepting writes on a partition. Budget for manual recovery.
- Start both mariaduet sites read-only, open one application writer, then rehearse the repair preview on conflicting test rows.

**Can B read a row as soon as it acknowledges receipt?**

We wrote only to A. With replay paused on B, A received a relay acknowledgement for v2 but B still read v1. We resumed replay and cut the link. A switched to asynchronous delivery after a two-second timeout. A GTID wait of -1 means timeout and 0 means B reached the position.

| Step | Semi-sync | GTID wait | Last on B |
| --- | --- | --- | --- |
| v1 baseline | ON | 0 | v1 |
| v2 paused apply | ON | -1 | v1 |
| v3 link cut | OFF | -1 | v2 |
| v4 still cut | OFF | -1 | v2 |
| Reconnected | ON | 0 | v4 |

[Compare the three environments](confirmations.md)

**Matched test**  On MariaDB 11.8.10 we cut the link and tried two different keys. Default mariaduet accepted both. Two equal Galera voters refused both with WSREP error 1047. We restored the link and verified a new write on each pair. The table shows separate GTID tests where the sites used the same keys. IDEMPOTENT kept replication running even though two rows had swapped values.

| Mode | Conflict | Later writes | After repair |
| --- | --- | --- | --- |
| IDEMPOTENT | Keys 10 and 20 diverged | Applied | Matched |
| STRICT | Key 20, error 1062 | Held | Matched |

[Test record or script](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/test/results/replication-modes.md) · [Two-host record](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/test/results/two-guest.json) · [galera.json](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/test/results/galera.json) · [replication-modes.json](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/test/results/replication-modes.json) · [Versioned guide](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/README.md)

Upstream sources  [Galera quorum](https://mariadb.com/docs/galera-cluster/high-availability/understanding-quorum-monitoring-and-recovery) · [Ring replication](https://mariadb.com/docs/server/ha-and-performance/standard-replication/multi-master-ring-replication) · [Semi-sync](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication) · [slave_exec_mode](https://mariadb.com/docs/server/ha-and-performance/standard-replication/replication-and-binary-log-system-variables#slave_exec_mode) · [Galera status](https://mariadb.com/docs/galera-cluster/reference/galera-cluster-status-variables)

## valkeyduet

**Who is allowed to promote a replica?**

- **FAILOVER · WAIT · Sentinel**  FAILOVER coordinates a planned change. WAIT asks for replica acknowledgements without guaranteeing that every write survives. Sentinel automates failover and advertises the primary to compatible clients. Two Sentinels still need both votes for authorization, even if one report is enough to detect a failure.
- **valkeyduet**  Drain a planned switch or inspect a manual promotion. Compare the old primary before rejoining. You can require a responsive replica to limit how long A keeps accepting writes.
- **Trade-off**  Clients must reconnect to the right writer. Even within the lag limit, the last write can still be missing. Plan to rebuild caches or reconcile from a separate log.

**What to try first**

- Automatic failover conflicts with manual approval. If you change that policy, evaluate Sentinel placement and client discovery first.
- Keep automatic failover disabled. With valkeyduet, compare client receipts on B before approving a promotion. Rehearse cache rebuilds.

**Was the second request applied?**

SET returned OK, but WAIT 1 100 on the same connection reported zero replica acknowledgements. The application required one. We read both keys before and after reconnection.

| Observation | Reply | IDs on A | IDs on B |
| --- | --- | --- | --- |
| macOS · cut | WAIT 0 | 1, 2 | 1 |
| macOS · healed | No retry | 1, 2 | 1, 2 |
| Ubuntu · cut | WAIT 0 | 1, 2 | 1 |
| Ubuntu · healed | No retry | 1, 2 | 1, 2 |

We sent request 2 once. The client outcome still needs review even though the value was on both sides at the last reading.

`python3 -m duet_lab.attempts` · [Evidence and reproduction](attempts.md)

**Can B read a value without an AOF confirmation?**

We ran SET, WAIT and WAITAOF on the same connection. On a fresh pair with B using RDB snapshots only, WAIT returned 1 and we could read the value on B. Only A confirmed an AOF sync.

| Setup | WAIT | WAITAOF A / B | Read on B |
| --- | --- | --- | --- |
| Both AOF | 1 | 1 / 1 | v1 |
| Link cut | 0 | 1 / 0 | Absent |
| Recovered | 1 | 1 / 1 | v3 |
| B on RDB | 1 | 1 / 0 | v1 |

[Compare the three environments](confirmations.md)

**Matched test**  On four healthy Valkey 9.2.2 pairs, FAILOVER and switch each left only B writable. A direct detach left A and B with different values for one key. The emergency plan refused to start. On another pair we stopped one of two Sentinels. CKQUORUM reported no majority even with quorum 1. A still wrote and B received the new value. We did not trigger an election. The table shows separate tests with a two-second cut before A was killed. WAIT counts only replica-confirmed writes. Zero observed loss is no guarantee.

| Host and policy | Confirmed | Absent on B | WAIT unconfirmed |
| --- | --- | --- | --- |
| macOS · SET | 692 | 293 | — |
| macOS · WAIT 1 100 | 359 | 0 | 10 |
| Ubuntu · SET | 957 | 417 | — |
| Ubuntu · WAIT 1 100 | 521 | 0 | 11 |

[Test record or script](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/test/results/acknowledgements.md) · [Two-host record](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/test/results/two-guest.json) · [acknowledgements.json](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/test/results/acknowledgements.json) · [roles.json](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/test/results/roles.json) · [Versioned guide](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/README.md)

Upstream sources  [Sentinel](https://valkey.io/topics/sentinel/) · [WAIT](https://valkey.io/commands/wait/) · [Replication](https://valkey.io/topics/replication/) · [FAILOVER](https://valkey.io/commands/failover/) · [REPLICAOF](https://valkey.io/commands/replicaof/)

## clickduet

**Should an insert wait for the second replica?**

- **Keeper · insert_quorum**  ReplicatedMergeTree already replicates parts. Set insert_quorum to 2 when success must wait for two copies. If one is unavailable, clients must handle failed or uncertain writes. Coordination needs its own quorum.
- **clickduet**  clickduet runs one Keeper voter and one learner. Inspect lag and partition differences, rehearse manual promotion and look for parts left on the returning disk. Use insert_quorum here too when appropriate.
- **Trade-off**  A learner cannot replace a lost vote automatically. With default inserts, acknowledged rows can be absent at promotion. If the only disk holding them is lost, rejoining will not recover them.

**What to try first**

- Set insert_quorum to 2 for the required writes. Test a timeout and reconcile the row before retrying.
- With clickduet, retain a replayable input log outside the pair. Compare acknowledged IDs against B before rerouting ingestion.

**Was the second request applied?**

With insert_quorum set to 2, the client saw UNKNOWN_STATUS_OF_INSERT (319) after five seconds. We queried both replicas before and after reconnection.

| Observation | Reply | IDs on A | IDs on B |
| --- | --- | --- | --- |
| macOS · cut | 319 | 1, 2 | 1 |
| macOS · healed | No retry | 1, 2 | 1, 2 |
| Ubuntu · cut | 319 | 1, 2 | 1 |
| Ubuntu · healed | No retry | 1, 2 | 1, 2 |

We sent request 2 once. The client outcome still needs review even though the value was on both sides at the last reading.

`python3 -m duet_lab.attempts` · [Evidence and reproduction](attempts.md)

**Matched test**  With B stopped, Keeper on A answered imok in both layouts. With two voters a new session failed and the value stayed v1. With B as learner A accepted v2 and both had v2 after restart. In a separate SQL test a quorum insert timed out with code 319 but its row was visible on A. The table totals three load tests per host. Rejoining the original disk recovered missing IDs. A lost disk could leave permanent gaps.

| Host | Client receipts | Missing at promotion | Missing after rejoin |
| --- | --- | --- | --- |
| macOS | 520 | 5 | 0 |
| Rocky Linux | 129 | 1 | 0 |
| Ubuntu | 411 | 38 | 0 |

[Test record or script](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/test/results/verify-scope.md) · [Two-host record](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/test/results/two-guest.json) · [insert-receipts.json](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/test/results/insert-receipts.json) · [keeper-votes.json](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/test/results/keeper-votes.json) · [Versioned guide](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/README.md)

Upstream sources  [ReplicatedMergeTree](https://clickhouse.com/docs/engines/table-engines/mergetree-family/replication) · [Keeper](https://clickhouse.com/docs/guides/sre/keeper/clickhouse-keeper) · [Settings](https://clickhouse.com/docs/operations/settings/settings) · [Retry deduplication](https://clickhouse.com/docs/guides/developer/deduplicating-inserts-on-retries)

## etcdduet

**Which failure can the cluster tolerate?**

- **Raft · etcdctl**  A two-voter etcd cluster needs both votes for writes. Three independent voters tolerate losing one under the usual majority rule. Prefer the standard three-voter design for a critical control plane when that is possible.
- **etcdduet**  With one voter and one learner, losing the learner leaves A writable. Compare both copies at one revision and check a backup offline. If A is lost, fence it first and review recovery on B.
- **Trade-off**  The learner can be behind and cannot elect itself. Rebuilding from B can discard acknowledged writes. Only the loss of B leaves A writable without intervention.

**What to try first**

- Two voters cannot meet this requirement. With exactly two nodes, plan for downtime. Continued quorum after either loss requires at least three voters.
- Use etcdduet only if the loss of A can stop service. Rehearse fencing A, checking the last revision on B and reconnecting clients.

**Matched test**  Two voters stopped accepting writes after one stopped. With a learner on B, A could keep writing. For the last two columns, we cut the link two seconds before killing A, then matched client receipts against B. Both planned switch directions kept all receipts. make-mirror dropped the test key’s lease.

| Host | 2 voters, writes after loss | Learner, A confirmed | Absent on B |
| --- | --- | --- | --- |
| macOS | 0 | 641 | 323 |
| Ubuntu | 0 | 852 | 385 |
| Rocky | 0 | 487 | 228 |

[Test record or script](https://github.com/fjvbn2003/etcdduet/blob/1641d807751e4ea7a44733e86206c7ea67d004aa/test/results/quorum.md) · [Two-host record](https://github.com/fjvbn2003/etcdduet/blob/1641d807751e4ea7a44733e86206c7ea67d004aa/test/results/two-guest.json) · [quorum.json](https://github.com/fjvbn2003/etcdduet/blob/1641d807751e4ea7a44733e86206c7ea67d004aa/test/results/quorum.json) · [Versioned guide](https://github.com/fjvbn2003/etcdduet/blob/1641d807751e4ea7a44733e86206c7ea67d004aa/README.md)

Upstream sources  [Quorum & failure tolerance](https://etcd.io/docs/v3.6/faq/) · [Membership](https://etcd.io/docs/v3.6/op-guide/runtime-configuration/) · [Learner design](https://etcd.io/docs/v3.5/learning/design-learner/)

## weedduet

**Can a deleted file reappear?**

- **Volume replication 001 · filer.sync**  SeaweedFS can replicate volumes inside one cluster. Native filer.sync also relays changes between two filers. Use those directly if you already operate the topology and have a reconciliation process.
- **weedduet**  weedduet adds heartbeat files, byte-level checks and bounded repair previews to two independent sites running filer.sync. Assign one writer per path and use an independent digest to catch a change on both copies.
- **Trade-off**  A repair can bring back a deleted file. A later edit can replace a different one before review. A full byte scan costs bandwidth. Keep a separate versioned backup for recovery.

**What to try first**

- For one SeaweedFS cluster, check volume placement first. For independent filers, check what filer.sync does to concurrent edits.
- Pause clients and synchronization. Preview weedduet restore-missing against a trusted directory hash. Inspect both versions of any conflicts before repair.

**Does a fresh heartbeat mean that B has every file?**

We stopped B’s sync process and wrote ten more files after the first two. The table counts test names visible in A’s log at the chosen interruption point and bodies read on B after sync resumed. In each case the heartbeat advanced twice. Both Docker hosts gave these results.

| Filer A | Log IDs | B reads | Missing |
| --- | --- | --- | --- |
| Kept running | 2 | 12 | 0 |
| Killed early | 2 | 2 | 10 |
| Killed midway | 7 | 7 | 5 |
| Killed late | 12 | 12 | 0 |

`./duet-lab compare-seaweedfs` · [Reproduction and limits](seaweed.md)

**How does volume replication handle a disconnected peer?**

**Matched test**  With volume server B stopped, a single SeaweedFS 3.85 cluster with placement 001 could read the original file but refused a new upload. With independent sites A accepted it and B received the same bytes after returning. The table shows a separate conflict trial. After filer.sync each tree held four files but five paths differed. Repair restored deleted files. In a third trial only the approved directory and a sufficient copy limit allowed 27 missing files to be restored. We checked all 100 files on each site.

| Stage | Action | Differences |
| --- | --- | --- |
| filer.sync | 4 files on each site | 5 paths |
| Repair | 3 copies | 2 paths |
| Manual repair | Resolve file vs directory | 0 paths |

[Test record or script](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/conflict-repair.md) · [Two-host record](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/two-guest.json) · [conflict-repair.json](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/conflict-repair.json) · [restore-missing.json](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/restore-missing.json) · [volumes.json](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/volumes.json) · [Versioned guide](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/README.md)

Upstream sources  [filer.sync 3.85](https://github.com/seaweedfs/seaweedfs/blob/3.85/weed/command/filer_sync.go) · [Volume replication](https://github.com/seaweedfs/seaweedfs/wiki/Replication) · [Filer API](https://github.com/seaweedfs/seaweedfs/wiki/Filer-Server-API)

## sqliteduet

**Can an old, valid file pass today's restore test?**

- **Online Backup API · Litestream**  SQLite can take a consistent online backup. Litestream continuously replicates WAL changes and supports point-in-time recovery within retained history. Prefer it for frequent recovery points.
- **sqliteduet**  Use SQLite’s backup mechanism, then tie the resulting file to an application, a pair and a fresh request using HMAC. Keep the request on B and restore only to an unused path.
- **Trade-off**  An authenticated snapshot can still be behind the live writer. Scanning a full image costs time and disk space. Distribute the secret separately and never reuse a challenge.

**What to try first**

- Choose a recovery point inside your Litestream retention period. Restore to a new path and verify the expected application records.
- Have B issue a new challenge for each sqliteduet backup. Try restoring an older valid copy and confirm that B refuses it.

**Can you recover an order deleted between snapshots?**

The first backup contained order 1. We added order 2 and waited for replication. A single transaction then deleted 2 and added 3. We took a second backup and restored each file separately.

| Restore point | Tool | Order IDs |
| --- | --- | --- |
| First request | sqliteduet | 1 |
| Second request | sqliteduet | 1, 3 |
| Before deletion | Litestream | 1, 2 |
| Latest | Litestream | 1, 3 |

[Recovery records and method](sqlite.md)

**Can the receiver reject an older snapshot?**

**Matched test**  Only Litestream 0.5.20 restored order 2 from between two requested backups. We waited for each change to reach its local file replica. Taking another sqliteduet snapshot before the deletion would also have preserved that order. In a separate test two snapshots passed integrity_check but only the new one matched the receiver’s challenge.

| File | integrity_check | Fresh request |
| --- | --- | --- |
| Older copy, 1 row | ok | Rejected |
| New copy, 2 rows | ok | Accepted |

[Test record or script](https://github.com/fjvbn2003/duet-lab/blob/main/examples/controls.json) · [Two-host record](https://github.com/fjvbn2003/sqliteduet/blob/bd1063e3334ea434763bd210501bb4c87934dc4a/tests/two-guest.json) · [Versioned guide](https://github.com/fjvbn2003/sqliteduet/blob/bd1063e3334ea434763bd210501bb4c87934dc4a/README.md)

Upstream sources  [Online Backup API](https://www.sqlite.org/backup.html) · [integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) · [Litestream](https://litestream.io/how-it-works/) · [Restore options](https://litestream.io/reference/restore/) · [File replica](https://litestream.io/guides/file/)

## couchduet

**Should a delete on A remove the document on B?**

- **CouchDB Replicator**  CouchDB’s native replicator can run continuously or once, carry deletion revisions and preserve conflicting revision branches. It fits active databases that already have an application conflict policy.
- **couchduet**  Preview the live documents and attachments for a small, quiet database. Retain B-only documents. One detected conflict blocks unrelated writes in the reviewed batch before apply.
- **Trade-off**  Scanning all leaves costs memory and bandwidth. A retained document keeps equality checks degraded. Security settings, design documents and full history require a separate process.

**What to try first**

- Test the built-in CouchDB replicator with one deleted document and two competing revisions. Decide how the application will resolve them.
- Pause changes on both databases. Check that couchduet preserves a B-only document and stops before filling a gap in a conflicting batch.

**Matched test**  CouchDB 3.5.3 one-shot replication sent a deletion and retained both live branches of a conflict. An unrelated document arrived too. couchduet retained the live document on B after the source deletion and blocked both writes in the conflicting batch. We checked every open revision.

| Change | Replicator | couchduet |
| --- | --- | --- |
| Source deletion | Sent | Held |
| Live conflict branches on B | 2 | 1 |
| Separate document in same batch | Added | Held |

[Test record or script](https://github.com/fjvbn2003/couchduet/blob/b29ad714494be51aedc7859048c5bfdd25146e21/tests/replicator.json) · [Two-host record](https://github.com/fjvbn2003/couchduet/blob/b29ad714494be51aedc7859048c5bfdd25146e21/tests/two-guest.json) · [Versioned guide](https://github.com/fjvbn2003/couchduet/blob/b29ad714494be51aedc7859048c5bfdd25146e21/README.md)

Upstream sources  [Replication](https://docs.couchdb.org/en/stable/replication/intro.html) · [Conflicts](https://docs.couchdb.org/en/stable/replication/conflicts.html) · [Backups](https://docs.couchdb.org/en/stable/maintenance/backups.html)

## natsduet

**Can an interrupted replay safely resume?**

- **Mirror · Snapshot**  A native mirror continuously follows one source. Use JetStream backups and restores when stream state and consumer recovery matter. Both are better starting points for large live streams.
- **natsduet**  On an isolated target, compare every sequence, subject, body and supported header in the existing prefix. Approve the missing suffix only and check the expected sequence while appending.
- **Trade-off**  The entire prefix must be contiguous from sequence 1. Gaps, purges and consumers block the replay. Consumer positions, timestamps, policies and exactly-once processing are outside this copy.

**What to try first**

- Start with a JetStream mirror. Delete a source message and check retention on the mirror. Back up consumer state separately.
- Before running natsduet, check that the stream starts at sequence 1 with no gaps. Rehearse a missing message with consumers disconnected.

**Both mirrors report zero lag. Do they hold the same messages?**

We stopped B after copying 1–3. A accepted 4 and 5, deleted 2 and 4, then accepted 6. We restarted B, added a second mirror there and read each message. Only the earlier copies kept 2. None held 4. The source gap stopped the reviewed replay. We stopped A and read B again.

| Stream | Mirror lag | Sequences read |
| --- | --- | --- |
| A source | — | 1, 3, 5, 6 |
| B existing mirror | 0 | 1, 2, 3, 5, 6 |
| B new mirror | 0 | 1, 3, 5, 6 |
| B natsduet | — | 1, 2, 3 |

[Repeat on two NATS servers](mirrors.md)

**Separate test with a local mirror on A**

**Matched test**  After copying messages 1–3, we removed 2 from A and published 4. A local JetStream mirror retained 1–4. natsduet detected the source gap and left 1–3 intact on B. Both runs used NATS 2.15.3. The mirror shared A’s host, so this compares deletion behavior only.

| Stream | After first copy | After deleting 2 and adding 4 |
| --- | --- | --- |
| Source | 1, 2, 3 | 1, 3, 4 |
| JetStream mirror | 1, 2, 3 | 1, 2, 3, 4 |
| natsduet | 1, 2, 3 | 1, 2, 3 |

[Test record or script](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/tests/mirror.json) · [Two-host record](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/tests/two-guest.json) · [Versioned guide](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/README.md)

Upstream sources  [Sources & mirrors](https://docs.nats.io/nats-concepts/jetstream/source_and_mirror) · [Disaster recovery](https://docs.nats.io/running-a-nats-service/nats_admin/jetstream_admin/disaster_recovery)

## s3duet

**What if the same key already holds different bytes?**

- **rclone · S3 Replication**  rclone copy retains destination-only keys. Add --immutable to reject differing existing objects. sync can propagate deletions and check can compare copies. AWS S3 Replication can transfer changes asynchronously. Prefer these for general transfers or an ongoing feed.
- **s3duet**  For a small immutable prefix, read both payloads and selected metadata. A collision blocks the reviewed batch. Conditional creation protects an object that appears after review. Retain B-only objects.
- **Trade-off**  Both stores must support the required request conditions. Full reads can be expensive. Past versions, delete markers, object lock, tags and ACLs are outside the copy. A retained key still counts as drift.

**What to try first**

- Preview rclone sync with --dry-run. Inspect destination-only keys. For a continuous AWS feed, examine replication and deletion rules.
- Run s3duet against an isolated prefix. Introduce a conflicting key and confirm that even unrelated new keys wait for review.

**Matched test**  On three RustFS keys, copy and sync overwrote the conflict. Only sync deleted the B-only key. copy --immutable refused the overwrite but still added the new key. s3duet held back the new key as well until the conflict was resolved and a fresh plan approved.

| Method | Conflict on B | Only on B | New key |
| --- | --- | --- | --- |
| copy | Replaced | Kept | Copied |
| sync | Replaced | Removed | Copied |
| copy --immutable | Kept | Kept | Copied |
| s3duet | Kept | Kept | Held |

[Test record or script](https://github.com/fjvbn2003/s3duet/blob/5851c89cd0bff021e84e17ba37617e061c39171f/tests/rclone.json) · [Two-host record](https://github.com/fjvbn2003/s3duet/blob/5851c89cd0bff021e84e17ba37617e061c39171f/tests/two-guest.json) · [Versioned guide](https://github.com/fjvbn2003/s3duet/blob/5851c89cd0bff021e84e17ba37617e061c39171f/README.md)

Upstream sources  [rclone copy](https://rclone.org/commands/rclone_copy/) · [rclone sync](https://rclone.org/commands/rclone_sync/) · [rclone check](https://rclone.org/commands/rclone_check/) · [S3 Replication](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication.html) · [rclone --immutable](https://rclone.org/docs/#immutable)

## ociduet

**Does recovery require a tag, a digest or the full supply chain?**

- **Skopeo · ORAS**  Skopeo copy --all can move a multi-platform image. Use digest references at both ends and --preserve-digests to avoid moving a tag. ORAS can recursively copy referrers. Check registry support and signature policy.
- **ociduet**  Pin a release by digest. Recheck the tag before applying, reuse verified layers, leave the target tag alone and export the image from B without A. Deploy the exact digest you reviewed.
- **Trade-off**  Only supported SHA-256 image graphs are included. Referrers, attestations and signatures require a separate workflow. A digest cannot establish the identity of the builder. Protect untagged content from garbage collection.

**What to try first**

- Try Skopeo with digests at both ends. Use ORAS when you need referrers and verify the signatures against your own trust policy.
- Change the source tag after planning. Confirm ociduet rejects the old plan. Export from B and check the digest before deployment.

**Matched test**  After the source tag moved, Skopeo 1.13.3 and 1.22.2 with tag names copied the new image over B’s tag. Digest references at both ends preserved B’s tag and copied the reviewed image. ociduet rejected the stale plan, then achieved the same result with an approved digest. Use Skopeo alone if that is all you need.

| Copy method | Tag on B | Reviewed image |
| --- | --- | --- |
| Skopeo, tags | Moved | Different image |
| Skopeo, digests | Unchanged | Copied |
| ociduet, approved digest | Unchanged | Copied |

[Test record or script](https://github.com/fjvbn2003/ociduet/blob/1f0c500d52639c5ce20e47410c551f3e14700f77/tests/skopeo.json) · [Two-host record](https://github.com/fjvbn2003/ociduet/blob/1f0c500d52639c5ce20e47410c551f3e14700f77/tests/two-guest.json) · [Versioned guide](https://github.com/fjvbn2003/ociduet/blob/1f0c500d52639c5ce20e47410c551f3e14700f77/README.md)

Upstream sources  [Skopeo copy](https://github.com/containers/skopeo/blob/main/docs/skopeo-copy.1.md) · [ORAS cp](https://oras.land/docs/commands/oras_cp/) · [OCI layout](https://github.com/opencontainers/image-spec/blob/main/image-layout.md)

## gitduet

**Should a deleted branch disappear from the standby?**

- **git push --mirror · bundle**  Use git push --mirror for an exact ref mirror, including forced updates and removals. Use git bundle for offline transport and verify that the recipient has any required base objects.
- **gitduet**  Review old and new IDs on B. Allow new branches, new tags and fast-forward branch updates. Retain B-only refs, and stop on a moved tag or divergent branch before updating refs.
- **Trade-off**  A retained branch keeps equality checks degraded. History and temporary disk use can be large. LFS files, submodules, notes, hosting metadata, permissions and the choice of HEAD need separate handling.

**What to try first**

- Use git push --mirror --dry-run on a disposable mirror. Review every forced update and deletion before a real push.
- Test a divergent branch and a moved tag. Check that gitduet preserves B’s refs, then restore a working tree without contacting A.

**Matched test**  Both methods advanced main. The mirror propagated the branch deletion and tag move. gitduet kept the destination branch and refused the moved tag. Ref equality and retaining history are different goals.

| Change on A | git push --mirror | gitduet |
| --- | --- | --- |
| Fast-forward main | Applied | Applied |
| Branch deleted | Removed on B | Kept on B |
| Tag moved | Updated on B | Refused |

[Test record or script](https://github.com/fjvbn2003/duet-lab/blob/main/examples/controls.json) · [Two-host record](https://github.com/fjvbn2003/gitduet/blob/5247cff7246a26669cee6971cb833bf88b209e91/tests/two-guest.json) · [Versioned guide](https://github.com/fjvbn2003/gitduet/blob/5247cff7246a26669cee6971cb833bf88b209e91/README.md)

Upstream sources  [git push](https://git-scm.com/docs/git-push) · [git bundle](https://git-scm.com/docs/git-bundle)

## Repeat the engine tests

Use the linked version of each project on a dedicated test host. Confirm both containers and any local test data are disposable. These tests create and remove containers, isolate networks or delete fixture data. Never supply production endpoints or credentials.

| Repository | Reproduce |
| --- | --- |
| duet-lab | `python3 -m duet_lab.confirmations --record new-confirmations.json` |
| duet-lab | `python3 -m duet_lab.nats_control --record new-mirrors.json` |
| duet-lab | `./duet-lab compare-postgres --json comparison.json` |
| duet-lab | `./duet-lab compare-sqlite --litestream /path/to/litestream --fetch` |
| pgduet | [pgbench setup](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/test/results/paired-benchmark.md) |
| mariaduet | `make compare` · `test/scenarios.sh t03 t04` |
| valkeyduet | `make compare` · `test/scenarios.sh t03` |
| weedduet | `make compare` · `test/scenarios.sh t03 t11` |
| clickduet | `make compare` · `test/scenarios.sh s06 s17` |
| etcdduet | `test/scenarios.sh e01 e02 e04 e05 e10 e14` |
| couchduet, natsduet | `make compare` |
| s3duet | `make compare` (rclone) |
| ociduet | `make offline-reader compare` (Skopeo) |

From Duet Lab, `python3 -m duet_lab.comparison --verify` downloads the reviewed evidence at the pinned commits and checks the SHA-256 digests. It also checks the numeric results for all six running engines, CouchDB and NATS against the recorded measurements. No downloaded file is executed.

## Repeat the Git and SQLite controls

Run from a trusted Duet Lab checkout with Python 3.9+ and Git. The first command checks the recorded results offline. The second downloads two pinned scripts, checks their SHA-256 digests and runs them in a temporary directory. Review those programs before running them.

```sh
python3 -m duet_lab.controls
python3 -m duet_lab.controls --fetch --json controls-local.json
```

For an offline run replace `--fetch` with `--checkouts DIR`. Place the two pinned `gitduet` and `sqliteduet` directories under DIR. The output file must be new.
