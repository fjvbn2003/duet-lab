# Monitor an existing pair

[Duet Lab](../README.md) · [SeaweedFS 검사 설정](tree.ko.md) · [Alert rules](rules.yml) · [Test cases](rules.test.yml)

The collector invokes one installed Duet tool's `check --json` command.
It never runs the lab or changes the node roles. Use the same dedicated
account and environment that can run the read-only probe. Provide a trusted,
existing node_exporter textfile directory writable by that account and
readable by the exporter. Restrict all other write access to the directory.

A healthy link can connect two copies missing the same order. For a closed
batch, [audit the signed client window](window.md) ([한국어](window.ko.md)).
This second command reads your exports offline. Use a separate inventory
entry even if you already monitor the database.

## Start locally

```sh
out=$(mktemp -d)
./duet-lab collect --directory "$out" --pair west --deadline 30 \
  /usr/local/bin/valkeyduet --timeout 5 --max-lag-bytes 1048576
cat "$out/duet_valkeyduet_west.prom"

./duet-lab collect --directory "$out" --pair billing \
  --pg-config /etc/pgduet/monitor.conf /usr/local/bin/pgduet --timeout 5
```

Put the collector options before the executable. Everything after it goes
to the tool's `check` command. Use only trusted, absolute executable paths.
Keep credentials in the tool's protected configuration. Read the tool's
own operations guide before choosing a lag budget.

Schedule one invocation per minute for each pair, using the service manager
on the host. Enable the node_exporter textfile collector for that directory.
The generated file has mode 0644. Restrict the directory if labels or metrics
are sensitive. Separate invocations for the same output use a nonblocking
advisory lock. Running the job twice should never publish partial output.

| Exit | Collector success | Healthy | Interpretation |
| --- | --- | --- | --- |
| 0 | 1 | 1 | Probe passed |
| 1 | 1 | 0 | One or more reasons reported |
| 2 | 0 | 0 | Command failed, timed out or returned invalid data |
| 2 | No update | No update | Bad arguments, busy lock or publication error |

The textfile includes a completion timestamp in seconds. A failed command
replaces the old success sample. No untrusted stderr becomes a label.
After a failed publication the existing file ages out through the stale rule.
If the command is hung, the deadline includes the time to start the client.
Choose a deadline shorter than your schedule interval.

## Load the rules

Add `rules.yml` to Prometheus rule files and validate with `promtool test rules
rules.test.yml` from this directory. The tests exercise degraded replication,
failed collectors, old timestamps, missing files, clocks running ahead and
omitted tree checks, missing signatures, receipt exceptions, expired reviews
and incomplete audits. They also drop a single status flag while the timestamp
continues to advance. [Follow that alert on both targets](../docs/metric-gap.md)
([한국어](../docs/metric-gap.ko.md)).
Add your own routing and escalation policy. Never connect these alerts to
a promotion or write-routing command.

