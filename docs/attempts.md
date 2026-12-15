# Would retrying this write create a duplicate?

[한국어](attempts.ko.md) · [Raw macOS](../examples/attempts.json) · [Raw Ubuntu](../examples/attempts.linux.json) · [Compare twelve tools](compare.md)

**Read the original operation ID before deciding.** The second request was sent once. Neither application got the confirmation it required. Both initially found the value only on A. After reconnection both could read it from B as well.

| Engine and client policy | Second response | macOS elapsed | Ubuntu elapsed | A / B during cut | A / B after reconnect |
| --- | --- | --- | --- | --- | --- |
| Valkey 9.2, SET plus one replica acknowledgement | SET OK, WAIT 0 | 177 ms | 179 ms | 1, 2 / 1 | 1, 2 / 1, 2 |
| ClickHouse 26.8, synchronous insert with quorum 2 | UNKNOWN_STATUS_OF_INSERT (319) | 5,124 ms | 5,112 ms | 1, 2 / 1 | 1, 2 / 1, 2 |

The two responses have different meanings.

- Valkey accepted the SET. On the same connection `WAIT 1 100` returned zero. The [WAIT command](https://valkey.io/commands/wait/) reports the number of replica acknowledgements. In this example the application withholds its own success until it sees one. If your application promises only a successful SET, record it among the acknowledged writes instead.
- ClickHouse was configured with `async_insert=0`, `insert_quorum=2` and `insert_quorum_timeout=5000`. A failed INSERT can leave data behind. Check [the limits of deduplication on retries](https://clickhouse.com/docs/guides/developer/deduplicating-inserts-on-retries) for your engine, settings, insert blocks and retention.

Each test used a new two-node pair. We first wrote ID 1 with confirmation from both sides, disconnected the replication network and submitted ID 2 once. We read both nodes just after the reply and again four seconds later. After the link recovered we waited two seconds for the first reading, then another fifteen for the second. The timings include the container client and observe one request per environment. They cannot predict what will survive another interruption.

## Replay without a service

```sh
python3 -m duet_lab.attempts
python3 -m duet_lab.attempts --replay examples/attempts.linux.json
```

Each replay seals new synthetic ledgers with a fresh key, then checks both replicas and B alone. A reading of `absent` on B says nothing about A. A reading of `present` on both still cannot prove what was charged, emailed or reported to a customer.

On a dedicated local Docker host, `python3 -m duet_lab.attempts --record new.json` executes both drills. Use a new path. To use the [offline bundle](bundle.md), add `--bundle-dir "$tools" --expect-sha256 "$pin"` with the images preloaded. The drill fails if it cannot observe the specified responses. It records the actual values present after the failure.

## Review a real closed window

Read [the export rules](reconciliation.md) first. Keep independent records of confirmed success and unresolved attempts. Use the original unique operation ID and the same payload hash in each source. An ID must not appear in both client files. If attempts share a business ID, reconcile the authoritative operation history and individual attempt IDs first.

This example has **one confirmed** operation in `client.tsv` and **one unresolved** operation in `uncertain.tsv`. Use a fresh, private directory. Provide the absolute path to the reviewed command in `LAB` and a protected 32-byte key in `window.key`. Work with the actual counts for your window. Keep the original journal and export only confirmed successes to `client.tsv`.

```sh
(
  set -euC
  umask 077
  "$LAB" seal --pair shop --window batch-9 --key-file window.key \
    --source client --input client.tsv --count 1 --out client.ledger --json > paid.json
  "$LAB" seal --pair shop --window batch-9 --key-file window.key \
    --source uncertain --input uncertain.tsv --count 1 --out uncertain.ledger --json > waiting.json
)
```

**What if every reply was lost?** First verify from the complete journal that there were zero confirmed successes and at least one attempt of unknown outcome. Only then change the first command to `--source no-acks --input client.tsv --count 0` with the actual zero-byte export. Keep the output names, the separate nonempty `uncertain` ledger and both independent hashes. That declaration is never accepted without the pinned attempts. If the journal is missing or incomplete, stop. Never substitute an empty file.

Store the two `sha256` values independently when the window closes. Optionally [sign one record](signed-window.md) using `--item paid paid.json --item waiting waiting.json`. Verify each with its own `--select paid duet-lab --input paid.json` or `--select waiting duet-lab --input waiting.json`. Never take either expected hash from unverified incident files.

The following example uses the cut with two rows on A and one on B. Make independent, authenticated exports in `a.ledger` and `b.ledger` with the same pair, window and key. Use `seal --source a` and `seal --source b` with each node's own count. Set `CLIENT_SHA256` and `UNCERTAIN_SHA256` from the two verified records before comparing.

```sh
"$LAB" reconcile --pair shop --window batch-9 --key-file window.key \
  --client client.ledger --client-sha256 "$CLIENT_SHA256" \
  --uncertain uncertain.ledger --uncertain-sha256 "$UNCERTAIN_SHA256" \
  --a a.ledger --b b.ledger --json --details review.tsv
```

If only B is available, change `reconcile` to `inspect-survivor` and omit `--a a.ledger`. Use a new details path. Neither command writes to a service. Read the exit status before using any results.

| Result in `uncertain` | Meaning for the inspected copies |
| --- | --- |
| `present` | All inspected copies contain the attempted payload. |
| `partial` | One of the two contains it and the other lacks the ID. |
| `absent` | None of the inspected copies contains the ID. This cannot make a retry safe. |
| `different` | At least one observed payload differs. Investigate a reused ID or changed content first. |

Both hashes are required with `--uncertain`. The extended JSON report uses schema 2. Every unresolved attempt counts once as an exception, even when present everywhere. It does not add to `acknowledged`, `missing`, `changed` or `extra`. Node record counts include all rows. `nodes_disagree` compares the two exports independently of the client’s outcome. The optional private TSV includes IDs. The summary does not.

An unresolved attempt keeps the comparison at exit **1**. Invalid or changed inputs give exit **2** without publishing a new exception file. Without the optional ledger the original schema 1 and exit codes are unchanged. Preserve both histories, keep traffic on hold and obtain an operator decision. No command retries the request or promotes a node.

## Try a complete window with no confirmed successes

Run `python3 examples/acknowledgements.py --uncertain --signed` with OpenSSH. A temporary reviewer signs both the zero declaration and the four attempts in one record. After discarding the signing key, the example checks both hashes, compares two nodes, removes the A ledger and checks B alone.

Add `--million` for a different window with 1,000,000 confirmed successes and 40,000 unresolved attempts. Reserve 400 MiB of scratch space. The example must find 10,000 in each category on A and B together. With only B, 20,000 are present and 20,000 are absent. The other categories are zero. The altered values were all on A. A single copy cannot tell that story.
