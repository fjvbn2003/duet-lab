[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Pilot-KO)

## Run a pilot with your team

**The first task is to spot a missing order.** Give this page to a teammate who has never used Duet. Note where they need help and why. Intervene immediately if there is a risk to real data.

### What to try in the first ten minutes

Budget ten minutes for the exercise. Record setup and download time separately. One computer is enough.

1. Switch between the [first and fresh backups](https://fjvbn2003.github.io/duet-lab/recovery.html). Explain how a file can pass its checks and still be missing an order.
2. [Restore both orders](https://github.com/fjvbn2003/duet-lab/wiki/First-restore) in an empty scratch directory. Look for 42 on the first restore, then 42 and 43 on the last one. Find the step where the client rejects a file from an earlier request.
3. In the [handover drill](https://fjvbn2003.github.io/duet-lab/manual.html), suppose nobody can prove that A is isolated. Keep writes on hold even if B responds. Find the [checks required for recovery](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions).

If you get stuck, record the first step that surprised you. Can you continue from [Troubleshooting](https://github.com/fjvbn2003/duet-lab/wiki/Troubleshooting) without help? Record the browser replay and the restore you actually ran as separate results.

### Pick one tool and rehearse a fault

Use the [two-node recovery worksheet](https://fjvbn2003.github.io/duet-lab/pilot.html?lang=en) to compare a rehearsal with your loss and time limits. It processes entries in the browser. Download a private Markdown record before leaving. There is no automatic save. Hold recovery when evidence is missing.

Use synthetic inputs in an approved test environment. Keep an independent copy of the data and a list of accepted requests from a healthy run. Check the [tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) first. Keep these exercises away from live systems.

| Tool | Test event | Pause recovery if |
| --- | --- | --- |
| `pgduet` | Apply two debits to the same balance | A debit disappears or the commit outcome is unknown |
| `mariaduet` | Read B between receipt and application of a transaction | You cannot confirm application of the required GTID |
| `valkeyduet` | Read an acknowledged write on B after breaking replication | The accepted write is missing on B |
| `clickduet` | Lose an insert response, then query the request ID on each side | Either side has zero or two copies |
| `etcdduet` | Stop the voter and check the learner and required revision | Only the learner remains or the revision is uncertain |
| `weedduet` | Interrupt transfer, then read files on both sides again | Paths or bytes differ after heartbeats return |
| `sqliteduet` | Restore an earlier backup to a new path after another order | The last accepted order is missing |
| `couchduet` | Replace an attachment and delete a document during copy | A revision, attachment or tombstone differs |
| `natsduet` | Replay a stream missing the first few messages | You find a gap or different payloads or headers |
| `s3duet` | Copy empty objects and Korean keys, then change metadata | Key sets, bytes or required properties differ |
| `ociduet` | Move a tag after review and check the copy without the source | The approved digest or a required layer is missing |
| `gitduet` | Move a tag or delete a branch, then receive again | A required ref is gone or an object fails verification |

### Did we meet the five-second recovery target?

The service stopped between two checks. The first succeeded, the next failed. You only know that the interruption began somewhere in between.

Choose **Calculate from UTC timestamps** in the [worksheet](https://fjvbn2003.github.io/duet-lab/pilot.html?lang=en). Try a two-second limit for the data gap and a five-second limit for the outage.

| Event recorded on one clock | Example in UTC |
| --- | --- |
| Last consistent point in the verified recovery copy | `2028-02-29T23:59:58.400Z` |
| Earliest possible interruption | `2028-02-29T23:59:59.500Z` |
| Latest possible interruption | `2028-03-01T00:00:00Z` |
| Operator verified recovery by writing and reading through the app | `2028-03-01T00:00:04.501Z` |

The data gap of **1.1–1.6 seconds** fits the two-second limit. The outage lasted **4.501–5.001 seconds**. Starting the clock at the failed check alone would make the service appear to meet the deadline. It could have missed by one millisecond, so the worksheet says **Uncertain**. Change the final `04.501` to `04.500`. The upper bound is now five seconds. Missing requests and the independent checks still need review.

- The sheet rounds each upper bound up to whole seconds. Both bounds include the striped half-second. Adding them would count that time twice.
- If you know the exact start, enter it twice. Leave unknown times blank when clocks disagree or repeated interruptions make the window unclear. Use the point through which the recovered data is consistent. Using the time the backup finished copying can understate the gap.
- The printed sheet and Markdown include the durations and omit the original timestamps. Keep your clock evidence and the [basis for the recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp01.html) with the private drill record.

### Keep this record private

Put service nodes A and B in independent failure domains. Use **exactly two service nodes, with no third voter or automatic promotion**. Set the limits first. A payment service that allows zero missing acknowledgements must reject a restore with one missing payment even when it finishes on time. Finding omissions common to both copies requires an [independent record of requests](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data).

```text
Business operation / client and engine versions / reviewed hashes
RPO time and permitted omissions / RTO service recovery deadline
Fault start / alert received / proof A cannot write or restart / reconciliation completed
Acknowledged and uncertain requests / missing, changed and duplicate counts on A and B
Recovered point / actual omissions / application validation finished / total downtime
Client caches and retry results / rollback result
Decision and reason / operator and independent reviewer / conditions for retest
```

Repeat with representative data volume and peak traffic. Keep the worst observation. [Rolling back the client](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout) leaves the data and schema unchanged. Have a second operator restore the independent backup, check application reads, refuse an unsafe handover and roll back. Defer adoption if any limit is exceeded or evidence is missing. Completing the worksheet never enables writes.

### Share only public feedback

Open [Issues](https://github.com/fjvbn2003/duet-lab/issues) and select **New issue → Try a restore**. A useful example is “The English replay showed only 42. I expected to see 43 because the file passed validation.” Keep the worksheet, customer records, endpoint details, screenshots and raw logs private.

---

[Monitor and assess readiness](https://github.com/fjvbn2003/duet-lab/wiki/Operations) · [Troubleshoot a failed step](https://github.com/fjvbn2003/duet-lab/wiki/Troubleshooting)
