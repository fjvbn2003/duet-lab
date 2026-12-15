# Can I recover a row deleted between two backups?

[한국어](sqlite.ko.md) · [Decision table](compare.md#sqliteduet) · [Test code](../duet_lab/sqlite_control.py) · [macOS](../examples/sqlite.json) · [Rocky Linux](../examples/sqlite.linux.json)

An operator wants order 2 back. They know that order 1 existed before
it and order 3 arrived in the transaction that deleted it. We used one
SQLite database in WAL mode and gave both tools the same changes.

| Step | Orders visible to the app | Action |
| --- | --- | --- |
| 1 | 1 | Wait for Litestream to replicate, then take a sqliteduet snapshot |
| 2 | 1, 2 | Wait for a new recovery point and record its Litestream transaction ID |
| 3 | 1, 3 | Delete 2 and insert 3 in one transaction. Wait for replication and take a second snapshot |

We stopped replication and moved the source directory away. Each restore
went into a new file. We checked SQLite integrity and read the order IDs
from **each restored file**, including both versions of the sqliteduet
backup. Both runs used Litestream 0.5.20 and the same pinned
[sqliteduet](https://github.com/fjvbn2003/sqliteduet/tree/bd1063e3334ea434763bd210501bb4c87934dc4a).
The client libraries were SQLite 3.51.0 on macOS arm64 and 3.34.1 on
Rocky Linux amd64.

| What we restored | Orders returned | Did we recover order 2? |
| --- | --- | --- |
| First sqliteduet snapshot | 1 | No |
| Second sqliteduet snapshot | 1, 3 | No |
| Litestream at the recorded intermediate transaction ID | 1, 2 | Yes |
| Litestream at its latest point | 1, 3 | No |

## Choosing a recovery point

- Use [Litestream](https://litestream.io/how-it-works/) for a continuously
  updated history. Keep the required range of changes and rehearse a
  [restore to a chosen transaction ID](https://litestream.io/reference/restore/).
  The experiment deliberately waited for each change to reach the
  [local replica](https://litestream.io/guides/file/). Rapid changes can
  share a recovery point. We did not test a lost disk, a remote store,
  retention expiry or a power failure.
- Use sqliteduet for a reviewed whole-file transfer with an explicit
  receiving step. We generated a fresh challenge for each backup, verified
  the signed receipt and used the saved digest on restore. Another
  snapshot before the deletion could have preserved order 2. The
  [challenge test](../examples/controls.json) checks whether the receiver
  detects a valid backup from a previous request. A valid backup can
  still lack the data you need.
- In this example, rolling back the live database to step 2 would also
  remove order 3. Inspect a separate restore first. Reconcile the missing
  order with the application owner and check related records before
  writing to the live service.

## Reproduce

Use Python 3.9+ and a trusted local
[Litestream binary](https://github.com/benbjohnson/litestream/releases/tag/v0.5.20).
The test works in a disposable directory on one machine, without Docker.
It makes no change to your databases. The `--fetch` option retrieves
the pinned sqliteduet script, checks its SHA-256 and runs it. Review it
before use. Replace the Litestream path with the path on your machine.

```sh
./duet-lab compare-sqlite --litestream /path/to/litestream \
  --fetch --json sqlite-observed.json
```

For offline use, replace `--fetch` with `--checkouts DIR` and put the
pinned script at `DIR/sqliteduet/bin/sqliteduet`. Use a fresh output
path each time. The experiment restores from the local archive with a
known ID. It does not time a production recovery or route client traffic.
