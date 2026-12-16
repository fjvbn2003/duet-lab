# Install and roll back the Duet clients

[한국어](deployment.ko.md) · [Build an offline archive](bundle.md) · [Choose a tool](compare.md) · [Practice a handover](manual.md)

`deploy` selects **local client files** for one account. It leaves servers, data, schema, replication, routing and running jobs alone. Keep the service on two nodes, A and B. Stop the rollout if their state is uncertain. An operator decides how to recover after isolating the old writer and reconciling missing, duplicate and ambiguous requests.

## First download

1. Choose `Duet-offline.zip` on the [download page](https://fjvbn2003.github.io/duet-lab/download.html?lang=en). The automatically generated source archives omit the twelve other repositories and `duet-tools.tar`. [Verify provenance and checksums](release.md) before extracting into a fresh directory.
2. Open `Duet/START.en.html` in a browser to explore six offline pages. They make no service connections.
3. From `Duet` on Linux or macOS, run the following with Python 3.9+ and its SQLite 3.31+ module. No administrator access, pip, containers or internet connection required.

```sh
python3 -B duet-lab/duet-lab doctor --evidence . &&
python3 -B duet-lab/duet-lab demo
```

The exercise writes order 42 to a temporary database and runs the actual `sqliteduet` client. It adds order 43 after the first snapshot. The first restore returns only 42. A new request rejects that snapshot. A second backup and restore returns both orders. A normal exit removes the temporary key and databases. The exercise runs on one host. It does not test transport across machines.

From a Git checkout of Duet Lab alone, use `python3 -B duet-lab demo --fetch` to download and hash-check just the pinned SQLite client before execution. Both `demo` and `doctor` normally look for `duet-tools.tar` alongside the Duet Lab directory. Use `--archive FILE` to specify another location.

## Check the record behind one tool

For kits that list `--evidence` under `doctor --help`, run `cd duet-lab` from the `Duet` folder above. Use `Duet/duet-lab` for the remaining steps. The argument `..` selects the extracted `Duet` folder. The command reads local files and never executes the client. RC1 predates this option. Use its [versioned guide](https://github.com/fjvbn2003/duet-lab/blob/v0.1.0-rc.1/docs/deployment.md) and keep the matching checkout.

```sh
python3 -B duet-lab doctor --tool sqliteduet --evidence ..
```

Look for **Matched archived two-guest trial**, a timestamp, a tool commit and the hashes of the files compared. **Local checks passed** means the basic local prerequisites were present too. To record the result for a review, add `--json`. Replace `sqliteduet` with another tool to check its program and reports, including restart observations for the six replication tools.

| Observation | Action |
|---|---|
| An archive or evidence check fails | Stop. Verify the original download and unpack the whole kit in a new directory. Do not mix builds. |
| Evidence matches and a prerequisite is missing | Install the named dependency, then repeat the same check. |
| Both checks pass | Rehearse a restore in isolation. The result covers the selected files and archived test. Check the full ZIP separately. |

The test records what happened with synthetic data at the displayed time. It cannot confirm current server health, client receipts or permission to resume writes.

## Before using real services

Check individual tools with e.g. `python3 -B duet-lab doctor --tool pgduet`. It verifies the complete archive and the basic local prerequisites without invoking external programs or contacting a server. Check external program versions, access, ports, disk space and restore procedures separately.

| Tool | What to prepare |
|---|---|
| pgduet | Bash, psql, two PostgreSQL 16+ servers configured for logical replication. Schema copying also needs pg_dump |
| mariaduet, valkeyduet, clickduet, weedduet, etcdduet | For local startup, Docker or Podman, reviewed service images and private connectivity. Certificate generation with etcdduet needs openssl |
| gitduet | Git 2.39+ and access to both repositories |
| sqliteduet | Python with SQLite and space for separate copies in writable directories |
| couchduet, natsduet, s3duet, ociduet | Two endpoints, credentials, trusted TLS configuration and tool-specific permissions |

### If a copy stops partway through

Stop retries. Preserve the last verified copy, its approved digest and the failure log.
Check free bytes and free file entries (inodes) on B **and** in the process's temporary
directory (`TMPDIR` if set). Check quotas too. A successful retry can leave old temporary files.

| Observation | What to do before another attempt |
| --- | --- |
| `sqliteduet check` reports `receipt_invalid` | Check the path, key and original challenge. Preserve partial files. Verify the previous snapshot with its own receipt and restore to a fresh path. Compare orders with the application log. |
| `gitduet apply` failed | Stop other writers and review object storage. Run `gitduet audit` against the previously approved checkpoint, then compare A and B with `gitduet check`. Review a fresh plan before applying. |
| `retained_refs` remains after a successful apply | Check which branches or tags exist only on B. Decide whether each deletion on A was intentional. Keep B's copy while investigating. |

[See the disk limits, observed leftovers and recovery checks](validation.md#when-the-disk-fills-up).
Do not delete a file based only on its name or switch traffic while requests remain unaccounted for.

## Review a change

Run from `Duet/duet-lab`. Set `APPROVED_SHA256` from a separate review of the tar archive for this release. Compare it with `examples/duet-tools.sha256`. Keep the approval outside the downloaded files.

```sh
root="$HOME/duet-clients"
pin="${APPROVED_SHA256:?approved tar digest required}"
python3 -B duet-lab deploy stage --root "$root" ../duet-tools.tar --expect-sha256 "$pin"
python3 -B duet-lab deploy status --root "$root" --json
python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin"
```

Choose an unused directory name. `stage` verifies this checkout's exact file list, hashes, modes and canonical tar format. The first selection is `none`. Staging again verifies the existing files without overwriting them. For a [smaller archive](bundle.md), specify the same `--tool` list and its own digest when staging. `switch` only prints a plan by default. `Changed files` lists modified programs and SQL shared by both versions. In `--json` output, `file_sha256` reports the currently selected file hashes.

## Apply to one host at a time

```sh
python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin" --apply
tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin") || exit 1
"$tools/bin/pgduet" --version
```

`path` prints an absolute directory only after verifying the active selection against the approved pin. Resolve once per job. A later switch leaves the earlier path pointing at the same programs and SQL. The commands leave `PATH` and system files unchanged. Native Windows shells, shared filesystems and multi-user installation are outside the tested scope.

To update, use the new release's Lab to stage the new archive. Set `--from` to the recorded old digest and `--to` to the new digest. Review the plan and changes before adding `--apply`. If both nodes run clients, start on B. Proceed to A only after checking roles, data and replication. Each host switches independently.

## Roll back or recover after an interruption

```sh
old="${PREVIOUS_SHA256:?previously approved tar digest required}"
python3 -B duet-lab deploy switch --root "$root" --from "$pin" --to "$old"
python3 -B duet-lab deploy switch --root "$root" --from "$pin" --to "$old" --apply
python3 -B duet-lab deploy status --root "$root" --json
```

- Applying a change that drops tools requires `--allow-remove`. Review the list and impact first. The same applies to `--to none`. Files stay in place.
- After a lost connection or interrupted command, check `status` and resolve `path` against the expected digest. A failed response can follow a successful switch. Avoid blindly retrying the previous `--from`.
- Use a private local directory with a trusted parent and trusted account. Cooperating Duet commands coordinate with `flock` and replace one `ACTIVE` file. `status` checks internal consistency only. Retain independent approval records.
- If an installation is incomplete, linked, tampered with or has changed permissions, preserve evidence and start in a fresh root from trusted originals. Keep the previous archive with its matching Lab checkout. A rollback leaves any previous database changes in place.

## What the two-VM trial covered

We used a Valkey pair on Rocky Linux 9.8 with rootless Podman 5.8.2. With networking disabled for the install processes, we changed from a Valkey-only client set to the full set, rolled back and reselected the full set. Process start times and roles stayed the same. B rejected writes. We paused changes during a detected replication break. After recovery both hosts returned all four confirmed writes. The two selections shared the same Valkey executable. Server upgrades and availability guarantees are outside this test.

In a [second trial](../examples/client-rollout.json) the executable changed too.
We reconstructed a single-tool archive of the [previous Valkey client](https://github.com/fjvbn2003/valkeyduet/commit/f36d59b4b10acf3c9afdd6869ef35bf2e8fd3156)
using [earlier test pins](https://github.com/fjvbn2003/duet-lab/blob/f545b85935e4eaf19bf85cb33cf60a80e7198e6a/examples/fieldwork.json).
This was a test fixture. We installed it first, switched B then A to the full kit with the [new client](https://github.com/fjvbn2003/valkeyduet/commit/49603164562df1a22ace9bb188bbe26217671e5a),
broke and restored replication, then rolled back and reselected in the same order.
At every connected step we ran `verify` on each node and checked the selected executable hashes,
roles and server processes. B rejected writes throughout.

### Upgrading both clients from RC1

In the [two-host upgrade trial](../examples/upgrade-rc1.json) two Ubuntu 24.04 guests started with the [RC1 tar](../examples/fieldwork.sha256). The operator staged [this archive](../examples/duet-tools.sha256) on both guests, previewed each change and selected B, then A. Only `bin/clickduet`, `bin/etcdduet` and `bin/valkeyduet` changed. The installer ran as an ordinary user with only a loopback interface. The test controller carried the synthetic SQLite stream between hosts over SSH.

| A tools | B tools | Observation |
|---|---|---|
| RC1 | New | Both orders were acknowledged on A. The first snapshot predated order 43. B verified the snapshot and restored only 42. Reusing it for a new request published no file. |
| New | New | B restored 42 and 43 from a fresh snapshot. |
| RC1 | RC1 | After rolling back A and then B, a new restore of the second snapshot still returned both orders. |

Both guests rejected a wrong digest, a tar from the wrong build, a stale switch, an inactive path, an altered trial report and a modified staged program. SQLite client bytes stayed identical throughout. This exercise checks tool selection and file recovery. It cannot establish database upgrade compatibility, write ownership or the retention of real customer requests.
