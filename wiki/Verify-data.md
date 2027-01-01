[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data-KO)

## Find gaps and uncertain writes

After reconnection both copies can agree and still miss the same order. In the [six-copy exercise](https://github.com/fjvbn2003/duet-lab/blob/main/docs/copies.md), all six matched their reviewed points. Six later writes were absent.

[Look for one payment](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=en). Start with A and B, then choose **Add the receipts**. Watch `r-003` appear. The last column still says `equal` because the two servers lack the same entry.

[In a second example, the row was present but the reply was missing](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en&trial=2&step=3).
[Another run](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en&trial=1&step=3) ended with a similar log and no extra row.
Look up requests with an uncertain outcome by their original IDs, even when every acknowledged key matches.

### Compare payment receipts with a restored backup

Pick a closed time window. For each accepted payment, match the original request ID, amount and currency to the restored record and the external provider's receipt. If the provider charged a customer but the backup has no row, hold the retry and investigate with that ID. Rehearse with synthetic receipts and keep customer data out of public reports.

### Practice offline

Run from `Duet/duet-lab` or a Lab checkout. The first command compares synthetic data. The second reads recorded Valkey and ClickHouse trials.

```sh
python3 -B examples/acknowledgements.py
python3 -B -m duet_lab.attempts
```

| Observation | First response |
| --- | --- |
| Both sides agree but the receipt log contains more entries | Close the window and compare application receipts by ID and payload hash. |
| An insert times out | Record the outcome as uncertain. Check both nodes and external effects before considering a retry. |
| The order is the same but the request ID changed | Look up the existing result and check duplicate protection. Review any difference in amount or quantity. |
| Only B is available | Audit B against the approved scope and point in time. Leave A explicitly unchecked. |

### Order 43 came back when I reversed the files

[Swap the two receipts](https://fjvbn2003.github.io/duet-lab/order-43.html?lang=en).
B held order 43 at close. The restored copy is missing it. Given two `--b` options,
`reconcile` in RC1 and RC2 reads only the last file. Current source stops with exit 2.
[Check each export separately](https://github.com/fjvbn2003/duet-lab/blob/main/docs/reconciliation.md).
An argument error in `audit-window` can leave a previous success metric in place. [Check the sample time](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/window.md).

### Follow a real example

[Change both IDs](https://fjvbn2003.github.io/duet-lab/orders.html?case=new_id_new_order&lang=en) to see why the application reserved three more units. The [order SQL](https://github.com/fjvbn2003/duet-lab/blob/main/docs/reservations.md) assumes one writer. Shipping, payments and other external effects need their own duplicate checks and reconciliation.

[Reconcile receipts](https://github.com/fjvbn2003/duet-lab/blob/main/docs/reconciliation.md) · [Uncertain attempts](https://github.com/fjvbn2003/duet-lab/blob/main/docs/attempts.md) · [Signed windows](https://github.com/fjvbn2003/duet-lab/blob/main/docs/signed-window.md) · [What B confirmed](https://github.com/fjvbn2003/duet-lab/blob/main/docs/confirmations.md)

---

[Decide when to resume writes](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Monitor and assess readiness](https://github.com/fjvbn2003/duet-lab/wiki/Operations)
