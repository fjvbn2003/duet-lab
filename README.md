# Duet Lab

[한국어](README.ko.md) · [Interactive replay](https://fjvbn2003.github.io/duet-lab/) · [CI](https://github.com/fjvbn2003/duet-lab/actions/workflows/ci.yml) · [Contribute](CONTRIBUTING.md)

**If a client gets an OK from A and immediately reads B, can it see the old value?**

Run the same two-node experiment on six engines. Watch A acknowledge a write
while B still reads the previous value. Restore the link and verify the data.
Each step includes the actual health probe, the values read on each side
and the elapsed time. No account or install is needed to [open the demo](https://fjvbn2003.github.io/duet-lab/).

[![Two local Valkey nodes during a partition. A serves v2 and B serves v1. Open the replay to switch engines and step through the experiment.](examples/preview.png)](https://fjvbn2003.github.io/duet-lab/)

## Try it offline

Download this repository, open [docs/index.html](docs/index.html) locally,
or render the [recording](examples/results.json) yourself. The page is one
file. It works offline, has no analytics and switches between English and Korean.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
./duet-lab replay --report report.html
```

## Run your own drill

Use a disposable Linux or macOS development host with Python 3.9+, Bash,
OpenSSL and a local Docker Engine via a Unix socket. No pip packages.
The first run downloads pinned images and hash-checked source files.

```sh
./duet-lab run valkey --json run.json --report valkey.html
./duet-lab run all --json all.json --report six.html
```

The lab creates separate networks, volumes and random container names.
It disconnects only the test replication link. It leaves the operator in
charge of write ownership throughout. Inspect [the exact inputs](engines.lock.json)
before executing. Use a fresh output name, or opt into replacement with `--replace`.

| Try `./duet-lab run …` | What B reads during a partition | Deployment tool and two-VM evidence |
| --- | --- | --- |
| `valkey` | A replica GET can lag the primary | [valkeyduet](https://github.com/fjvbn2003/valkeyduet) · [trial](https://github.com/fjvbn2003/valkeyduet/blob/main/test/results/operations.md) |
| `postgres` | A local row can precede logical apply | [pgduet](https://github.com/fjvbn2003/pgduet) · [trial](https://github.com/fjvbn2003/pgduet/blob/main/test/results/operations.md) |
| `mariadb` | A local InnoDB query can miss a binlog update | [mariaduet](https://github.com/fjvbn2003/mariaduet) · [trial](https://github.com/fjvbn2003/mariaduet/blob/main/test/results/operations.md) |
| `seaweedfs` | The second filer can serve the older file | [weedduet](https://github.com/fjvbn2003/weedduet) · [trial](https://github.com/fjvbn2003/weedduet/blob/main/test/results/operations.md) |
| `clickhouse` | A local SELECT can miss a replicated part | [clickduet](https://github.com/fjvbn2003/clickduet) · [trial](https://github.com/fjvbn2003/clickduet/blob/main/test/results/operations.md) |
| `etcd` | A serializable learner read can be stale | [etcdduet](https://github.com/fjvbn2003/etcdduet) · [trial](https://github.com/fjvbn2003/etcdduet/blob/main/test/results/operations.md) |

## Use the checks on an existing pair

`collect` runs a read-only Duet check and atomically publishes a Prometheus
textfile. It reports a failed collector separately from a degraded pair.
See the [collector and five tested alerts](monitoring/README.md) for examples.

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

## Back up a different workload

[sqliteduet](https://github.com/fjvbn2003/sqliteduet) streams a live SQLite
backup to a second host. [Collect receipt age and image checks](monitoring/README.md#snapshot-checks)
on the standby. Snapshot checks and live replication trials answer different
questions. A fresh snapshot can still predate a client acknowledgement.
