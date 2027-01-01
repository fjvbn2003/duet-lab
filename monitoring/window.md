# Alert when both copies miss a successful request

[한국어](window.ko.md) · [Collector setup](README.md) · [Alert rules](rules.yml) · [Signed record](../docs/signed-window.md)

A customer has a confirmation for order 2. Both exports contain only order 1. Comparing the servers reports zero differences. Comparing each export with the signed application record reports **one exception**. Keep writes closed and preserve the three histories.

Try the examples from the repository root with Python 3 and a version of OpenSSH that supports `ssh-keygen -Y`. The examples make synthetic exports, discard the disposable signing key, check the private exception list against the public counts, then remove A and inspect B alone. They need no running servers.

```sh
python3 examples/acknowledgements.py --signed
python3 examples/acknowledgements.py --signed --uncertain
```

| Example | Exceptions | Differences between nodes | Why |
| --- | ---: | ---: | --- |
| First signed window | 3 | 2 | Both lost one acknowledgement. One payload changed and an extra ID appeared. |
| Second signed window | 0 | 0 | All four acknowledged operations match both exports. |
| Uncertain window | 4 | 2 | One attempt is present on both, one on neither, one on a single node and one has a different payload. All need review. |

## Check a closed window

1. Freeze the batch, preserve the original histories and export the [sorted records](../docs/reconciliation.md). Confirm the counts independently. Seal the client, A and B with the correct roles, the same pair, window and protected 32-byte key. A missing export cannot stand in for an empty export.
2. Have a separate operator [review and sign the record](../docs/signed-window.md). Use `paid` for the client item. Include `waiting` whenever [unconfirmed attempts](../docs/attempts.md) exist. A signature cannot reveal a request omitted before review. Preserve each record and both client files outside the two servers.
3. Run from a private directory. Set `LAB` to the reviewed executable. Use independently provisioned `SIGNERS` and `REVOKED` files, the known pair and batch, and a trusted existing node_exporter textfile directory `OUT`. The audit needs the HMAC key and authorized public keys. Keep the reviewer’s signing key elsewhere.

This example includes both client files. Use the measured counts from your exports when sealing. The example expects `recovery.json.sig` beside `recovery.json`.

```sh
"$LAB" audit-window --pair shop --window batch-9 --key-file window.key \
  --record recovery.json --identity reviewer \
  --allowed-signers "$SIGNERS" --revoked-keys "$REVOKED" --max-age-seconds 3600 \
  --client client.ledger --uncertain uncertain.ledger \
  --a a.ledger --b b.ledger --directory "$OUT" --json
```

Omit `--uncertain uncertain.ledger` only if the approved record contains the single client item. For custom names specify `--client-item` and `--uncertain-item`. Every signed `duet-lab` item must be used exactly once. The audit verifies the signed ledger hashes and the HMACs on all exports. It rechecks the signature, revocation list and age after reading the ledgers. It does not read the original metadata JSON files. Use `checkpoint verify --input` when those exact bytes also matter. A signed directory or another tool’s plan in the record requires a separate check.

| Exit | What to do |
| --- | --- |
| 0 | These exports agree with this signed window. Verify their origin, freshness, isolation and application behavior before any routing decision. |
| 1 | Hold writes. Use [`reconcile --details`](../docs/attempts.md) with the same verified hashes in a private workspace. Investigate the original IDs before retrying. |
| 2 | Stop. Check both exports, scope, clock, signers, key and output location. If only B is available, use the procedure below. |

**The command exited with 2 but the metric still says success.** In current source, passing
`--window` twice stops `audit-window` before it opens any files. The previous `.prom` file
keeps its timestamp. With a single window that disagrees with the signed record, verification
runs and publishes `duet_collector_success` as 0 if it can write the file. Check the last
exit code and sample time together. [Two exports with one label](../docs/reconciliation.md)

## If only B is available

Replace `--a a.ledger` with `--survivor b` and remove `--directory "$OUT"`
from the command above. Keep `--b b.ledger` and every signed client ledger.
Reverse the letters if only A survives. Losing a node must never remove
uncertain attempts from the comparison.

