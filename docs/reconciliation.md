# Did every acknowledged operation survive?

[한국어](reconciliation.ko.md) · [Run the example](../examples/acknowledgements.py) · [Lab](../README.md)

[Where is payment r-003?](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=en) Lay the customer’s receipts over the two restored ledgers.

![The customer has receipt r-003. Both servers lack the transaction, so the two empty rows compare equal.](receipts.en.svg)

A restored backup and its replica can agree while both are missing the same
payment. Compare **the client receipts, A and B** for one closed batch of
immutable events. The commands run offline using the Python standard
library. They never connect to a service, repair a record or assign a writer.

```sh
python3 examples/acknowledgements.py
```

The example creates synthetic inputs in a temporary directory, detects
three discrepancies and checks a separate clean batch. It prints these
exception rows so you can see how to interpret them.

| ID | Client | A | B | A and B |
| --- | --- | --- | --- | --- |
| r-003 | ack | missing | missing | equal |
| r-004 | ack | match | changed | different |
| r-005 | unknown | extra | absent | different |

Both nodes lost `r-003`. B has a different value for `r-004`. A has `r-005`
without a matching client receipt. The request might have succeeded before
a timeout. **Investigate it before retrying or deleting anything.**

For a larger reproducible case, reserve 400 MiB of scratch space and run
`python3 examples/acknowledgements.py --million`. It checks that exactly
100 missing events on B and 20 changed events on A are found among a million
receipts. The comparison streams one ordered record per input. Disk use
scales with the export size and the number of exceptions.

If the application never received the required acknowledgement, keep that
attempt in a [separate uncertain ledger](attempts.md). Use both independent
hashes with `--uncertain`. A matching row on both sides still needs review.

## Prepare your own exports

1. Fence the old writer and suspend writes through all paths. Keep both
   sides, a historical backup, and an independent, durable client journal.
   Include only successful acknowledgements in the client export. Track
   timed-out or otherwise ambiguous requests separately.
