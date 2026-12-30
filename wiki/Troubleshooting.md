[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Troubleshooting-KO)

## Troubleshoot a failed step

**Keep the original request ID after a write error.** A fresh ID after a timeout can book the same order twice. [Compare the outcomes](https://fjvbn2003.github.io/duet-lab/orders.html?case=new_id_new_order&lang=en).

### Troubleshooting an offline CLI failure

If you see **`unrecognized arguments: --evidence .`**, check the command against your release.
RC1 lacks this option. Use the [RC1 instructions](https://github.com/fjvbn2003/duet-lab/blob/v0.1.0-rc.1/docs/deployment.md)
or unpack the [RC2 ZIP](https://fjvbn2003.github.io/duet-lab/download.html?lang=en) into a new directory.
Keep each version together.

| Symptom | First action |
| --- | --- |
| GitHub CLI asks for `gh auth login` | To [check just the ZIP](https://fjvbn2003.github.io/duet-lab/download.html?lang=en), also save `duet-build.sigstore.json` and use the command with `--bundle`. Internet access is needed for the trusted roots. |
| `Source code` has no `duet-tools.tar` | Choose `Duet-offline.zip` from the [release assets](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2), verify it and extract the whole archive. |
| Wrong ZIP size or SHA-256 mismatch | Stop. Check for an incomplete download, another version or a source archive. Renaming a file cannot change its digest. |
| Archived two-guest trial does not match | Start the [first exercise](https://github.com/fjvbn2003/duet-lab/wiki/First-restore) inside the extracted `Duet` directory. The dot in `--evidence .` must point to the folder with `SOURCES.txt` and `duet-tools.tar`. If that is correct, stop and check provenance and the original file hashes. |

### Check local prerequisites

Extract the verified ZIP and run this command in `Duet/duet-lab`. This example checks the local files and SQLite prerequisites.

```sh
python3 -B duet-lab doctor --tool sqliteduet --json --lang en
```

| Symptom | What to check |
| --- | --- |
| `missing` includes `duet-tools.tar` | Check that `../duet-tools.tar` came with this copy of Lab. Compare its size and [reviewed digest](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.md). A missing file, a truncated archive and an altered archive each produce exit code 1. |
| `ready` is `true` but a remote connection fails | The scope is `local_only`. Check the endpoint, permissions, TLS and replication [separately](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md). |
| `deploy switch` left the same version selected | Check whether you reviewed a plan or ran `--apply`. Read [the current selection and approved path](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout) again. Review a fresh plan if another operator acted first. |
| S3 Quadlet generation asks for `plain absolute paths` | Check the resolved paths of Python and `weedduet` for spaces, `%` and other unsupported characters. Use stable install locations and review the S3 policy and generated units. |

### I got `etcdduet up on A failed`

This error occurs during startup in `duet-lab run etcd` or `duet-lab restore etcd`. A is the voting member and B is its learner. The lab has yet to cut the link.

| Last message | What to check |
| --- | --- |
| `container launch unconfirmed` | Docker can create a container even if the reply gets lost. Look for resources from the run printed at the start. |
| `bootstrap failed` | A could not prepare its new cluster before accepting connections. Check Docker and local disk space on the test host. |
| `learner join failed` or `learner catch-up unconfirmed` | B could not confirm a successful join or catch-up. You still need to verify which writes reached B. |
| `Cleanup incomplete` | Leave the resources in place until you can match the names and IDs to the original run. |

These commands only list resources. Replace the sixteen zeros with the suffix printed at the start. Older builds may report only `etcdduet up failed (exit 1)`, which leaves the failing node unknown.

```sh
run=duet-lab-0000000000000000
docker container ls --all --no-trunc --filter "name=$run-"
docker volume ls --filter "label=io.github.fjvbn2003.duet-lab=$run"
docker network ls --filter "label=io.github.fjvbn2003.duet-lab=$run"
```

The temporary `-a-init` container has no network connection. Before removing it, the lab also checks its image, command, configuration directory, data volume and run label. When reporting a problem, share the version and short error message. Keep configuration files, keys and full container inspections private.

### After a backup or outage drill

**SQLite rejects a receipt.** Expect this only in step three of the [two-host exercise](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer). Otherwise check the pair name, key selection, B's original challenge, clock and age budget. Keep verification enabled and use a fresh challenge for each request.

### SeaweedFS heartbeats are current but files are missing

A healthy `check` shows that recent heartbeat files arrived. **It cannot confirm delivery of all 100 files.** After one partition test we waited 120 seconds for replication. A held 72 files and B held 100. The disk-loss drill stopped before it could destroy the only copies of 28 files.

In a separate exercise we let A receive metadata while blocking reads of file contents from B. [The 3.85 copy routine](https://github.com/seaweedfs/seaweedfs/blob/7d7e06681dd40b3fd48be7d66b179ecdb31218e8/weed/replication/sink/filersink/filer_sink.go#L129-L135) logs a warning and returns on this error. After we restored the data path, A still lacked 28 files. Heartbeats looked healthy while [the independent inventory check](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/README.md) reported `tree_different` and `duet_weedduet_tree_verified 0`. This exercise does not establish the cause of the earlier partition failure.

1. Stop writes and sync on both sides. Preserve both copies and logs. Look for `replicate entry chunks`. A file present on one side may represent an intentional deletion on the other.
2. Check a closed directory against independent paths, sizes and digests. Stop if a file is absent on both sides or the copies disagree on contents. Consult a separate backup.
3. Review direction, file count and byte limits in the [`restore-missing` procedure](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/docs/operations.md). In the exercise a limit of 27 copied nothing. After a separate approval step for 28 copies from B to A in the exercise, both sides matched all 100 files. Set limits from your own inventory.
4. Resume sync and reread both copies. [Resuming writes](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) requires a separate decision.

**Reproduce this on a disposable host.** The [28-file exercise](https://github.com/fjvbn2003/weedduet/blob/17c0801a7332d27d4a3fe12bf3453699bfd77932/test/results/partial-transfer.md) was added after the prerelease. At that commit, `make partial` stops at a preview. `make partial-restore` repeats the experiment on a fresh pair and repairs only the synthetic files. These targets are absent from the `v0.1.0-rc.1` ZIP. The `bin/weedduet` client is byte-identical to the one in the ZIP.

### Comparing native SeaweedFS replication

**SeaweedFS `make compare` stops after `Both copies of base.bin matched`.** [This test revision](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/compare_volumes.py) compares a single cluster with `001` placement against two independent sites. The first match confirms the contents of one file.

On delayed scratch storage we observed just one writable volume in the [initial batch of six](https://github.com/seaweedfs/seaweedfs/blob/3.85/weed/topology/volume_growth.go#L50-L56) in 3.85. In another trial the new write timed out after 45 seconds with B down. In three trials that waited for all six volumes on both servers before stopping B, the old file was readable. The new upload returned HTTP 500 with an explicit placement error and the path remained absent. These observations give no time limit for other environments.

- A timeout, a generic 500 or a connection error leaves the write outcome unknown. Keep this experiment off production hosts.
- Isolate write traffic and [check the files and their contents against separate records](https://github.com/fjvbn2003/duet-lab/blob/main/docs/seaweed.md). [An operator decides whether to recover](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions).

### Sharing a problem

Include the project and commit, OS, runtime versions, step, expected outcome and exit code in an [issue](https://github.com/fjvbn2003/duet-lab/issues). Use a small public reproduction. Omit keys, connection strings, raw receipts, customer data and internal addresses. [Report security problems privately](https://github.com/fjvbn2003/duet-lab/blob/main/SECURITY.md).

---

[Run a pilot with your team](https://github.com/fjvbn2003/duet-lab/wiki/Pilot) · [Make a first contribution](https://github.com/fjvbn2003/duet-lab/wiki/Contributing)
