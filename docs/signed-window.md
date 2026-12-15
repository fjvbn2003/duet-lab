# Sign a closed window before losing the writer

[한국어](signed-window.ko.md) · [Client exports](reconciliation.md) · [Collector](../monitoring/README.md) · [Other tools](standby.md)

Use this when an independent reviewer needs to bind the application’s record of success to an expected directory on two sites. It adds review and key management. If you already protect these hashes independently, you can still use `--client-sha256` and `--tree-reference` alone.

Try this locally first. It uses invented transactions and a disposable OpenSSH key, removes the signing key and then checks both nodes and B alone. Add `--million` to plant 20 changed values and 100 missing ones among one million acknowledgements. Use `--uncertain` separately to [check a signed window with no confirmed successes](attempts.md).

```sh
python3 examples/acknowledgements.py --signed
```

## 1. Prepare both references

Run the remaining examples in a new private directory on a trusted host. Set `LAB` and `WEED_REPO` to the absolute paths of the checked-out duet-lab executable and the reviewed weedduet repository. Provide a protected 32-byte HMAC key (`window.key`), a sorted `client.tsv` with twelve acknowledged operations, and an independent frozen directory at `/archive/orders`. The example has one file per receipt. In a real system define your own mapping and counts. Read the [export format](reconciliation.md) first. Check exits and stop on unexpected errors.

```sh
(
  set -euC
  umask 077
  "$LAB" seal --pair shop --window batch-9 --key-file window.key \
    --source client --input client.tsv --count 12 --out client.ledger --json > receipt.json
  python3 "$WEED_REPO/examples/review_tree.py" /archive/orders \
    --path /buckets/orders --min-files 12 > orders.json
  "$LAB" checkpoint build --pair shop --window batch-9 \
    --item paid receipt.json --item orders orders.json --out recovery.json
)
```

`checkpoint build` checks the input format. It does not authenticate the underlying receipts or contact storage. Confirm the independent batch count, the ledger’s SHA-256, the original contents, directory path and destination. A tree file has no pair or window of its own. The reviewer must check that association. Protect the originals outside both service nodes. Anyone holding the HMAC key can generate new ledgers.

## 2. Review and sign separately

After explicit approval, the reviewer signs the exact bytes on a separate trusted machine. Use an existing protected key, never the test key or an automatic signing step. Return `recovery.json.sig` with the unmodified record.

```sh
ssh-keygen -Y sign -f "$REVIEWER_KEY" \
  -n duet-checkpoint@fjvbn2003.github.io recovery.json
```

## 3. Check the surviving copy

Retrieve the expected pair and window independently. Provision `SIGNERS` and `REVOKED` from your own trusted OpenSSH policy, separate from the record. The first file associates `reviewer` with `namespaces="duet-checkpoint@fjvbn2003.github.io"` and the approved public key. The second lists revoked keys or contains a KRL. [OpenSSH signature documentation](https://man.openbsd.org/ssh-keygen.1#ALLOWED_SIGNERS).

This example checks a record up to one hour old against the exact original JSON, including whitespace. Choose your age limit for the review process. It limits the age of the record, not the data. Use synchronized clocks. Export two actual records from B to `b.tsv` for this interrupted example. Seal only what you read.

```sh
(
  set -eu
  umask 077
  pin=$("$LAB" checkpoint verify recovery.json --pair shop --window batch-9 \
    --identity reviewer --allowed-signers "$SIGNERS" --revoked-keys "$REVOKED" \
    --max-age-seconds 3600 --select paid duet-lab --input receipt.json)
  "$LAB" seal --pair shop --window batch-9 --key-file window.key \
    --source b --input b.tsv --count 2 --out b.ledger
  "$LAB" inspect-survivor --pair shop --window batch-9 --key-file window.key \
    --client client.ledger --client-sha256 "$pin" --b b.ledger --details exceptions.tsv --json
)
```

Expect exit 1 and ten missing operations if B contains only the first two correct values. Exit 0 means this export agrees. Exit 2 means verification failed. Use a fresh `--details` path on each comparison. Use the same verified hash with `reconcile` once both exports are available.

## 4. Check both sites without giving the collector a private key

Put the approved reference, record and detached signature in a protected directory. Use the same independent policy and set `OUT` to a private textfile directory. The following read-only check assumes a closed immutable path and a trusted connection to each filer. Replace the two addresses with your internal endpoints.

```sh
"$LAB" collect --pair shop --window batch-9 --directory "$OUT" --deadline 30 \
  --tree-reference orders.json --tree-checkpoint recovery.json --item-name orders \
  --identity reviewer --allowed-signers "$SIGNERS" --revoked-keys "$REVOKED" \
  --max-record-age-seconds 3600 /usr/local/bin/weedduet \
  --a http://filer-a:8888 --b http://filer-b:8888 --max-age-seconds 10
```

The collector verifies the operator record before reading either site and rechecks it before publishing. A valid signature can accompany a mismatch. Check both `duet_weedduet_tree_reference_signed` and `duet_weedduet_tree_verified`. Use `check="signed_tree"` in the [independent inventory](../monitoring/README.md). Missing or expired trust material must stop recovery. See the [two-host results](seaweed.md).

With both node exports, [audit the signed client window](../monitoring/window.md).
Omit `--uncertain` for the single `paid` item here. The audit checks the client
ledger while `collect` checks the `orders` directory. Review both results.

**No step changes roles.** Keep writes closed until you have isolated the old writer, investigated missing and uncertain responses, tested the restored application and obtained a separate operator decision.
