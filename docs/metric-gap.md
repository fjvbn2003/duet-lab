# Both targets are up. Where did the replication status go?

[한국어](metric-gap.ko.md) · [Rules](../monitoring/rules.yml) · [Inputs and expected alerts](../monitoring/rules.test.yml) · [Recording](../examples/metric-gap.json)

Both targets show `up=1`. Both samples are seconds old. On A, `duet_healthy` is missing. On B, `duet_healthy=0` but `duet_collector_success` is missing. **Neither sample tells you whether replication passed.** Leave missing values blank.

![A lost the health flag and B lost the collector result. Both raised an alert. After the filter was removed, only B reported degraded replication.](metric-gap.en.svg)

## On call

1. Match `job`, `instance`, `tool` and `pair`. Aggregating the two nodes can hide a missing value on A behind a valid reading from B.
2. Compare the collector file, the metrics exposed by node_exporter and the values stored by Prometheus. Find the first point where the three gauges differ. Check `node_textfile_scrape_error`, file permissions and any filters or label changes in `metric_relabel_configs`.
3. Once all three gauges return, **read the next result from each node separately**. If `duet_healthy=0` persists, compare `duet_fault`, replication positions and acknowledged requests. Hold the cutover until [the previous writer is isolated and an operator approves recovery](manual.md).

This query shows all three gauges for the example pair. Inspect the raw values before any dashboard transformations or defaults.

```promql
{job="duet-nodes",tool="valkeyduet",pair="west",
 __name__=~"duet_sample_timestamp_seconds|duet_collector_success|duet_healthy"}
```

| Collector success | Health | What to investigate |
| --- | --- | --- |
| Missing or outside {0, 1} | Any | `DuetSampleIncomplete`. Find the collector result. |
| 0 | Any | `DuetCollectorFailed`. Check the command and permissions. |
| 1 | Missing or outside {0, 1} | `DuetSampleIncomplete`. Trace the health gauge through the scrape. |
| 1 | 0 | `DuetReplicationDegraded`. At least one configured check failed. |
| 1 | 1 | Configured checks passed. Reconcile client acknowledgements separately. |

The table applies to current replication probes. `DuetSampleStale` covers samples older than 180 seconds. `DuetClockSkew` covers clocks over 60 seconds ahead. The new rule catches `NaN` timestamps. Keep an [independent inventory of both targets](../monitoring/README.md#watch-both-exporters-independently) for the case where the entire timestamp series disappears.

`tool="duet-lab"` [checks a signed window of client receipts](../monitoring/window.md). It publishes collector success and has no `duet_healthy` flag. The current `DuetWindowAuditIncomplete` rule checks fresh successes for a missing or invalid count or expiration even without inventory.

## What we observed

Two Prometheus 3.5.0 processes on one machine scraped the same two **synthetic** endpoints every two seconds. One loaded the [previous rules](https://github.com/fjvbn2003/duet-lab/blob/00dd7cc05d55ce2cf689e717556b234d67bf1194/monitoring/rules.yml). The other loaded the new rules. Both used `pair.example.yml`. The drill involved no live database, customer traffic or external receiver.

- Both endpoints started healthy. We simulated degraded replication on both, then used a metric filter to drop A’s health and B’s collector result. Both inventories and timestamps remained visible. The previous rules stayed quiet. The new rule fired for A and B after about 157 seconds.
- We removed the filter and restored health only on A. The new alert cleared at the next evaluation. B’s health was still 0. About 179 seconds after removing the filter, both rule sets reported degraded replication on B.

These rules run once a minute. The [condition must persist for two minutes after the first matching evaluation](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/). The times above run from the start of each configuration change to the first observation of `firing` in the API. They do not measure delivery time or establish an upper bound.

## Test without a service

Start at the repository root with `promtool` installed. RC2 predates this alert. Take the [rules and their tests](../monitoring/README.md#load-the-rules) from the same commit.

```sh
cd monitoring
promtool check rules rules.yml pair.example.yml
promtool test rules rules.test.yml
```

Look for `SUCCESS` from both commands. In one test A loses its health flag and then its collector result. The rule [matches the full label set](https://prometheus.io/docs/prometheus/latest/querying/operators/#logicalset-binary-operators). The missing field changes while A’s alert timer keeps running. Replace the example hostnames and ports before using the inventory at your site.
