# When two clients show the same version

[한국어](identify.ko.md) · [Compare three folders](https://fjvbn2003.github.io/duet-lab/identify.html?lang=en) · [Verify a ZIP](release.md) · [Install or roll back](deployment.md)

The last shift left a folder marked `pgduet 0.1.0`. Someone put the RC2 program and SQL back in place.
There is still a file called `lib/serve.py`. **Which trial covers this folder?**

![After a partial rollback the middle folder still has lib/serve.py. Compare it with RC2 in a fresh folder.](identify.en.svg)

None of the four records covers the middle folder. Keep it intact.
Extract the verified kit into an empty folder and check again. On the right, pgduet matches both RC1 and RC2.

## Check the copy you have

On Linux or macOS, use Python 3.9 or later. Work in a **trusted Duet Lab checkout** that has `identify`.
The Lab shipped with RC1 and RC2 predates this command. Keep the checker outside any untrusted copy.

If the path is `../pgduet/bin/pgduet`, run the following command. It checks `sql/pgduet.sql` and `lib/serve.py` too.

```sh
python3 -B duet-lab identify pgduet ../pgduet --expect rc2
```

For the middle folder, the command exits with `1`. Here are the relevant lines.

```text
pgduet       No match
   rc2 · lib/serve.py (unexpected)
Shared reference None
rc2 Mismatch
```

If you have twelve separate folders with paths such as `../Duet/pgduet/bin/pgduet`, add `--checkouts`.
**Three executables distinguish RC1 from RC2.** Check clickduet, etcdduet and valkeyduet. The other nine tools match both records.

```sh
python3 -B duet-lab identify all ../Duet --checkouts
```

If all twelve programs share `../clients/bin/`, use `../clients` as the directory.
The next command requires every tool to match the files selected by this Lab.

```sh
python3 -B duet-lab identify all ../clients --expect lab --json
```

## Read the result

| Exit | Meaning | Next check |
| --- | --- | --- |
| `0` | At least one record covers all selected tools. If you used `--expect`, the named record is one of them. | Check the scope, warnings and approval record. |
| `1` | Files differ, a file is missing, there is no shared record or the requested target differs. | Check the directory layout and the differences for each tool. Hold the rollout. |
| `2` | The arguments, trial records or input prevented a comparison. | Check standard error. There is no JSON report. |

With `--json`, `matches` lists the shared records. The commits in `tools.pgduet.matches` identify the **sources used in those trials**. File contents alone cannot establish where your copy came from.
Each entry in `files` is a SHA-256 digest or `null` for an absent file. `differences` lists the paths that differ from each reference.
Without `--expect`, both `expected` and `matches_expected` are `null`.

| Reference | What it covers |
| --- | --- |
| `rc1` | [Original trial records](../examples/fieldwork.json) and [engine files](../engines.lock.json) for the first prerelease |
| `rc2` | [Client selection for the second prerelease](../examples/rc2/clients.lock.json) |
| `lab` | [Client selection in the Lab running the command](../clients.lock.json). Note the Lab commit with your results. |
| `2027-01-01` | [A separate trial on two Ubuntu machines](../examples/client-checks/2027-01-01/index.json). This record leaves the deployment selection unchanged. |

**S3 warning** · `s3_metadata` in `warnings` means your executable matches the one in RC1 and RC2.
Even with exit `0`, that program can copy objects when the server reports `x-amz-missing-meta`.
Before recovery, [compare the original checkpoint and the business ledger](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints).

## What did this check establish?

- The checker reads the listed paths twice, up to 1 MiB per file. It runs no client and makes no network requests. Unrelated files, execute permissions, server versions and stored data are outside its scope.
- Use a stationary copy under trusted parent directories. The selected folder and inspected paths must be free of symlinks. Two reads cannot detect every concurrent change.
- The [browser check](identify.html?lang=en) reads one executable. You can open `docs/identify.html` offline. The links in a result open the source commits on GitHub.
- Verify [build provenance](release.md) and [deployment records on both hosts](deployment.md) separately. File matches cannot authorize installation, prove service health or approve a writer switch. Keep both nodes in place. An operator must verify isolation of the old writer and reconcile the data before deciding how to recover.
