# Can B be checked when A is offline?

[한국어](standby.ko.md) · [Explore the drills](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&view=standby) · [Back to Duet Lab](../README.md)

**Keep the expected state somewhere an outage cannot rewrite it.** With
two service nodes, a successful local read only tells you what B has.
Compare it with a record reviewed while both sides were available.

| What you need | How to obtain it |
| --- | --- |
| A recovery point | An approved, applied and checked copy, plus the last reconciled client operation or offset |
| Evidence that survived the outage | The expected hash, endpoint, scope, software version, time and recovery window stored independently |
| A safe place to inspect the data | A quiescent B, isolated from application writes, consumers and maintenance |
| Permission to resume service | Independent confirmation that A cannot write, gap analysis and explicit operator approval |

Use one of the six v0.2 tools below. Each can check its copy without Duet Lab.
The optional [signed record](#signed-record) keeps several expected hashes
together. Neither path switches clients or promotes a node.

## Before a failure

1. Review `plan --json` on a trusted operator host and store it privately.
   Plans can include object names, ref names and internal URLs. For SQLite,
   verify the challenged snapshot and retain its original receipt instead.
2. Use `approval` only for that plan's `apply`. After copying, run the relevant
   B-only check below against `standby_sha256`. For SQLite use the reviewed
   snapshot `sha256`. Keep prior records until the new recovery point passes.
3. Record the independent client watermark and the trusted time of the copy.
   Make a separate historical backup. Practice restoring it with A unavailable.

## Signed record

A record can also cover the JSON output of `seal --source client --json`
and an independent weedduet directory reference. See [sign a closed
window](signed-window.md) for the correct selection names and checks.

This optional workflow uses Python 3.9+ and [OpenSSH file signatures](https://man.openbsd.org/ssh-keygen#ALLOWED_SIGNERS).
Try `python3 -m unittest discover -s tests -p test_checkpoint.py -v` for an offline
exercise with a disposable key. The examples below assume a private directory,
trusted binaries on `PATH` and a Duet Lab checkout. Substitute your own
window, labels, policy and paths.

Build the record on the review host. Each `--item` pairs a non-sensitive label
with one **reviewed** plan or schema 2 SQLite receipt. Inspect the copy and
source material first. The builder checks input shape and extracts digests.
It has no database credentials, receipt keys or knowledge of whether a copy ran.

```sh
umask 077
./duet-lab checkpoint build --pair shop --window batch-9 \
  --item repo repo.plan.json --item orders B.db.duet.json \
  --out recovery.json
cat recovery.json
```

Match every label and tool, `expect_sha256`, `input_sha256` (exact original
file bytes), pair and window to the reviewed material. The output omits
URLs, ref names, approval values, SQLite challenge and HMAC. A record can
hold 1–64 items, each from a regular file up to 16 MiB. Unique labels can
contain ASCII letters, digits, periods, underscores, colons and hyphens.
Start each with a letter or digit and stay within 64 characters.

Only after review, sign the file using a dedicated operator key. Protect the
private key separately. The tool never needs it. This creates `recovery.json.sig`.

```sh
ssh-keygen -Y sign -f "$REVIEW_KEY" \
  -n duet-checkpoint@fjvbn2003.github.io recovery.json
```

Provision a trusted allowed-signers file separately on the recovery host.
One line can contain `reviewer namespaces="duet-checkpoint@fjvbn2003.github.io"`
followed by a space and the operator's verified OpenSSH public key.
Keep this trust policy outside the backup. Use `--revoked-keys FILE` for
a current revocation list or KRL. Transfer the JSON and detached signature.
Keep an independent record of the accepted window and the exact items required.

On the recovery host, check the signature **and** identity, pair, window,
age and required items. Use a reliable clock. The example permits one hour
from record creation. This does not measure snapshot freshness. Never accept
a window, key list or age limit supplied by suspect data.

```bash
set -euo pipefail
review=(./duet-lab checkpoint verify recovery.json
  --allowed-signers "$TRUSTED_SIGNERS" --identity reviewer
  --pair shop --window batch-9 --max-age-seconds 3600)
"${review[@]}" --json
REPO_SHA256=$("${review[@]}" --select repo gitduet)
ORDERS_SHA256=$("${review[@]}" --select orders sqliteduet --input B.db.duet.json)
```

`--select` emits a single lowercase hash after successful verification.
Optional `--input` checks the exact bytes and recomputes the extracted
value. Require exit 0. A valid signature can still cover an old or incomplete
backup. Verify all expected items and all required scopes against B. The
record groups independent observations and cannot make them simultaneous.

## Check one signed item on B

`audit-standby` verifies the signature, the **exact original bytes** of one approved file and the client pinned by this Duet Lab revision. It runs the reviewed bytes from a private directory against the B you specify. It does not forward A credentials or use the signing key. After reading B it rechecks the signer, record age, input file and program.

Set `TOOLS` to the unpacked [verified bundle](bundle.md). Set `TRUSTED_SIGNERS` and `REVOKED` to independently distributed signer and revocation files. These two items match the `batch-9` example above. Supply your approved destinations, window, limits and required item names from a trusted host.

```bash
set -euo pipefail
check=(./duet-lab audit-standby --pair shop --window batch-9
  --record recovery.json --identity reviewer
  --allowed-signers "$TRUSTED_SIGNERS" --revoked-keys "$REVOKED"
  --max-age-seconds 3600 --deadline 300 --json)

"${check[@]}" --item repo --input repo.plan.json \
  --tool "$TOOLS/bin/gitduet" --target standby.git --expect-head refs/heads/main
"${check[@]}" --item orders --input B.db.duet.json \
  --tool "$TOOLS/bin/sqliteduet" --target B.db \
  --key-file "$RECEIPT_KEY" --challenge-file request.hex \
  --max-snapshot-age-seconds 300
```

For network checks, include each reviewed plan in the signed record under its own label. Pass the independent B URL as `--target`. It must match the plan exactly. Supply the tool's own `*_B_*` credentials with minimal read access to B.

| Tool | Target on B and additional arguments |
| --- | --- |
| `couchduet` | Include the database, as in `https://couch-b.example.org/orders`. |
| `natsduet` | Include the stream, as in `tls://stream-b.example.org:4222/ORDERS`. Add `--tls-first` only when the server negotiates TLS before INFO. |
| `s3duet` | Use `https://store-b.example.org/safe-copy` with the reviewed `--prefix '2026/12/'`. Explicitly pass `--prefix ''` for the entire bucket. |
| `ociduet` | In `https://registry-b.example.org/team/app@sha256:…` supply all 64 digest characters. Tags are rejected. |

For a private CA, set `--ca-file`. Reserve `--allow-loopback-plaintext` for local fixtures on a literal loopback IP. Network scans accept `--max-items` and all but Git accept `--max-bytes`. `--deadline` is the command budget in seconds. Use external supervision for stuck filesystem calls. Process arguments may expose target names, digests and SQLite challenges. Keep passwords and tokens out of URLs.

| Exit | Interpretation |
| --- | --- |
| 0 | `verified=true` for one item at its reviewed point. The other `other_items` entries were skipped. |
| 1 | The client produced a structured mismatch. Check the contents or expected default branch. |
| 2 | No reliable check. Inspect trust, age, scope, keys and read errors. This includes some missing OCI objects and SQLite verification failures. |

Hold traffic for any nonzero or absent result. Even after all required items pass, reconcile the [signed application window](../monitoring/window.md) separately. In a [two-VM drill](copies.md) all six copies matched while six later writes were missing.

## Run the appropriate check

Use the tool's own B credentials and transport settings. Examples use Bash.
Set each variable from its own independently reviewed item. For `audit --json`
require exit 0 and `verified` equal to `true`. An operational failure can
leave no JSON. An unexpected, missing or unreadable result stops recovery.

### gitduet

```sh
gitduet audit standby.git --expect-sha256 "$REPO_SHA256" \
  --expect-head refs/heads/main --json
```

[Git](https://github.com/fjvbn2003/gitduet) checks objects and every reviewed
branch and tag, including retained refs. The optional HEAD check protects
the local default branch. Recover LFS, submodule repositories and host settings
separately. The drill removed the bundles and detected one missing branch.

### sqliteduet

```bash
set -euo pipefail
policy=(--pair shop --key-file "$RECEIPT_KEY" --challenge "$(cat request.hex)"
        --expect-application-id 993 --expect-user-version 27 --max-age-seconds 300)
sqliteduet verify B.db "${policy[@]}" --expect-sha256 "$ORDERS_SHA256" >/dev/null
sqliteduet restore B.db "${policy[@]}" --expect-sha256 "$ORDERS_SHA256" --out candidate.db >/dev/null
```

[SQLite](https://github.com/fjvbn2003/sqliteduet) needs its original
`B.db.duet.json`, separate receipt key and B's independently retained
one-time request value. Verify first. Restore only into a new isolated file.
Set a deliberate age limit based on snapshot start. The two-guest trial
restored 1,524 of 2,007 rows present at writer stop. Account for later commits.

### couchduet

```sh
couchduet audit https://couch-b.example.org/orders \
  --expect-sha256 "$DOCS_SHA256" --json
```

[CouchDB](https://github.com/fjvbn2003/couchduet) binds the database URL,
server UUID, purge sequence, leaf revisions, live documents, attachments
and existing B tombstones. The drill rejected an altered revision and a
new deletion marker. Review conflicts and source deletions separately.

### natsduet

```sh
natsduet audit tls://standby.example.org:4222/ORDERS \
  --expect-sha256 "$STREAM_SHA256" --json
```

[NATS JetStream](https://github.com/fjvbn2003/natsduet) checks stream identity,
configuration, sequences, subjects, user headers and payloads. An extra event
and a gap both failed. Keep subscribers isolated. Reconcile delivery and
application side effects before replay.

### s3duet

```sh
s3duet audit https://store-b.example.org/safe-copy --prefix '2026/12/' \
  --expect-sha256 "$OBJECTS_SHA256" --json
```

[S3](https://github.com/fjvbn2003/s3duet) reads every selected body and
checks the target URL, key list, retained objects and selected headers.
Use the exact original prefix. An edited header and a missing empty object
each failed. Budget for full reads. Check version history and ACLs separately.

### ociduet

```sh
repo=https://registry-b.example.org/recovery/app
ociduet audit "$repo" --expect-sha256 "$IMAGE_SHA256" --json
ociduet export "$repo" --expect-sha256 "$IMAGE_SHA256" --out release.oci.tar --json
```

[OCI](https://github.com/fjvbn2003/ociduet) reads the graph under the pinned
root. Export is optional and needs OCI media types throughout. Save the
archive hash separately. The drill checked all six original objects after
stopping A. Verify release signatures and registry retention independently.

## Stop conditions

If any check fails, preserve both histories and the old recovery record.
Never adopt a new hash from the suspect copy. Investigate offline, restore
a known backup and [compare client receipts](reconciliation.md). Keep
writes disabled until the previous writer is independently isolated and
an operator accepts the reconciliation. A successful check alone cannot
prove that an acknowledged write made it to B.
