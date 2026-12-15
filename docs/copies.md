# How can six verified copies be missing six writes?

[한국어](copies.ko.md) · [Explore the four stages](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&view=standby&lang=en#copies) · [Recording](../examples/approved-copies.json) · [B-only command](standby.md#check-one-signed-item-on-b)

**The writes happened after the approved copy.** On two VMs, we copied data from A to B with six tools, reviewed the copies and signed a checkpoint. Each service then accepted one more write on A. We stopped A before copying those six writes.

| Stage | Checks on B | Requests read on A | Requests read on B | Decision |
| --- | --- | --- | --- | --- |
| A stopped | 6 original items matched | Unknown | 6/12 | Hold traffic. Six confirmed writes were missing. |
| A restarted in isolation | 6 original items matched | 12/12 | 6/12 | Preserve the six writes only A had. |
| New plans reviewed and copied | 6 new items matched | 12/12 | 12/12 | Check the selected revision. Two earlier copies also passed. |
| Four network services restarted on B | 6 new items matched | 12/12 | 12/12 | Zero missing, changed or extra entries on either side. |

We **sampled 12 operations**, one before and one after each copy. This sample measures neither the total number of documents nor a production loss rate. The services used independent operations without a distributed transaction. Application traffic stayed closed throughout the drill. Neither node was promoted.

## Reproduce the result

Run these commands from the repository root. The first checks the timestamps, observations and receipt counts in the public recording offline. It has no access to the original services or private signature files. The second starts a **new exercise** using only Git and SQLite. Use Python 3.9+, Git 2.39+ and OpenSSH with file signing on macOS or Linux. This exercise runs without Docker.

```sh
python3 -m duet_lab.copies
python3 -m duet_lab.copies --fetch
```

`--fetch` verifies the hashes of the two pinned clients and runs them in a temporary directory. To work offline, unpack a [verified bundle](bundle.md) in advance and supply the approved archive digest from independent records.

```sh
python3 -m duet_lab.copies --bundle-dir "$TOOLS" --expect-sha256 "$BUNDLE_SHA256"
```

The exercise copies Git `main` and SQLite order 42, signs the checkpoint, then adds a `release` branch and order 43 to A. It signs the four application receipts separately, removes the signing key and takes the source paths offline. Both `audit-standby` calls succeed. `audit-window --survivor b` exits 1 with two of four records missing. The **exercise** exits 0 only if it also detects an unexpected tag on B, a wrong authentication key and a revoked signer. See the [operator guide](standby.md) for the individual exit codes.

## What happened on separate physical hosts

Two KubeVirt guests ran Rocky Linux 9.8 with SELinux enforcing and rootless Podman 5.8.2 on different workers. Four network services used TLS 1.3 with test certificates over a dedicated WireGuard link. VM disks held the data. A separate review host handled receipts and signatures without hosting a service replica or voter.

1. We chose the expected endpoints and scopes independently. We transferred a full Git bundle to build B and used a fresh challenge from B to receive the SQLite snapshot. Each tool rejected a revoked signer. All four network checks stopped without the trusted CA.
2. We stopped A and confirmed that its VM instance and launcher pod were gone. We checked each copy and read the sampled operations on B while A stayed offline. [Comparing B alone with the signed application ledger](../monitoring/window.md) found six exceptions. This was a controlled VM shutdown. Sudden power loss and disk failure remain separate tests.
3. We rebooted A with its original disk, confirmed the services had stayed down, then started them manually in isolation. We compared the sampled IDs and hashes from both nodes with the independent receipts. The five previous plan approvals and SQLite's previous challenge could not authorize an update.
4. We reviewed the differences and approved the new copies. After reconciling both sides we restarted CouchDB, NATS, RustFS and the OCI registry on B and repeated the checks.

| Tool | Sample before and after the copy | First and recovered copies on B |
| --- | --- | --- |
| Git | Tags `v1` and `v2` | 3 refs grew to 4. Both tags pointed at the same commit. |
| SQLite | Orders 1000 and 1001 | We received the second snapshot under a fresh name. Both files were 16,384 bytes and passed against their respective records. |
| CouchDB | Documents `shipped` and `after` | 2 documents grew to 3, retaining one attachment. |
| NATS | Sequences 1 and 4 | 3 messages grew to 4. Only the final message needed replay. |
| S3 | `orders/42` and `orders/43` | 3 objects grew to 4 within `orders/`. Other keys were outside the check. |
| OCI | Two image root digests | Each image had 3 manifests and 3 blobs totaling 11,829 bytes. The original digest still passed after the tag moved. |

## During an incident

`audit-standby` checks a single approved input against its data on B. `audit-window` compares independently retained confirmations and uncertain attempts with actual reads. Neither fences the writer or authorizes recovery. Check all required scopes and account for writes after the checkpoint. Hold traffic if any request remains unexplained. If A's disk is gone, B alone cannot reconstruct missing payloads. Maintain independent backups, application replay procedures and a [manual recovery plan](manual.md).
