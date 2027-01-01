# Can a recovered filer still be missing files?

[한국어](seaweed.ko.md) · [Interactive comparison](https://fjvbn2003.github.io/duet-lab/compare.html?tool=weedduet) · [Raw macOS](../examples/seaweed.json) · [Raw Ubuntu](../examples/seaweed.linux.json)

**Yes.** In one run B received two new heartbeats after reconnecting but only two of twelve expected files were readable. A still had all twelve. A green heartbeat answers a narrower question than a read of each file.

![B read 12 files when A kept running, 2 after an early restart, 7 after a midway restart and 12 after a late restart.](seaweed-scan.en.svg)

## Repeat on a disposable Docker host

```sh
./duet-lab compare-seaweedfs --json /tmp/new-seaweed-experiment.json
```

Use an unused output path, Python 3.9+ and a local Docker daemon. The command downloads the [pinned source and image](../engines.lock.json). Allow about eight minutes plus the downloads. It starts four fresh pairs in sequence. It stops and kills **test containers only**. It accepts no production endpoint. Each pair consists of two independent SeaweedFS 3.85 sites using `filer.sync` with a sync process per site. This does not test volume replication inside a single cluster.

1. Write files 1 and 2 on A and check both bodies on B. Stop B’s sync process. Wait for a stale heartbeat. Keep the filer on B running.
2. Wait until the chosen set of test names appears in A’s visible log files, writing up to that point as needed. Write the remaining files through 12. Check every value on A and confirm only 1 and 2 are on B. Recheck the names just before interruption.
3. Keep A running in the control. In each other case kill A and its sync process, restart A on the same storage, read all twelve bodies and check the same log names again. Restart A’s sync process. Confirm B still has just two and its heartbeat has not advanced.
4. Restart B’s sync process. Require an advancing marker on B and a healthy check at each reading. Use direct GETs on both sides and compare the results with `weedduet verify --path /events --read-data --summary --min-files 12`. Require the complete set in the live and late controls. The early and middle results can vary.

| A at interruption | IDs visible in A’s log | B at both readings | Missing on B | Verify exit |
| --- | --- | --- | --- | --- |
| Kept running | 1–2 | 1–12 | 0 | 0 |
| Killed early | 1–2 | 1–2 | 10 | 1 |
| Killed midway | 1–7 | 1–7 | 5 | 1 |
| Killed late | 1–12 | 1–12 | 0 | 0 |

The macOS Docker 29.7.2 and Ubuntu Docker 29.1.3 recordings agreed. The first readings finished 4.5–5.5 seconds after starting the receiver and the second 20.8–22.0 seconds after starting it. Marker ages were 0 or 1 second. This is an observation interval. It gives no upper bound on convergence.

## Why did the run stop with all twelve names in the log?

In [one run](https://github.com/fjvbn2003/duet-lab/actions/runs/52919416793/job/163835654989), all twelve names were still visible in A’s log after the restart. B received a new heartbeat, but no scan in the 90-second wait found all twelve bodies. The error at the time did not list the missing IDs. A [second run of the same commit](https://github.com/fjvbn2003/duet-lab/actions/runs/52919416793/job/163844859154) read all twelve on B. Those were new servers. We do not know which files the first run missed or whether they arrived later.

In a [run that recorded the missing IDs](https://github.com/fjvbn2003/duet-lab/actions/runs/53149708103/job/164585901012), A’s log still contained twelve names and B received a new heartbeat. Only **files 1 and 2** matched on B in the final scan. The reader could not find files 3 through 12. A [fresh pair on the same commit](https://github.com/fjvbn2003/duet-lab/actions/runs/53149708103/job/164589536887) returned all twelve. The first pair's log cannot tell us whether those ten files arrived later or were visible in earlier scans.

### Was a missing file ever visible?

Here is a **separate example** from the [test](../tests/test_seaweed_control.py). The reader misses file 5 in the first scan and files 3 and 11 in the last. The last two lines below were added after the runs above.

```text
late control timed out. Last scan on B read 10/12 matching bodies. IDs not found on B: 3, 11.
Completed scans: 2. Best single scan: 11/12.
Missing now but seen earlier: 3, 11. Never seen in these scans: none.
```

Start with `late`. We killed A after all twelve names appeared in its log. In the `live` case, we left A running. Both cases require one scan to read all twelve matching bodies on B before the next check.

- `10/12` counts matches in the last scan. It excludes earlier reads. The scan reads one path at a time, so the results can span changes.
- `Best single scan: 11/12` is the highest count in any one scan. Between them, the two scans found every ID. The run fails because neither scan found all twelve.
- `Missing now but seen earlier` lists files 3 and 11. The reader found them in the first scan. `Never seen in these scans` lists only the files missing throughout this wait. Even if it says `none`, hold the handoff if the last scan has gaps.
- The scans cannot establish permanent loss. A different body or an unreachable server gets a separate error.
- If the run stops here it writes no new JSON. Keep the first log. A retry starts with fresh servers. For an incident on an existing pair, preserve both copies and the client records as described below.

## Separate shutdown and network trials

[Compare both reads file by file](https://fjvbn2003.github.io/duet-lab/scans.html?lang=en) ·
[Offline exercise and printable questions](scans.html?lang=en)

In these trials A sends twelve files to B. The [100-file drill](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=en&step=3) ran in the opposite direction, from B to A.

[Twenty additional trials](../examples/seaweed-operations.json) started with the same two shared files. In these runs we could interrupt earlier, before even the first two names were visible. The table gives the number of files read on B at the last two checks. The first three groups stopped the receiver. The last blocked traffic between two guests while leaving the receiver running.

| Environment | Live | Early kill | Midway kill | Late kill | Stop request |
| --- | --- | --- | --- | --- | --- |
| Ubuntu, Docker 29.1.3 | 12 | 2 | 7 | 12 | 2 |
| Ubuntu, Podman 4.9.3 | 12 | 2 | 7 | 12 | 2 |
| Two Rocky Linux guests, Podman 5.8.2 | 12 | 2 | 7 | 12 | 2 |
| Same guest pair, network cut | 12 | **12** | 7 | 12 | 2 |

One early kill with the network cut left **all twelve** readable on B after reconnection, even though no test names were visible in the inspected logs before the kill. We did not establish why. With the receiver stopped on the two guests, a `podman stop --time 75` returned filer exit code 0 and B still lacked ten files at both readings. Neither exit codes nor visible names establish completeness.

In the third group, after each shutdown we checked B alone against a signed client ledger. Ten acknowledgements were missing and a test write to B was denied. After reconnecting, the collector checked a signed, independent directory reference. The four recorded exits correspond to a valid signature, a revoked key, changed reference bytes and the original valid inputs. A valid signature produced 0 for matching data or 1 for a difference. Both invalid cases produced 2, replaced the previous results with a failed sample and passed `promtool check metrics`. [Repeat the signing steps](signed-window.md).

## What to do in an incident

In SeaweedFS 3.85, [`logMetaEvent`](https://github.com/seaweedfs/seaweedfs/blob/3.85/weed/filer/filer_notify.go) writes to a buffer that [`loopInterval` flushes periodically](https://github.com/seaweedfs/seaweedfs/blob/3.85/weed/util/log_buffer/log_buffer.go). The filer sets [`LogFlushInterval` to one minute](https://github.com/seaweedfs/seaweedfs/blob/3.85/weed/filer/filer.go). Our test searches synthetic name bytes in visible files under `/topics/.system/log/`. It does not decode notifications or measure durable writes, replay offsets or loss probabilities. Waiting a minute is not a recovery procedure.

Keep both histories and the client record. Isolate the old writer, freeze writers and sync before repairs, and compare against the approved closed window. Investigate deletions and conflicting contents before copying anything. In a [separate two-host drill](isolated-writer.md), we recovered ten missing paths, rechecked the bodies and made a separate operator decision about writes. No test promotes B automatically.
