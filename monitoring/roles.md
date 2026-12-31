# When both Valkey targets say primary

[한국어](roles.ko.md) · [Try six readings](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pair-roles) · [Observations](../examples/role-flags.json) · [Optional rules](roles.example.yml)

Both targets showed `1`. At that moment A was the primary and B was a replica.
In this test we fed A’s response to two targets. Both looked healthy.
None of the eleven base alerts or `DuetObservationGap` fired.

[![Both targets recorded A’s reading of 1. B reported 0 but neither target received it.](../docs/role-flags.en.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pair-roles)

## If this alert just fired

1. **Hold the switch.** If both nodes could accept writes, use your approved procedure to fence writes.
   Include direct connections and retries. Never wire these alerts to promotion or DNS changes.
2. In Prometheus Targets, compare the final `job` and `instance` labels with the scrape URLs.
   Follow each proxy or service address back to the host that answered it. Two URLs can lead to one host.
3. Connect to A and B separately over a management path. Verify the host and account first.
   Compare `metrics.local_primary`, `healthy` and `reasons` from `valkeyduet check --json`
   with the first line of `valkeyduet cli ROLE`. Record a missing role as missing.
4. Look up the last orders by their original request IDs on both copies and compare the results with the application log.
   If either copy is unavailable or they disagree, preserve both. Recovery needs an isolated old writer,
   a decision on each uncertain request and an operator’s approval.

| Alert | What Prometheus saw | Where to start |
| --- | --- | --- |
| `DuetPairRoleMismatch` | Both 1 or both 0 | A repeated response or two hosts reporting the same role |
| `DuetPairRoleReversed` | One 1, but the designated host says 0 | Swapped targets or a recorded change of roles |
| `DuetPairRoleUnverified` | The two readings could not be compared for at least two minutes | Timestamps, collection results, role flags and target inventory |

The first two fire on the evaluation that detects them. The last starts its timer
on the first evaluation that cannot compare the pair. The group runs once a minute.
Allow for collection delays, [missed evaluations and notification delivery](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

**Got a resolved message?** If b loses its flag, Mismatch clears even when both targets still answer.
[Follow the next two minutes](notice.md) before closing the incident.

## Start on an isolated Prometheus server

We added these optional rules on `main` after RC2. Use them with **exactly two hosts**
after [setting up the collector](README.md#start-locally). Pick one tool per pair and run it on both hosts.

| Tool | Which host should report 1? |
| --- | --- |
| `valkeyduet` | The Valkey primary (`duet_valkeyduet_local_primary`) |
| `clickduet` | The host running the voting Keeper (`duet_clickduet_local_lead`) |
| `etcdduet` | The voting member (`duet_etcdduet_local_lead`). The other member is a learner. |

The Keeper flag cannot establish which clients can write to ClickHouse.
If an etcd report includes `node="other"`, the comparison stops even when that third member is down.
We tried all three pairs on two VMs. Only the Valkey trial included a server stop.

1. Run these checks in `monitoring` with the unedited files. Both should report `SUCCESS`.

   ```sh
   promtool check rules rules.yml pair.example.yml roles.example.yml
   promtool test rules rules.test.yml
   ```

2. In a copy of [pair.example.yml](pair.example.yml), change both `duet_watch_target` records
   to use the final target labels, including ports. Keep a static inventory such as
   `duet_expected{tool="valkeyduet",pair="west"} 1` on each host. Match the tool and pair names throughout.
3. In a copy of [roles.example.yml](roles.example.yml), set `duet_role_owner` to the host
   **expected to report 1 according to the approved change record**. Here it is `duet-a.example:9100`
   in job `duet-nodes`. Never update it automatically from a reading. For more pairs,
   keep two target records and one owner record per `job, pair, tool`. Load the shared rules once.
4. List `rules.yml` and the two edited files once each under `rule_files` in your test Prometheus.
   Run `promtool check config prometheus.yml`, then reload using your normal procedure.
   After a few evaluations, run each query separately.

```promql
duet_role_owner{job="duet-nodes",tool="valkeyduet",pair="west"}
duet:pair_role_checked{job="duet-nodes",tool="valkeyduet",pair="west"}
duet:pair_roles_comparable{job="duet-nodes",tool="valkeyduet",pair="west"}
```

Expect one row for A, then two rows with distinct instances, then one row with value 1.
The last result means **comparable**. Two 1s are comparable too.
Removing `duet_role_owner` removes all three alerts for that pair. Check it against a separate inventory.

- The flags must each be 0 or 1. Both scrapes, textfile reads, collections and health checks must succeed.
  Use matching labels for a host’s role, result and completion time.
- The completion times must fall between 180 seconds before and 60 seconds after the evaluation time,
  and within 60 seconds of each other. Allow for delays when scheduling the checks.
- Use a test pair to verify that the intended receiver sees both firing and resolved notifications.
  To roll back, restore the previous rule configuration, check and reload it.
  Verify the original rules and targets are still present.

## What we observed on two VMs

We ran Valkey 9.2.2 on two Ubuntu 24.04 guests on separate hosts. Each ran `collect` and `valkeyduet` from
[RC2](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) and node_exporter 1.13.1.
We used `--require-replica` with no witness. We wrote `received` once to `order:43` and read it on both hosts.

Two Prometheus 3.5.0 processes scraped the same adapter every two seconds.
One loaded the base rules and two-target inventory. The other also loaded the role rules.
The adapter changed **which responses arrived** while keeping the target labels fixed.
We restored both paths before stopping the server.

| Change | a, b | Additional alert |
| --- | --- | --- |
| Original connections | 1, 0 | None |
| Use A twice | 1, 1 | Mismatch |
| Use B twice | 0, 0 | Mismatch |
| Remove only the role line from B’s response | 1, – | Unverified |
| Swap responses | 0, 1 | Reversed |
| Restore both paths | 1, 0 | None |
| Stop Valkey on A | –, – | Unverified |
| Restart the original A | 1, 0 | None |

With A stopped, both `up` values stayed at 1 and both `duet_healthy` values dropped to 0.
Both Prometheus servers also reported two `DuetReplicationDegraded` alerts.
Immediately after the stop and again after the alerts fired, B answered `ROLE` with `slave` and still held order 43.
After restarting the original A, we read 43 on both hosts and ran `valkeyduet verify`.

We ran 279 checks per host and polled the two Prometheus processes 278 times.
In the [observations](../examples/role-flags.json), `confirmed_utc` marks the second consecutive poll with the expected result.
We used no notification receiver. The experiment cannot establish that other orders survived or that application writes were fenced.

### What changed when we measured a vote?

We ran the first six rows again for each of two services. A kept the only vote throughout.
We changed the responses at the adapter and left the two servers running.
The alerts matched all six rows, including the clear after reconnecting the two targets.

| Server | What we checked on A and B before and after the six changes |
| --- | --- |
| etcd 3.7.4 | A local serializable read returned `received` for `/duet/orders/43`. `etcdduet verify` found one matching key in the prefix and the same cluster ID. |
| ClickHouse 26.8.61.11 | We inserted one row in `role_trial.orders` and synchronized B. Both local queries returned `received` for ID 43. `clickduet verify` found one matching row. |

We used [Duet Lab at `1fdcc25`](https://github.com/fjvbn2003/duet-lab/tree/1fdcc256b02d841dd969f83429944aaec9bb6d17)
for the collector and clients. In the two example rule files we changed just the `tool` labels on the targets and owner.
The [recordings](../examples/voting-roles.json) include image digests, client revisions, rule checksums and observation times.
A match on one test order says nothing about other rows. These trials did not change membership, move a writer or measure failover.