A single export cannot publish two-node metrics. Exit 0 means the signature
passed and B matched this window. The JSON sets `comparison.unobserved`
to `a`. You still need to establish whether A is isolated and whether A
accepted other writes. Any unresolved attempt gives exit 1. For a private
list of IDs use [`inspect-survivor`](../docs/signed-window.md) with the
same verified hashes and ledgers.

## Observe the result

Omit `--directory` for a one-off check. Otherwise use a single scheduled writer per pair during the review. The audit replaces `duet_window_shop.prom` (0644). Protect the directory. Only the pair, tool, node, outcome, counts and times appear in metrics. Keep the JSON private because it includes the window. Validation failure replaces the previous comparison with a failure sample. Bad arguments, a busy lock or a publication error can leave the previous file in place.

Load [the rules and tests](README.md#load-the-rules). Add this line to a **separate** static inventory file on the same exporter.

```text
duet_expected{tool="duet-lab",pair="shop"} 1
```

| Alert | Response |
| --- | --- |
| `DuetWindowExceptions` | Compare `duet_window_exceptions` with `duet_window_nodes_disagree`. Check `missing`, `changed` and `extra` per node. Review every `duet_window_uncertain` outcome, even `present`. |
| `DuetWindowReviewExpired` | A previously successful sample outlived the review. Obtain a new independent review. |
| `DuetWindowAuditIncomplete` | A fresh success has a missing or invalid count or expiration. Check the file and the labels. |
| `DuetCollectorFailed`, `DuetSampleIncomplete`, `DuetSampleMissing`, `DuetSampleStale`, `DuetClockSkew` | Treat the result as unknown. Check the audit exit, exporter, clocks, expected inventory and schedule. An already expired record fails validation on the next run. |

The supplied rules evaluate every minute. Complete an audit about once a minute while monitoring. Samples older than three minutes fall under the stale rule. Adjust intervals and tests together if an export takes longer. Monitor `up` and `node_textfile_scrape_error` separately. Archive the final evidence and retire the sample together with its inventory entry when review ends.

## The dashboard shows half an order

An order either appears once in the exception list or stays off it. If the
dashboard shows `0.5`, check the **raw sample** first. A panel that averages
two points can display a fraction even when the source counts are integers.

```promql
{tool="duet-lab",pair="shop",
 __name__=~"duet_sample_timestamp_seconds|duet_collector_success|duet_window_exceptions|duet_window_valid_until_timestamp_seconds"}
```

Compare the four readings from the same target at the same time. Include any
extra labels such as `zone` when matching `job`, `instance` and `pair`. Both
the count and the expiration must be nonnegative whole numbers. The review
covers its last stated second. A valid expiration in the past can trigger
an alert even while the count is invalid.

![Three samples read 0.5. The earlier rule reported an exception immediately. The revised rule flagged an invalid count after two minutes. Both alerts cleared after the next audit returned zero.](../docs/window-metrics.en.svg)

Find `partial` in the [observations](../examples/window-metrics.json).
At 18:35:24 UTC both Prometheus processes saw `0.5`.
[The earlier rules](https://github.com/fjvbn2003/duet-lab/blob/0dbd058c6678de1c3097d1298b2adc56c0c70132/monitoring/rules.yml)
reported `DuetWindowExceptions` immediately. The revised rules fired
`DuetWindowAuditIncomplete` two minutes later. Both alerts cleared on the
first evaluation after an audit of a newly signed record.

- Two local Prometheus 3.5.0 processes scraped the same nine synthetic targets every two seconds. Three responses came from `audit-window` directly, covering a match, a missing order on B and a missing signature file. For the other six we changed values or labels in the test responses. No notifications left the test.
- **Before upgrading** check any routes and silences based on labels such as `check` that appear only in inventory. In RC1 and RC2, `DuetWindowAuditIncomplete` uses the inventory labels. The revised rule uses labels from the collector success series.
- A fresh success now needs a usable count and expiration even without inventory. Keep `duet_expected` for `DuetSampleMissing` when the entire sample disappears. Monitor the exporter separately.
- Inspect the source file and scrape configuration. Repeat the audit for the same window. Never write a zero or extend the review to clear an alert.

**The age limit applies to the signed record.** Rechecking an old export never proves a live service is current. Only one batch per pair is published at a time. Do not use this check to trigger a retry, promote a node or open writes.
