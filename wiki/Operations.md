[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Operations-KO)

## Monitor and assess readiness

### A is healthy, but the app cannot connect

[Watch A return with order 2](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&step=4). `HELD · A` means the proxy refuses new connections. A successful probe tells you what A can do. It does not record an operator’s approval.

1. Compare the last destination with the privileges of the application login.
2. Check that clients bypassing the proxy have also stopped. Look up every order without a receipt on both nodes by ID.
3. Keep the route closed until the checks are complete. Before changing servers, confirm that the previous proxy has exited.

[Repeat the exercise and review its limits](https://github.com/fjvbn2003/duet-lab/blob/main/examples/approved_route/README.md). This example was added after RC2.

### A new order appeared after revoking writes

An app can commit an earlier `INSERT` on the original connection.
Compare rows 3 and 4 of [the late commit experiment](https://fjvbn2003.github.io/duet-lab/route.html?lang=en#drain-en).
The grants check passed even after the app came back. Block reconnects and
[inspect sessions and prepared transactions](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.md) before reviewing the route.

### The check stopped with no app sessions

`a_prepared_transactions` means that a prepared transaction on A is waiting for a decision.
[Compare a commit with a rollback](https://fjvbn2003.github.io/duet-lab/route.html?lang=en#prepared-en).
Both trials ended with zero sessions and a passing check. Only one kept order 2.
Never guess how to settle a transaction. Keep the route closed until you can check the transaction
manager’s decision against the app’s receipts.

### pgduet passed verification, but the last order looks wrong

[Switch between orders 52 and 53](https://fjvbn2003.github.io/duet-lab/cases/pgduet.html#two-clocks).
For both orders, the write to B followed A’s acknowledgment. When replication resumed, both nodes read A’s value for 52 and B’s value for 53.
An exit code of 0 from `verify` does not tell you whether the second write survived.

Pause writes on both nodes. Find the table and primary key in each node’s `pgduet.conflict_log`.
`kept_local` means this node kept its own row. `applied_remote` means it accepted its peer’s row.
Compare `lost_row` with the app’s receipts. Keep the raw log out of public issues because it can contain customer data.
If the log is missing or a request cannot be accounted for, leave writes closed for operator review.

### Both nodes have order 43. Only B has the receipt.

[Compare three checks on the same data](https://fjvbn2003.github.io/duet-lab/cases/pgduet.html#missing-receipt)

`pgduet init --all --assume-synced` succeeded on the
[tested revision](https://github.com/fjvbn2003/pgduet/tree/2c7166684c6856bb67e7af6fdb4bd83077d3b25f).
The orders table joined replication. The receipts table existed only on B and stayed outside it.

| Check | Exit | What to look for |
| --- | --- | --- |
| `pgduet verify` | 0 | A `NOTE` names `public.receipts`. |
| `pgduet verify --all-managed` | 2 | The same table appears under `FAIL`. |
| `pgduet verify --all-managed --require-table public.orders --require-table public.receipts` | 1 | Both managed lists lack the required table. |

All three checks omit `--wait` because it writes heartbeats. Other errors can return 1 too.
Read the message. Keep an independent list of required tables so you can detect a table missing from both nodes.

Stop the handoff. Preserve both copies and check the application ledger before choosing a repair.
`add-table` does not copy existing rows.

### Both copies have the same two keys

The copies may have differed before replication started. With orders 41 and 43 on both sides,
[pgduet 2c71666](https://github.com/fjvbn2003/pgduet/tree/2c7166684c6856bb67e7af6fdb4bd83077d3b25f)
started replication with `init --assume-synced` even though order 43 had different values.
The option copies no existing rows. Keep writes closed, preserve both preloaded copies and
[compare the table list and the actual orders](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.md#pgduet-pair) first.

### The log stops at 168

[Look for 169 on both nodes](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en). A can store a row before the client logs a reply.
In our second trial both servers already had 169 when we checked after restarting A.

Pause retries. Find the original request ID in the application. Guessing the next number can lead you to a different request.
Compare both rows with the application record. For a payment, check the processor’s record too.
If you cannot read both sides or the records differ, stop the handoff and preserve both copies.

### Both MariaDB servers show one pending transaction

[Order 2 appeared on both servers](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en). We checked that the transaction IDs matched.
Counts alone cannot tell you that. Keep writes closed and [check both hosts with `--check-xa`](https://github.com/fjvbn2003/mariaduet/blob/main/docs/xa.md).
Treat a missing count as unknown. Before approval, reconcile the coordinator’s record,
the order list and the reply sent to the customer.

### A said OK, but B has no order

[Compare Valkey orders 208 and 209](https://fjvbn2003.github.io/duet-lab/cases/valkeyduet.html#replica-window). We cut the link from A to B. Neither order appeared on B. When we opened a copy of A’s files we found 208.

In a separate run we issued `WAIT 1 100` immediately after `SET` on the same connection. A zero meant we lacked confirmation from B. The write survived on A.

Check both copies and the order ledger by request ID. If A is inaccessible, leave the outcome unresolved. Hold automatic retries and keep B read-only. [Read the 24 trials](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.md#replica-window)

### Both stores have 28 bytes. Can accounting proceed?

[Check the store label and closing file on invoice 43](https://fjvbn2003.github.io/duet-lab/cases/s3duet.html#saved-invoice). Both stores agreed after we gave them the same wrong label. They also agreed after both lost the empty closing file.

Keep the reviewed `standby_sha256` separately at closing time. Run `audit` against B using that value. If the check fails, pause writes and consult the closing ledger. [Five steps and an incomplete response](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.md#saved-invoice)

### The Git audit passed, but the original amount is missing

[Look for the old tag for order 43](https://fjvbn2003.github.io/duet-lab/cases/gitduet.html#saved-refs). Its first review recorded 700. The current amount is 900. `gitduet audit` passed twice. We could read the first annotation only after adding a separate archive.

Match the saved names to the full object IDs in the plan from before the replacement. Check the tag target and text in an empty restore. This exercise uses [standalone revision 18b6ed22](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.md#saved-refs), newer than the clients in RC2 and the Lab kit.

### The etcd alarm cleared and two commands exited 0

[Follow the next request after order 42](https://fjvbn2003.github.io/duet-lab/cases/etcdduet.html#etcd-space). We used the RC2 copy of `etcdduet` with etcd 3.7.4.

1. The read-only `check` reported zero lag. We read order 42 on both nodes. B’s file was still 912 KiB over quota.
2. `status` wrote a marker. It reached B and the command exited 0. B raised `NOSPACE` again.
3. The next `check` reported `endpoint_error`. A refused orders 43, 44 and 45.

Keep writes paused. Compare each file with its quota. Bytes in use alone leave out free pages inside the file.
The [trial notes](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.md#etcd-space) show when the alarm returned.

[On two VMs](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.md#etcd-space-vms), B was 228 KiB over quota. The next three orders failed there too.

### B still refuses writes after freeing disk space

We filled a disposable 150 MiB filesystem on SeaweedFS 3.85. Sixty seconds after removing the filler, only 1,172 KiB was free. We restarted B and watched for another minute. A returned 200. B still returned `503 no: writes_failed`. Those times describe one run.

Keep B out of the route. Check whether the free space shrinks again and look for metadata write errors. Save anything unique to B separately and compare both servers with the original inventory. The test starts over on an empty disk. Wiping a working disk would lose any files found only on B.

[Filer checks](https://github.com/fjvbn2003/weedduet/blob/main/docs/routing.md) · [The isolated fill_disk test](https://github.com/fjvbn2003/weedduet/blob/main/test/routing.sh)

### Which signal is missing?

The [collector](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/README.md) writes a Prometheus textfile from an installed client's read-only `check --json`. Review the [eleven alerts](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/rules.yml) alongside their [tests](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/rules.test.yml). Use alerts to page an operator. Keep promotion, restart and DNS changes out of the alert handler.

| Signal | Follow up |
| --- | --- |
| `DuetReplicationDegraded` | Check roles, replication position and actual requests on both nodes. |
| `DuetCollectorFailed` | Check credentials, binary and timeout before inferring loss. |
| `DuetSampleIncomplete` | Check time, success and health per target. Leave missing values blank. |
| `DuetSampleStale`, `DuetSampleMissing`, `DuetClockSkew` | Check frequency, clocks, node inventory and exporter access. |
| `DuetWindowExceptions` | Check this window for missing, changed or unresolved IDs. |

[Audit a signed window](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/window.md) · [Check a SeaweedFS tree](https://github.com/fjvbn2003/duet-lab/blob/main/docs/seaweed.md)

### Both targets are up. Which value is missing?

Both reported `up=1`. A lacked `duet_healthy`. B reported health 0 without `duet_collector_success`. We needed both gauges back to confirm that only B had a fault.

[Synthetic Prometheus trial](https://github.com/fjvbn2003/duet-lab/blob/main/docs/metric-gap.md) · [Two alerts](https://fjvbn2003.github.io/duet-lab/metric-gap.en.svg). `DuetSampleIncomplete` was added after RC2.

### The dashboard shows half an order

Check for averaging. The old rule counted [a raw 0.5](https://fjvbn2003.github.io/duet-lab/window-metrics.en.svg) as an exception. The revised rule fired `DuetWindowAuditIncomplete` two minutes later. [Check the alert route](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/window.md#the-dashboard-shows-half-an-order)

### Both targets say primary

Valkey’s `local_primary` reads 1 on a primary and 0 on a replica. A dash (–) means the reading is missing. We started with target a reading A and b reading B, then sent the same response to both targets.

[![A reported 1 and B reported 0. Both targets a and b got A’s response, so each recorded 1.](https://fjvbn2003.github.io/duet-lab/role-flags.en.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pair-roles)

Both servers ran throughout the first five scenes. Only the last one stopped Valkey on A. Both exporters still answered, but neither had a role reading. After restarting the original A we read the same value for order 43 on both servers.

Hold the switch. Trace each target back to its host, connect to the two hosts separately and check their roles and last requests. We added the [experiment and three optional alerts](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/roles.md) after RC2.

### Mismatch closed. Is B back?

At 16:42:23 UTC, Alertmanager reported the mismatch as resolved. B’s flag had disappeared. Both scrape targets still answered, but only one flag was available for comparison.

[![Review remained open for the 118.8 seconds between Mismatch closing and Unverified firing.](https://fjvbn2003.github.io/duet-lab/notice.en.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Role-notices)

In this simulation the next notification arrived 118.8 seconds later. A separate request to check both roles, `DuetPairRoleReview`, stayed open. Keep writes on hold while a reading is missing or the two readings have switched places.

[Notification order and optional rule](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/notice.md) · [Receiver times](https://github.com/fjvbn2003/duet-lab/blob/main/examples/role-notices.json) · [What reached us when we stopped A on two VMs](https://github.com/fjvbn2003/duet-lab/blob/main/examples/notice-valkey.json)

### Three checks that need a closer look

- [MariaDB stopped reporting replication lag.](https://fjvbn2003.github.io/duet-lab/cases/mariaduet.html#ubuntu) During the cut, B still held the old value. Leave the gap in the graph instead of filling it with zero.
- [NATS had four messages on each server.](https://fjvbn2003.github.io/duet-lab/cases/natsduet.html#ubuntu) The pending count was zero. The fourth messages had different bodies. Check publisher and consumer records before overwriting either one.
- [SeaweedFS returned file 32.](https://fjvbn2003.github.io/duet-lab/cases/weedduet.html#rejoin) File 28 was missing. Recheck the original list of accepted writes, one path at a time. [Even when all files are present](https://fjvbn2003.github.io/duet-lab/cases/weedduet.html#one-byte), check where the reference came from.

### Will a missing node_exporter trigger an alert?

Only if the monitoring system still knows which nodes to expect. `DuetSampleMissing` compares a sample to a local inventory. If both vanish with the exporter, this rule can go quiet.

The optional [two-node example on main](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/pair.example.yml) keeps a second inventory in Prometheus. A failed scrape followed by removal from discovery still counts as one gap. The first rule evaluation that detects it starts the two-minute wait for `DuetObservationGap`. Discovery, missed evaluations and notification delivery can add time. Check `prometheus_rule_group_iterations_missed_total` when an alert arrives late.

1. Check `up` for the exact job and instance. A zero means the scrape failed. If the series is absent, check discovery and the final labels.
2. Check `node_textfile_scrape_error`. A one means a textfile read or parse failed. If absent on a reachable target, check whether the textfile collector runs.
3. Check that each exporter exposes `duet_expected` with value one for the right tool and pair. Then inspect the sample age and compare requests before deciding whether to reopen writes.

Test the notification route separately. Keep writes on hold when a signal is missing. An alert clearing says nothing about the last accepted order.

### Moving service images offline

Record the trusted origin, approved platform digest, config ID and ordered layer DiffIDs. [Save the image](https://docs.podman.io/en/latest/markdown/podman-save.1.html) in a trusted environment and deliver the archive hash independently. Verify the file before [loading it](https://docs.podman.io/en/latest/markdown/podman-load.1.html) into a fresh isolated store. Format conversion can change the manifest digest. Preserve the original approval and compare the config ID, OS, architecture and [ordered layers](https://github.com/opencontainers/image-spec/blob/main/config.md#layer-diffid). Stop on a mismatch.

### Before using real data

- Define acceptable data loss (RPO) and recovery time (RTO) in application terms. Measure through recovery with realistic peak load and disk usage.
- Identify failures shared by both hosts. Rehearse access restrictions, certificate rotation, independent fencing and prevention of automatic restart.
- Retain historical backups separately. Restore and compare them with receipts. Rehearse situations where the operator must refuse a switch.
- For a new engine build, check replication, interruption, restore and retry under the intended configuration before approval. Recorded trials cannot establish zero loss or a service level.

---

[Find gaps and uncertain writes](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data) · [Run a pilot with your team](https://github.com/fjvbn2003/duet-lab/wiki/Pilot)
