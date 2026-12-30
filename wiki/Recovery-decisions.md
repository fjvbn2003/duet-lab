[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

## Decide when to resume writes

**If A stops answering, pause writes and leave B in its current role.** Two nodes alone cannot distinguish a power failure from a broken link. [Practice four decisions](https://fjvbn2003.github.io/duet-lab/manual.html).

Compare the replica’s keys against accepted writes [after Valkey loses A](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=en&step=3). Then explain why [an etcd learner](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=en&step=3) cannot elect itself even with data on disk.

### Questions for the on-call operator

| Question | Evidence | If uncertain |
| --- | --- | --- |
| Could A write again? | An independent control blocks old writes and automatic restart. Old write credentials fail. | Keep B closed. A DNS change or a timeout proves too little. |
| Which operations succeeded? | Independently retained IDs, payload hashes, readings from B and unresolved attempts. | Preserve both originals and check gaps or duplicates. |
| Can the recovery point serve the application? | An isolated restore, differences from earlier backups and business rules for balances or inventory. | Have the service owner review potential loss and the agreed limits. |
| Who can resume writes? | A named operator, approval time, one authorized write path and stop conditions. | Wait for approval. |

### Verify the return to service

Check existing connection pools, scheduled tasks, consumers and clients with cached DNS. Verify a test write through the authorized path and a refusal through the other. Review an isolated copy of the old node first. Preserve both originals if they differ.

[Engine procedures and decision log](https://github.com/fjvbn2003/duet-lab/blob/main/docs/manual.md) · [Hard stop drill](https://github.com/fjvbn2003/duet-lab/blob/main/docs/isolated-writer.md) · [Only B is available](https://github.com/fjvbn2003/duet-lab/blob/main/docs/standby.md)

**Shift handoff template** — Keep real records in restricted storage. Use synthetic values in public issues.

```text
Incident ID / UTC time / current roles
Last receipt checked / missing / duplicate / outcome unknown
Evidence A cannot write / restore point on B / independent comparison
Approver / decision and reason / stop conditions / next review
```

---

[Restore SQLite across hosts](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer) · [Find gaps and uncertain writes](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data)
