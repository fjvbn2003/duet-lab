# Reproduce the experiment

[Duet Lab](../README.md) · [Replay the sample](https://fjvbn2003.github.io/duet-lab/) · [Source pins](../engines.lock.json)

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

The zero point is immediately before the first write. Each marker records
the instant when the probe and both reads met that phase's conditions.
Polling, startup of command-line clients, blocking timeouts and host load
all contribute. The final duration includes verification. These measurements
are unsuitable for ranking database performance or estimating your RTO.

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
to one report, the SQL file, a commit or a measured value blocks publication.
[Check one tool](deployment.md#check-the-record-behind-one-tool) in a locally extracted ZIP.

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
