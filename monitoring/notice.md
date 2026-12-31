# Mismatch cleared, but B has no reading

[한국어](notice.ko.md) · [Compare four messages](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Role-notices) · [Optional rule](notice.example.yml) · [Two-VM log](../examples/notice-valkey.json)

`DuetPairRoleMismatch` just sent `resolved`. The targets stopped reporting identical flags.
Perhaps the flags now differ. Perhaps one vanished and the comparison stopped.

**Hold the switch.** Trace each scrape address to the host that answered. Connect to A and B separately over a management path.
If both could accept writes, fence writes using your approved procedure. Include retries and direct connections.
[Check the roles and the last requests on both hosts](roles.md).

[![Review remained open for the 118.8 seconds between Mismatch closing and Unverified firing.](../docs/notice.en.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Role-notices)

## Four messages from the same incident

These are selected messages from the `with_review` run with [simulated inputs](../examples/role-notices.json).
A was the intended primary. Lowercase a and b identify scrape targets. A zero means replica. A dash means no usable flag.

| Received (UTC) | a / b | Message | What to check |
| --- | --- | --- | --- |
| 16:42:23.5 | 1 / – | `Mismatch` resolved | Both targets answered, but b had no role flag. |
| 16:44:22.3 | 1 / – | `Unverified` firing | Look at b’s collection result and last completion time. |
| 16:46:22.3 | 0 / 1 | `Reversed` firing | The flags changed places. Compare the targets to the approved inventory. |
| 16:48:33.0 | 1 / 0 | `Review` resolved | The flags are back in place. Check the data and write paths separately. |

The table omits the `DuetPairRole` prefix and rounds receipt times to tenths of a second.
The first two messages arrived 118.799 seconds apart. The existing `DuetPairRoleReview` kept the same start time throughout.
In a separate run with only the diagnostic rules (`diagnostics`), those two messages arrived 119.957 seconds apart.
We changed the inputs at different times in each run. These intervals cannot establish a speedup or a recovery time.

## What happened when we stopped A

We ran Valkey 9.2.2 on two disposable KubeVirt VMs with [this build](https://github.com/fjvbn2003/duet-lab/commit/0bd45ce46da08d99a8799f6ae7a48fc715bdcc8c).
Each VM ran `collect` and node_exporter 1.13.1. A test adapter passed their readings to Prometheus.

1. We wrote order 43 on A and read `received` from both hosts. Targets a and b reported 1 and 0.
2. We fed A’s response to both targets. Both reported 1. We waited for Mismatch and Review to fire.
   A direct query to B still identified it as a replica.
3. We stopped only Valkey on A and reconnected each target to its own VM.
   Both targets still had `up=1`. Neither provided a usable flag.
   Unverified arrived **119.835 seconds after** Mismatch resolved, followed by `DuetReplicationDegraded` for both targets.
   We read the same order on B just after the stop and again just before the restart.
4. We restarted A. The flags returned to 1 and 0, then the same Review resolved. B was still a replica.
   We read the order on both hosts and checked that `verify` reported `IDENTICAL`.

In the [two-VM log](../examples/notice-valkey.json), `observations` are end-of-step readings.
`deliveries` records individual alerts. A single webhook can carry alerts for two targets.
`notified_at` is when the receiver got each message. An alert can start earlier.
We sent no notifications to an on-call service or external endpoint.

## Try it on an isolated server

The example is optional and was added after RC2. Start with the [two-host role checks](roles.md).
The rules also accept the etcd and ClickHouse flags described there. We tested delivery with Valkey only.

1. From `monitoring`, run the checks on the unedited examples.

   ```sh
   promtool check rules rules.yml pair.example.yml roles.example.yml notice.example.yml
   promtool test rules rules.test.yml
   ```

2. Configure [both targets](pair.example.yml) and [the host expected to report 1](roles.example.yml).
   In a copy of [notice.example.yml](notice.example.yml) fill in the exact `job`, `pair`, `tool` and `instance`
   inside `absent` from an **independently approved inventory**. Include the port.
   Choosing the owner from the current readings can hide a swapped mapping.
   Load the recording rule once. Repeat the alert block with all four exact matchers once per pair.
3. Include each of the four files once in `rule_files` on a test Prometheus server.
   Run `promtool check config prometheus.yml` and apply the configuration.
   After all groups have evaluated, a healthy example should return one row with value 1 for the first query and no rows for the second.

   ```promql
   duet:pair_role_aligned{job="duet-nodes",pair="west",tool="valkeyduet",instance="duet-a.example:9100"}
   ```

   ```promql
   ALERTS{alertname="DuetPairRoleReview",job="duet-nodes",pair="west",tool="valkeyduet"}
   ```

4. Check both firing and resolved messages at a test receiver. We used Prometheus 3.5.0 with 2-second scrapes and 1-minute evaluations.
   In Alertmanager 0.35.1 we set `group_by` to `[alertname, job, tool, pair]`, `group_wait` to 1 second,
   `group_interval` to 2 seconds and `repeat_interval` to 1 hour. We enabled `send_resolved` on a loopback webhook.
   Inspect each alert’s `status` and labels. Keep incidents for other alert names open.
5. To back out, restore the prior settings for just the rules and test route you added.
   Check and reload the configuration. Confirm the original targets and diagnostic rules remain.

## When this can still go quiet

- `duet:pair_role_aligned` requires two comparable flags with a single 1 on the designated host.
  The rule ignores comparisons older than 90 seconds.
  [`absent`](https://prometheus.io/docs/prometheus/latest/querying/functions/#absent) returns a sample when that exact series is missing.
  The four matchers survive even if the owner record disappears.
- The condition must persist through [`for: 2m`](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
  A short incident can pass without a Review notification. Rule groups run at different offsets.
  Collection, evaluation and [delivery](https://prometheus.io/docs/alerting/latest/configuration/#webhook_config) can all lag.
- If this file is missing, Prometheus stops or the receiver fails, nothing may arrive.
  Check rule evaluation failures and test deliveries independently. Startup and label changes can also trigger a temporary alert.
- Matching flags cannot prove every write was replicated. Keep promotion, DNS changes and write resumption under operator control.
  Check fencing and data before deciding how to recover.
