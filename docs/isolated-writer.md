# The writer stopped after 12 successful requests. B had two.

[한국어](isolated-writer.ko.md) · [Recorded observations](../examples/isolated-writer.json) · [Try a handover](https://fjvbn2003.github.io/duet-lab/manual.html?engine=seaweedfs) · [Compare alternatives](compare.md)

**Keep writes closed.** In a controlled network partition we deliberately
acknowledged ten more requests on A before stopping it. B answered queries.
Opening it at that point would have exposed a history missing ten successes.
We recovered A's disk, accounted for every acknowledgement, then manually
gave B the only application write permission.

## Recheck it on a laptop

Run these commands from this checkout on Linux or macOS. Python 3.9+ is enough.

```sh
python3 -m duet_lab.incident
python3 -m duet_lab.incident --json
```

| Engine | Client successes | B with A off | Missing on B | Both closed, A / B | One new write on B, A / B |
| --- | ---: | ---: | ---: | ---: | ---: |
| PostgreSQL | 12 | 2 | 10 | 12 / 12 | 13 / 13 |
| MariaDB | 12 | 2 | 10 | 12 / 12 | 13 / 13 |
| SeaweedFS | 12 | 2 | 10 | 12 / 12 | 13 / 13 |

Each synthetic operation has an ID such as `tx-00000003` and a body such
as `v3`. The client wrote the ID and the SHA-256 of the body to an external
log after each success and flushed it to disk. For every read we exported
the same fields from the actual stored values in byte order. No production
data was used.

The [offline replay](../duet_lab/incident.py) rebuilds these exports and
compares their hashes with the observations. It uses new temporary keys to
seal the data and pin the client ledger. It calls [the reconciliation code](reconciliation.md)
once for B and twice for the pair per engine, checks the recorded exit codes,
recomputes the two reference trees and checks the collector results. This
checks internal consistency of the published fixture. It cannot authenticate
the original infrastructure or prove that another deployment will recover.
The original keys, addresses, hosts and signed ledgers stay out of the recording.

## What happened on the two machines

On 15 December 2026 two KubeVirt guests ran on separate workers with
Rocky Linux 9.8, enforcing SELinux, rootless Podman 5.8.2 and WireGuard.
The three pairs shared the two guests. No supervisor restarted a service.
The external client recorded responses and never voted or took over.
See the [reviewed tool and image versions](../engines.lock.json). This
was a separate experiment from the [permission exercise](manual.md)
where both servers remained manageable.

| UTC | Observation | Decision |
| --- | --- | --- |
| 06:44:34 | Two requests on A, two matching records on B. B denied application writes. | Interrupt only the replication path. |
| 06:44:57 | A acknowledged requests 3–12. A had 12 records and B had 2. | Close and seal the client window. |
| 06:45:14–28 | We killed four containers on A, halted its guest and checked that its VM instance and launcher pod were absent. | Keep B closed and check the fence again. |
| 06:45:44 | All three `inspect-survivor` calls returned 1. B rejected writes. A remained unobserved. | Preserve both histories. Do not write to B. |
| 06:46:12–52 | A came back on its original disk, with a new boot ID and no running containers. The partition held. | Remove old write access and test actual application credentials before reconnection. |
| 06:55:51 | Both sides denied writes and held the same 12 IDs and body hashes as the client. | Review the closed interval before reopening. |
| 06:57:21 | After a separate operator decision, only B accepted request 13. A rejected writes. | Read all 13 back from both and compare a new sealed window. |

The original writer needed different treatment in each system.

- **[PostgreSQL](https://github.com/fjvbn2003/pgduet/blob/main/docs/operations.md)** retained the application's `INSERT` grant across restart. We revoked it in isolation and tested the denial on A and B. Reboot alone could have left two writers.
- **[MariaDB](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.md)** started with `read_only` enabled. We checked the global setting and tried to insert with the actual unprivileged account. Check every account that could bypass this policy.
- **[SeaweedFS](https://github.com/fjvbn2003/weedduet/blob/main/docs/s3.md)** started with a replacement read-only S3 identity. The old credentials received HTTP 403. We checked the bucket listing and fetched every body with signed requests. The two database pairs caught up. The objects required another step.

## Why the heartbeat did not clear the incident

At 06:48:07, 06:49:58 and 06:55:06 UTC, the age of the replicated marker
was 1, 0 and 1 seconds. Each `check` exited 0. Each full `verify --read-data
--summary` exited 1, showing 12 files on A, 2 on B and 10 paths on A only.
The first and last samples were 419 seconds apart. These observations do
not identify the underlying cause or establish a maximum delay.

1. With application writes blocked we stopped both sync processes and saved separate copies. We rebuilt the reference from the independent client data, checked all 12 hashes and approved a 27-byte tree.
2. [Preview the exact missing paths](https://github.com/fjvbn2003/weedduet/blob/main/test/results/restore-missing.md). We confirmed that only requests 3–12 were absent, all from A to B. No conflict or intentional deletion was eligible.
3. After separate approval we rechecked the plan and applied it with a ten-path cap and a 54-byte budget for two complete trees. We copied 23 bytes. A second pass with a zero-path cap copied nothing. We read every S3 object again and restarted sync.
4. Before and after the handover we ran the [collector with a reviewed reference](../monitoring/README.md#verify-a-closed-seaweedfs-directory). The heartbeat was healthy in all four observations.

| Trees at check | Approved files | Collector exit | Result |
| --- | ---: | ---: | --- |
| 12 and 2 | 12 | 1 | `tree_different` with ten paths on A only |
| 12 and 12 | 12 | 0 | Both matched the approved tree |
| 13 and 13 | 12 | 1 | `read_budget` because 60 listed bytes exceeded 54 |
| 13 and 13 | 13 | 0 | Both matched the new, independently reviewed tree |

A missing key can represent a valid deletion. Treat any uncertainty as a
reason to pause. A read followed by a write is not an atomic lock. Keep
writers **and** replication jobs stopped during a reviewed repair. The
probe never copies data or grants permission.

## Where this drill ends

These ten missing writes were forced by the test. They are neither a loss
rate nor evidence of loss after the repair. Timings include operator review
and investigation. If A's disk is lost and no independent source can supply
the missing values, this procedure cannot recreate them from hashes.
Preserve the evidence and involve the owner of the affected data.
A two-node asynchronous deployment cannot promise that a client success
already exists on the other node. For workloads that require a second copy
at commit, review [the synchronous commit experiment](postgres.md).
