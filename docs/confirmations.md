# What did B actually confirm?

[한국어](confirmations.ko.md) · [MariaDB alternatives](compare.md#mariaduet) · [Valkey alternatives](compare.md#valkeyduet) · [Source](../duet_lab/confirmations.py)

Each pair has two servers. We sent each test write once to A.
In MariaDB, **B acknowledged receipt before we could read the row**.
In Valkey, **we could read a value on B without an AOF confirmation from B**.
Decide which of these conditions your application needs before reporting success.

## Receipt and application in MariaDB 11.8.10

We created a disposable `mariaduet` GTID pair. For this test only, we
enabled [MariaDB semi-synchronous replication](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication)
from A to B. The default setup does not enable it. A used the
`AFTER_COMMIT` wait point with a two-second timeout. We checked
`sync_relay_log=1` and `read_only=ON` on B. After each write we read
`@@last_gtid` on the same session, waited for that position on B, then
checked each ID and payload.

| Step | New write | Semi-sync | Confirmed / unconfirmed commits so far | GTID wait on B | Rows read on B |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | ON | 1 / 0 | 0 | v1 |
| Pause only the SQL thread on B | v2 | ON | 2 / 0 | -1 | v1 |
| Resume application | None | ON | 2 / 0 | 0 | v1–v2 |
| Interrupt replication | v3 | OFF | 2 / 1 | -1 | v1–v2 |
| Keep the link down | v4 | OFF | 2 / 2 | -1 | v1–v2 |
| Restore the link | None | ON | 2 / 2 | 0 | v1–v4 |
| New request | v5 | ON | 3 / 2 | 0 | v1–v5 |

The counts are A's [Rpl_semi_sync_master_yes_tx and no_tx](https://mariadb.com/docs/server/ha-and-performance/optimization-and-tuning/system-variables/semisynchronous-replication-plugin-status-variables).
Global counters cannot establish the outcome of one request on a busy
server. [MASTER_GTID_WAIT](https://mariadb.com/docs/server/reference/sql-functions/secondary-functions/miscellaneous-functions/master_gtid_wait)
returns 0 when the requested position is reached and -1 on timeout. We
limited that check to 250 ms while replay or replication was paused.
The separate two-second timeout governs how long A waits for receipt.

B's IO thread could write to the relay log while its SQL thread was
stopped. So A received confirmation for v2 while B still returned only
v1. After we resumed replay and cut the network, A switched to asynchronous
replication while waiting for v3. It accepted v4 faster. Both rows were
still absent on B. They arrived after reconnection without a retry.

## Replication and append-only file sync in Valkey 9.2.2

We ran `SET`, `WAIT` and `WAITAOF` sequentially on one connection. The first
pair had AOF enabled with `appendfsync everysec` on both nodes. For the last
row we started a new pair with B using only RDB snapshots.

| Setup | SET | Replicas confirmed by WAIT | WAITAOF counts A / B | Immediate read of that key on B |
| --- | --- | --- | --- | --- |
| Both AOF | OK | 1 | 1 / 1 | v1 |
| Replication interrupted | OK | 0 | 1 / 0 | Absent |
| New write after recovery and a read of v2 | OK | 1 | 1 / 1 | v3 |
| Separate pair, B using RDB | OK | 1 | 1 / 0 | v1 |

We asked [WAIT](https://valkey.io/commands/wait/) for one replica, allowing
500 ms during the interruption and 5 seconds otherwise. [WAITAOF 1 1 5000](https://valkey.io/commands/waitaof/)
waits up to 5 seconds for AOF sync on the primary and one replica. If your
contract requires both, check both returned counts. With RDB only on B, we
could read the value there but B did not confirm AOF sync. We did not check
whether an RDB snapshot contained that value.

## Would requiring a replica stop every isolated write?

We used two Rocky Linux 9.8 VMs on separate hosts with rootless Podman 5.8.2 and a private WireGuard link. Both clients came from the [reviewed tar](../examples/duet-tools.sha256). See the [observations for all nine runs](../examples/valkey-recovery.json).

We set `--require-replica` on both nodes, wrote a baseline value, blocked replication and sent one new `SET … NX` at a time until five replies said `NOREPLICAS`. Each run started with a fresh pair. Times below start after the network rule was applied and include client and administration overhead.

| `--max-lag` | Successful writes before refusal, three runs | First refusal observed, ms |
| ---: | --- | --- |
| 1 s | 5, 2, 3 | 1171, 606, 772 |
| 2 s | 11, 16, 15 | 2269, 3244, 3175 |
| 10 s | 52, 52, 54 | 10608, 10431, 11219 |

While disconnected, only A held these successful writes. B refused writes. After reconnecting we compared every key and payload, including a final write. Both copies matched without retries. [Valkey checks recent replica contact](https://valkey.io/topics/replication/). The client rate and time since the last acknowledgement matter. These observations give no bound on losses or detection time.

### When the original writer also stops

In a separate run with the default write policy and AOF enabled on both nodes, we issued two batches of 64 unique requests. Each batch used one connection for all `SET … NX` commands followed by `WAIT 1 2300` and `WAITAOF 1 1 4700`. All 128 SETs returned OK. The first batch reported `1` and `[1,1]`. The second, with replication blocked, reported `0` and `[1,0]`.

We stopped the A container with SIGKILL, blocked application traffic and preserved both volumes and configurations. A refused a normal start while unable to confirm B. An operator examined a **copy** of A's data on the same VM with `up --for-rejoin --network none`. It exposed no port. We never issued `rejoin --yes` or promoted B.

| What we could inspect | If SET OK counted as success | If both copies needed an AOF confirmation |
| --- | --- | --- |
| B only | 64 of 128 missing | 64 confirmed, 64 uncertain and absent on B |
| Isolated A copy and B | 64 missing on B | 64 uncertain, present on A alone |
| After checking the data and restarting the original A with the link restored | All 128 matched | All 64 uncertain requests present on both |

The last comparison still returned **1** when we supplied the [uncertain journal](attempts.md). Reading a value later does not establish what the customer was told. Reconcile the original business outcome before allowing retries. This was process termination with preserved storage. It cannot establish behavior after power loss or destruction of the only current disk.

## Where observations varied

| Recording | First and second MariaDB writes after interruption | Valkey lag on the first healthy sample after reconnection | Read of v2 on B immediately afterwards |
| --- | --- | --- | --- |
| [macOS · Docker](../examples/confirmations.json) | 2,119 / 90 ms | 148 bytes | Absent |
| [Ubuntu · Docker](../examples/confirmations.linux.json) | 2,080 / 122 ms | 148 bytes | Absent |
| [Two Rocky Linux guests on separate hosts · rootless Podman](../examples/confirmations.guests.json) | 2,258 / 423 ms | 148 bytes | v2 |

These are single observations. The write timings include client startup,
the GTID query and, for the VMs, an SSH round trip. They cannot establish
latency objectives or rank throughput. The default Valkey health check has
no maximum lag. The probe and the key read happen at different instants.
B eventually held v2 in all three runs. Check each request even if you
configure a [lag limit](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/docs/operations.md).

## Try it

```sh
# Check all three recordings without servers or networking.
python3 -m duet_lab.confirmations

# Start and remove three local Docker pairs, one pair at a time.
python3 -m duet_lab.confirmations --record new-confirmations.json
```

Use a local Docker socket and a new output file. The live drill fetches
the pinned clients and images. To use only a [verified tool bundle](bundle.md)
and preloaded images, append `--bundle-dir DIR --expect-sha256 SHA256`.
The VM run used the same operations on two hosts over WireGuard. The command
above reproduces the Docker setup only.

No test promoted a node, changed customer traffic or retried a write. We
did not test physical power loss, the storage device's durability or other
versions here. Track [unconfirmed attempts](attempts.md) and reconcile
the original requests before retrying. For an outage use the
[operator recovery guide](manual.md).