For a [signed window](window.md#the-dashboard-shows-half-an-order)
([한국어](window.ko.md#예외가-05건으로-찍혔습니다)), test the alert route before
switching rules. `DuetWindowAuditIncomplete` now uses the collector's labels,
including extra scrape labels. It no longer depends on a separate inventory
entry. A fresh success with a missing, negative, fractional or nonfinite
count or expiration leaves the result unknown. The two-minute hold continues
even if a different field fails in the next evaluation.

For missing files create a **separate, static** inventory textfile per target.
Keep the instance and job labels aligned with the same exporter. For example,

```text
duet_expected{tool="valkeyduet",pair="west"} 1
duet_expected{tool="pgduet",pair="billing"} 1
```

Alert independently on an unavailable exporter (`up == 0` for the relevant
job), a missing scrape target and textfile parse errors. If the entire
exporter disappears, its local inventory disappears too. Compare the
registered targets to your service inventory outside that exporter.

## Watch both exporters independently

The optional [pair.example.yml](pair.example.yml) on `main` defines two
expected scrape targets in Prometheus itself. It supplements the eleven rules
in `rules.yml`. It does not ship in the RC2 archive.

1. Keep the example intact for the tests. In a copy for your site, replace
   **both** recording rules' `job` and `instance` labels with the final labels
   visible in Prometheus, including ports. Use unique identities across all
   monitored sites. Set `tool` and `pair` to match each static `duet_expected`
   file. An extra `check` label on the local series is allowed.
2. In a test environment, load `rules.yml` and the edited copy once. List
   them explicitly in `rule_files`. Avoid a wildcard that would also load the
   example or test fixtures. Look for exactly two `duet_watch_target` series
   for this pair and a matching `duet_expected == 1` on each exporter.
3. The [scrape status](https://prometheus.io/docs/concepts/jobs_instances/)
   must be `up == 1` and `node_textfile_scrape_error == 0` on that same
   target. A missing series, failed scrape, read error or inventory mismatch
   starts the `DuetObservationGap` timer when the rule first sees it. The
   rule runs once a minute. It fires on an evaluation where the gap has
   persisted for at least two minutes. Check for an increase in
   `prometheus_rule_group_iterations_missed_total`. Staleness, skipped
   evaluations and notification delivery can extend the time to a page.
4. From this directory, run the checks below with the original files.
   Expect `SUCCESS` from both. The test moves A through a failed scrape,
   removal, a parse error and recovery while B stays visible. A second case
   shows how both targets can disappear from coverage at once. The third
   shows why coverage can return while `DuetSampleMissing` still fires.

```sh
promtool check rules rules.yml pair.example.yml roles.example.yml
promtool test rules rules.test.yml
```

In an isolated drill, confirm your on-call route receives a firing and a
resolved notification for the correct node. A silent Prometheus server or
failed delivery needs separate monitoring. A cleared alert does not prove that
the sample is fresh, that both copies agree or that a write switch is safe.

## Two healthy targets can be one machine

In our Valkey drill two different scrape targets both received A’s response.
Both collectors looked healthy, yet neither target showed B’s role.
[Compare the readings](roles.md) ([한국어](roles.ko.md)) before enabling
[three optional role alerts](roles.example.yml). Use an approved host list,
the two-target inventory above and exactly two service nodes. Leave these
rules disabled for other topologies.

**When Mismatch clears**, a missing role flag can look like recovery.
[See what reached the receiver](notice.md) ([한국어](notice.ko.md)) in a two-VM outage.
The [optional Review rule](notice.example.yml) keeps one request open through a sustained change
in symptoms. It needs its own copy of the approved owner and has a two-minute timer.

## One gauge is missing

A fresh timestamp alone does not establish that a check worked. `DuetSampleIncomplete`
keeps the target’s alert pending when the missing gauge changes. It fires
after two minutes if the sample remains incomplete. Check each node separately.

- A missing or nonbinary `duet_collector_success` leaves the result unknown.
- A failed collector (`0`) already has its own alert, `DuetCollectorFailed`.
- When collection succeeds, replication probes also need a binary `duet_healthy`.
  A signed client window (`tool="duet-lab"`) has its own result and expiration.
- A `NaN` timestamp is invalid. Stale, missing and future timestamps have
  separate rules. A missing timestamp requires the inventory described above.

RC2 predates this alert. Keep the rules and fixtures from the same revision.

## Respond

1. Check exporter reachability, sample time and collector success.
2. For replication faults, read `duet_fault` and confirm via the CLI on both sides.
3. Keep writes on hold if ownership is uncertain. Save both histories, verify
   fencing, compare data and get operator approval before recovery.

## MariaDB node with an older copy of its data

A mariaduet version with this check compares the last change of each node with
what the other node applied. An older Duet Lab rejects the new reasons with
exit 2, so update the lab first.

| Signal | Meaning |
| --- | --- |
| `reason="local_history_lost"` | This node came back empty or from an older copy. The peer skips its new writes without an error. Keep clients away from this node. |
| `reason="peer_history_lost"` | The peer came back empty or from an older copy. Do not empty this node, because it can hold the only complete copy. |
| `reason="history_unknown"` | A node stopped answering during the comparison. Run `mariaduet check` again. |

After enough new writes the numbers match again and the check no longer sees
the loss. Follow "Restoring a node from a backup" in the mariaduet operations guide.

## etcd with three voting members

An etcdduet version with the `expand` command can turn a pair into three
voting members. Its `check --json` then reports a third node. The collector
publishes it as `duet_node_up` with `node="other"`, next to `local` and `peer`.
The metric names stay the same. An older Duet Lab rejects that report with
exit 2, so update the lab on all three hosts before you expand.

| Signal | Meaning with three voting members |
| --- | --- |
| `reason="other_unavailable"` or `"peer_unavailable"` | That member did not answer. If only one is down, the other two still accept writes, but `duet_healthy` is 0 and `DuetReplicationDegraded` fires. Repair it before a second one is lost: one member alone accepts no writes. |
| `reason="other_port_unreachable"` or `"peer_port_unreachable"` | The member answers clients, but this host cannot reach its peer port. If the port is closed between the two members, they may not elect a leader once the third is lost. A wrong probe address gives the same reason. Behind NAT, check the addresses given with `--peer-probe` and `--other-probe` first. |
| `duet_etcdduet_lag_entries` | Furthest Raft index minus the slowest applied index among the members that answered. The metric's help text describes a pair. |
| `duet_etcdduet_local_lead` | Whether this node is the leader. All three vote. The help text describes a pair. |

Run the collector on all three hosts with the same `pair` name and add a
`duet_expected` line on each. Each host tests only its own connections to the
peer ports. For [pair.example.yml](pair.example.yml) add a third recording rule
for the third exporter and look for three `duet_watch_target` series.

Only the collector shows the third member. The replay page and the lab's own
experiments use two nodes, and a recording with a third one is refused.

## Verify a closed SeaweedFS directory

A recent heartbeat proves that a marker crossed the link. In an
[interrupted writer drill](../docs/isolated-writer.md) the marker arrived
while B still lacked ten acknowledged objects. Check both payload trees
against **independent, immutable originals**. Choose a closed bucket or
prefix with at least one file. Finish all writes before preparing the
reference. Do not take the baseline from either live filer.

```sh
# On the review host, from a vetted weedduet checkout
python3 examples/review_tree.py /archive/orders \
  --path /buckets/orders --min-files 12 > orders.json
```

Check the exit status, file count, byte total, application path and digest.
Have the operator approve the record and deploy it read-only over a trusted
channel to the probe host. Keep the reference and all parent directories
outside the control of the filer and the collector. A hash in the file
does not authenticate who supplied it.

```sh
# From the lab checkout, using private endpoints over a protected network
./duet-lab collect --directory "$out" --pair closed --deadline 30 \
  --tree-reference /etc/duet/orders.json /usr/local/bin/weedduet \
  --a http://filer-a:8888 --b http://filer-b:8888 --max-age-seconds 10
```

Use a dedicated `pair` label for each review, separate from any lightweight
heartbeat job. In the static inventory add this line for that job.

```text
duet_expected{tool="weedduet",pair="closed",check="tree"} 1
```

The collector runs `verify --read-data --summary` and then `check` under
one deadline, using the same endpoints. For this mode the only tool flags
are `--a`, `--b`, `--max-age-seconds` and the heartbeat's `--timeout`.
The scan caps listed bytes across both nodes at twice the reviewed total.
Size the interval and stale rules for the full read cost. A moving listing,
changed digest or exceeded budget fails the probe. A timeout or invalid
report fails the collector. Neither path enables writes.

| Signal | Meaning and first action |
| --- | --- |
| `duet_weedduet_tree_verified 0` | Check `duet_fault` and preserve both histories. Matching trees may still differ from the approved reference. |
| `duet_weedduet_tree_exclusive_paths{node="a"} 10` | Ten paths exist on A only. Investigate before copying. They could include intentional deletions on B. |
| `DuetTreeCheckMissing` | A fresh, successful collector for the required job omitted the tree result. Check its command and static inventory. |
| `DuetReplicationDegraded` | A valid report failed the heartbeat or the required tree check. Inspect both results independently. |

Review names, directory entries, lengths and file contents only. ACLs, S3
metadata, deleted versions and application consistency need separate tests.
A read can race mutations. Keep the original independent and approve a new
record for each new window. Never refresh automatically to silence an alert.

### Collection succeeded but the contents did not match

[Both VMs](https://fjvbn2003.github.io/duet-lab/cases/weedduet.html#one-byte) held 100 files and 282 bytes each. We changed `a1` to `x1` in `a-1.txt` in a separate offline copy and built a second reference. With that reference, both observers reported these values. Common labels are omitted.

```text
duet_collector_success 1
duet_weedduet_tree_verified 0
duet_fault{reason="tree_mismatch"} 1
```

The live files stayed untouched. Both checks passed with the [original reference](../examples/weedduet/partition-pair.json). During a real incident, these metrics alone cannot tell you whether the fault is in the data or the reference. Preserve both copies and check the approval record.

In the [rule test](rules.test.yml), `DuetReplicationDegraded` fires after two minutes in this state. `DuetCollectorFailed` stays inactive. We replayed the observed values with simulated time.

### Require a reviewer signature

Follow the [signed-window procedure](../docs/signed-window.md) to check
the original JSON, pair, window, signer, revocation policy and record age
before reading the two sites. The collector checks the signing policy again
before publication. Replace the `check="tree"` entry for this pair in the
independent static inventory with this entry.

```text
duet_expected{tool="weedduet",pair="shop",check="signed_tree"} 1
```

`DuetTreeCheckMissing` covers a missing tree check. `DuetTreeSignatureMissing`
covers a successful, fresh collection with a tree result but no valid
signature metric for three minutes. A rejected key or changed file instead
returns exit 2 and replaces a previous success with a failed collector sample.
Check `duet_weedduet_tree_reference_signed 1` and
`duet_weedduet_tree_verified 1` separately. A signed reference can identify
a mismatch. Keep the trusted signer files outside the incoming data path.

## Snapshot checks

For [sqliteduet](https://github.com/fjvbn2003/sqliteduet), collect on B.
The first pair name is the metric label. The second checks the identity in
the receipt. The probe reads the entire copy. Set a deadline long enough
for the configured size and adjust alert intervals for large archives.

```sh
./duet-lab collect --pair shop --directory "$out" --deadline 55 \
  /usr/local/bin/sqliteduet /srv/snapshots/order-001.db --pair shop \
  --key-file /etc/shop/receipt.key --max-age-seconds 3600 --timeout 50
```

`duet_component_ok` reports `receipt` and `snapshot` individually.
`duet_sqliteduet_age_seconds` measures the time since the backup began.
These components cannot report whether the writer is online.

## Backup and transfer checks

Use the read-only credentials and limits documented by each project.
These checks can read every selected object, document, blob or message.
Budget for network costs, memory and time. Test a representative scan
before setting the interval. In the examples below the CLI timeout is
shorter than the collector deadline so a tool can report a failure first.

```sh
./duet-lab collect --pair release --directory "$out" --deadline 55 \
  /usr/local/bin/gitduet https://github.com/fjvbn2003/duet-lab.git /srv/mirror/lab.git --timeout 45

./duet-lab collect --pair app --directory "$out" --deadline 55 \
  /usr/local/bin/ociduet https://registry-a.example.org/team/app:stable \
  https://registry-b.example.org/recovery/app --timeout 45

./duet-lab collect --pair receipts --directory "$out" --deadline 55 \
  /usr/local/bin/couchduet https://db-a.example.org/orders https://db-b.example.org/orders --timeout 45

./duet-lab collect --pair assets --directory "$out" --deadline 55 \
  /usr/local/bin/s3duet https://store-a.example.org/assets https://store-b.example.org/assets \
  --prefix 'published/' --timeout 45

./duet-lab collect --pair events --directory "$out" --deadline 55 \
  /usr/local/bin/natsduet tls://a.example.org/ORDERS tls://b.example.org/ORDERS --timeout 45
```

The two `duet_node_up` labels are `a` for source and `b` for target. With
transfer tools the probe can reach both endpoints and still return a fault.
Include `duet_healthy` and `duet_fault` on your dashboard. Metric values alone
cannot prove a common history.

| Tool | Example diagnostic | First check |
| --- | --- | --- |
| [gitduet](https://github.com/fjvbn2003/gitduet) | `duet_gitduet_different_refs` | Inspect both branch and tag IDs before any update |
| [ociduet](https://github.com/fjvbn2003/ociduet) | `duet_ociduet_missing_objects` | Confirm the expected source digest and the registry retention policy |
| [couchduet](https://github.com/fjvbn2003/couchduet) | `duet_couchduet_conflicts` | Reconcile document leaves and tombstones |
| [s3duet](https://github.com/fjvbn2003/s3duet) | `duet_s3duet_conflicting_objects` | Check object bytes and the selected metadata |
| [natsduet](https://github.com/fjvbn2003/natsduet) | `duet_natsduet_pending_messages` | Check for divergence even when the backlog is zero |

The collector accepts only documented aggregate measurements and fixed
reason codes. It rejects a healthy report with missing fields, nonzero
drift counts or unequal inventory counts. It never passes an approval
to a write command. Avoid logging command arguments or environment values.