2. Choose a unique pair and closed window, e.g. `orders` and `close-042`.
   A batch boundary or application checkpoint is preferable to a wall clock.
   Read a consistent snapshot of each source, including the independent row
   count for that snapshot. A line count of an already truncated file would
   hide a short export. If a node is unavailable, stop the three-way
   comparison. See [the single-node procedure](#check-one-surviving-node).
   Without a trusted client export neither command can reconcile receipts.
3. Use an immutable operation ID and hash the **same canonical payload bytes**
   everywhere. For example, use a transactional outbox with one row per
   event, and recompute the digest from the stored payload during export.
   Agree on the schema version, encoding, null values, numeric precision
   and field ordering. Comparing current balances or the latest version of
   mutable keys cannot account for individual writes.

Each TSV has no header. One row is an opaque ID, a single tab, 64 lowercase
hex digits of SHA-256 and an LF. Sort by ID in ascending byte order
(`LC_ALL=C`). Duplicates, CRLF, blank lines and missing final LFs fail.
IDs match `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`. Pair and window labels use
the same alphabet with a 64-byte limit. Use non-sensitive labels and IDs.
A `client` export needs at least one acknowledgement. Either node can have
zero rows. Use `no-acks` with a separate attempts ledger only for a
[verified count of zero successes](attempts.md).

## Seal and compare on a trusted host

Start in the repository root. Replace `/path/to/private-export` with a private
directory outside the checkout holding the three TSV files.
Use a fresh key per incident and protect
it separately. The key must be a regular file containing exactly 32 random
bytes, owned by you with mode `0600` or `0400`. The example counts below are
the independent source counts for the three rows of exceptions above.

```sh
lab="$PWD/duet-lab"
(
  set -eu
  umask 077
  cd /path/to/private-export
  python3 -c 'import os; open("window.key", "xb").write(os.urandom(32))'
  duet_seal_export() {
    "$lab" seal --pair orders --window close-042 --key-file window.key \
      --source "$1" --count "$2" --input "$1.tsv" --out "$1.ledger"
  }
  duet_seal_export client 4
  duet_seal_export a 4
  duet_seal_export b 3
  "$lab" reconcile --pair orders --window close-042 --key-file window.key \
    --client client.ledger --a a.ledger --b b.ledger --json --details exceptions.tsv
)
```

The JSON lists counts, the match result and the two labels. The optional private TSV includes IDs and omits digests
and payloads. Files use mode `0600` and existing outputs are never replaced.

| Exit | Meaning | Operator action |
| --- | --- | --- |
| 0 | All three exports match for the window | Review coverage, uncertain requests, restore checks and fencing before approving service |
| 1 | At least one event is missing, changed or extra | Hold writes. Investigate each ID and capture a fresh batch after any approved repair |
| 2 | Invalid input, authentication failure or file error | Discard results for that attempt and recapture from a known source |

`exceptions` counts distinct IDs. `nodes_disagree` counts IDs with different
presence or values between A and B. The two counters can differ. Check the
exit code before consuming any file. A previous run's output may still exist.

### Which export of B did the command read?

[Swap the two receipts](https://fjvbn2003.github.io/duet-lab/order-43.html?lang=en).
Select **RC1 and RC2**, then **Swap order**. The exit code changes from 0 to 1.
Choose **Check one at a time** to find the copy that still holds order 43.

At close, B held orders 42 and 43. After a restore, only 42 remained.
The app and A still had both orders. Both exports of B carry the same window label.

| Arguments to `reconcile`, in order | RC1 and RC2 | Current source |
| --- | --- | --- |
| `--b b.at-close` | 0 · match | 0 · match |
| `--b b.after` | 1 · 43 missing | 1 · 43 missing |
| `--b b.after --b b.at-close` | 0 · match | 2 · stopped |
| `--b b.at-close --b b.after` | 1 · 43 missing | 2 · stopped |

To reproduce the current column, run this [example](../examples/order_43.py)
from the Lab root. It makes two temporary SQLite backups and restores each one.
Both pass `integrity_check`. The [recording](../examples/order-43.json) covers
all four argument orders in 54 kit ZIPs and three source ZIPs through `0dbd058`
on January 1, 2027.

```sh
python3 -B examples/order_43.py
```

RC1 and RC2 read only the last `--b`. That explains the apparent recovery of order 43 in the third row.
**Record the filename and collection time in the handoff.** To compare both snapshots, run the
command twice with one export of B each time. Give each `--details` file a fresh path.

Current source exits with 2 even if the same file appears twice. Check whether both a wrapper and
the calling script add the option. An earlier result file may still be present.
[Check the metrics](../monitoring/window.md) · [Regression test](../tests/test_ledger.py)

## Check one surviving node

To bind the client hash to a reviewer and a specific recovery window,
follow [the signing example](signed-window.md). `checkpoint verify --select
paid duet-lab --input receipt.json` returns the hash of the complete sealed
ledger. The JSON file itself has a different digest.

Suppose A is offline and the only available data export is B. Keep
application traffic closed. Do not create an empty file for A. An empty
authenticated file means a real query returned zero records.

1. At the close of a unique batch, authenticate the independent client export
   with `seal --json`. The returned `sha256` covers the **entire sealed
   file**, including the authentication tag. Save that digest and the
   pair, window and count in a separate, trusted record. Keep the key private.
2. During recovery, confirm the record belongs to the current closed batch.
   Use the retained digest. Computing a fresh digest from a candidate file
   would let an older valid client ledger pass as current.
3. Export the surviving node for the same window and authenticate it with
   the same protected key. Check only that node. Investigate any unknown
   request before deciding whether to replay it.

Start in the repository root each time. Replace `/path/to/private-export`
with the directory for this window. The first command runs before an
incident, at the close of the batch.

```sh
lab="$PWD/duet-lab"
(
  set -eu
  umask 077
  cd /path/to/private-export
  python3 -c 'import os; open("window-043.key", "xb").write(os.urandom(32))'
  "$lab" seal --pair orders --window close-043 --key-file window-043.key \
    --source client --count 4 --input client.tsv --out receipts-043.ledger --json
)
```

At recovery, set `CLIENT_SHA256` to the independent record's `sha256` and
check the output labels. For a surviving A, substitute `--source a`,
`--a`, the paths for A and A's independent row count.

```sh
lab="$PWD/duet-lab"
(
  set -eu
  umask 077
  if [ -z "${CLIENT_SHA256:-}" ]; then
    echo 'CLIENT_SHA256 required' >&2
    exit 2
  fi
  cd /path/to/private-export
  "$lab" seal --pair orders --window close-043 --key-file window-043.key \
    --source b --count 3 --input b.tsv --out b-043.ledger >/dev/null
  "$lab" inspect-survivor --pair orders --window close-043 --key-file window-043.key \
    --client receipts-043.ledger --client-sha256 "$CLIENT_SHA256" \
    --b b-043.ledger --json --details exceptions-043.tsv
)
```

The JSON has `scope=single_node`, `node=b`, `unobserved=a` and
`matches_client`. It omits the three-way `matched` and `nodes_disagree`
fields. Exit 0 means only that the available export matches the pinned
receipts. Exit 1 means a missing, changed or extra event. Exit 2 means
the comparison was invalid. It publishes no exception file on an invalid
comparison. Check the exit status before reading any results.

**A match cannot authorize promotion.** It says nothing about A, requests
outside the window, unknown responses, the freshness of B's export or
whether A can still write. Confirm fencing independently. When both exports
are available, use `reconcile` with the same `--client-sha256`. It still
requires A and B. Existing three-way commands also work without a pin.

Run `python3 examples/acknowledgements.py --million` to check the same
workflow offline. The example removes only its temporary A ledger before
the B-only check. It finds the 100 missing receipts on B. The 20 changed
events on A are visible only in the full comparison.

## What the authentication covers

Each ledger begins with `DUET1<TAB>pair<TAB>window<TAB>source<TAB>count<LF>`.
The source is `client`, `a` or `b`. The final line is
`HMAC-SHA256<TAB>64 lowercase hex digits<LF>`. The tag covers the exact
header and row bytes. Verification uses [Python hmac](https://docs.python.org/3/library/hmac.html)
and [HMAC](https://www.rfc-editor.org/rfc/rfc2104) with a shared secret.

Anyone with the key can seal new data. The tag cannot establish freshness,
authorship, completeness of the original journal or the honesty of the
exporter. Never reuse window labels. Confirm the independent checkpoint
and counts before sealing. Protect the files in transit and at rest.
Digests can reveal low-entropy values. A match alone never authorizes
promotion, replay or reopening traffic.
