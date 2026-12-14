# Monitor an existing pair

[Duet Lab](../README.md) · [Alert rules](rules.yml) · [Test cases](rules.test.yml)

The collector invokes one installed Duet tool's `check --json` command.
It never runs the lab or changes the node roles. Use the same dedicated
account and environment that can run the read-only probe. Provide a trusted,
existing node_exporter textfile directory writable by that account and
readable by the exporter. Restrict all other write access to the directory.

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
failed collectors, old timestamps, missing files and clocks running ahead.
Add your own routing and escalation policy. Never connect these alerts to
a promotion or write-routing command.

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

## Respond

1. Check exporter reachability, sample time and collector success.
2. For replication faults, read `duet_fault` and confirm via the CLI on both sides.
3. Keep writes on hold if ownership is uncertain. Save both histories, verify
   fencing, compare data and get operator approval before recovery.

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
