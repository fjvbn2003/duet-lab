# Install and roll back the Duet clients

[한국어](deployment.ko.md) · [Build an offline archive](bundle.md) · [Choose a tool](compare.md) · [Practice a handover](manual.md)

`deploy` selects **local client files** for one account. It leaves servers, data, schema, replication, routing and running jobs alone. Keep the service on two nodes, A and B. Stop the rollout if their state is uncertain. An operator decides how to recover after isolating the old writer and reconciling missing, duplicate and ambiguous requests.

**Using s3duet from RC1 or RC2?** Object data can match even when metadata such as a store number is missing. [Check the original record before recovery](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints).

**Which copy do I have?** The [release download](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)
is RC2. Use its [installation guide](https://github.com/fjvbn2003/duet-lab/blob/v0.1.0-rc.2/docs/deployment.md)
for that ZIP. The upgrade below uses a [build from a reviewed main commit](bundle.md#build-the-whole-zip).
Keep each ZIP with its Lab and approval record.

**Only have a folder?** [Compare client files offline](identify.md) with `identify` from a trusted Lab checkout. For example, pgduet from RC1 and RC2 shares the same files. The ClickHouse, etcd and Valkey programs distinguish those two kits.

**Why are there two Valkey commits?** Look in `Duet/duet-lab` inside the ZIP you received.
[RC2’s `clients.lock.json`](../examples/rc2/clients.lock.json) selects `16e3d9c` for `valkeyduet`.
The same ZIP’s `engines.lock.json` records `4960316` for the original experiment and pins the Valkey image.
Match client files to the `clients.lock.json` from that kit. [Verify the kit](bundle.md) before staging it.

## Check the proxy separately

The RC2 ZIP has no HAProxy configuration. If a ZIP built from `main` includes
`examples/routing/haproxy.cfg`, check where it sends clients.

| What you see | If A goes away |
| --- | --- |
| Two `server` lines, one marked `backup` | A healthy B can receive traffic without a separate decision. |
| A single destination, `approval.lua` and `lua.duet-approved` | A detected failure closes the route. It waits for fresh approval even after both servers recover. |

The new kit keeps `test/routing-automatic.cfg` only to reproduce older tests.
Updating or rolling back the clients with `deploy` leaves a running proxy and
database grants untouched. Check the ports and conditions for [PostgreSQL](https://github.com/fjvbn2003/pgduet/blob/main/docs/routing.md#haproxy) and [SeaweedFS](https://github.com/fjvbn2003/weedduet/blob/main/docs/routing.md#haproxy).
[Rehearse the decision](../examples/approved_route/README.md) and check for clients that can write directly.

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

### Why did only 11 tools pass when all 12 trials matched?

If `doctor --help` lists `--all`, check every profile from `Duet/duet-lab`. RC1 and RC2 lack this option. For a single tool, use `--tool` as shown above.

```sh
python3 -B duet-lab doctor --all --evidence ..
```

On a Mac without `psql` on the search path, three lines explained the result.

```text
Local checks passed 11/12
Archived trials matched 12/12
pgduet        Check · psql
```

Checking the files against the archived trials takes no PostgreSQL connection. To use `pgduet` here, put `psql` on the path and repeat the check with `--tool pgduet`. For the SQLite exercise, `--tool sqliteduet` is enough.

- Choose either `--all` or `--tool`. Omit both to check SQLite alone. Exit 0 means every requested check passed. Exit 1 means at least one needs attention. Conflicting options return 2.
- Add `--json` to see `["psql"]` in `tools.pgduet.missing`. The top-level `ready` covers the whole request. `tools.pgduet.ready` covers that tool alone.
- With `--evidence`, an `evidence` entry in `missing` means the tool files or trial could not be verified. A `duet-tools.tar` entry means archive verification failed first, so the trial checks were skipped. In either case the `evidence` field is `null`. Without `--evidence` the field is absent.

## Before using real services

Check individual tools with e.g. `python3 -B duet-lab doctor --tool pgduet`. It verifies the complete archive and the basic local prerequisites without invoking external programs or contacting a server. Check external program versions, access, ports, disk space and restore procedures separately.

| Tool | What to prepare |
|---|---|
| pgduet | Bash, psql, two PostgreSQL 16+ servers configured for logical replication. Schema copying also needs pg_dump |
| mariaduet, valkeyduet, clickduet, weedduet, etcdduet | For local startup, Docker or Podman, reviewed service images and private connectivity. Certificate generation with etcdduet needs openssl |
| gitduet | Git 2.39+ and access to both repositories |
| sqliteduet | Python with SQLite and space for separate copies in writable directories |
| couchduet, natsduet, s3duet, ociduet | Two endpoints, credentials, trusted TLS configuration and tool-specific permissions |

### After an etcd space alarm

Both RC2 and the [pinned tools](../clients.lock.json) write a marker during `etcdduet status`.
In the [RC2 trial](cases/etcdduet.html#etcd-space) two commands succeeded while the learner’s file exceeded its quota.
Even at zero lag, keep writes paused until you have checked both file sizes, alarms and the last acknowledged order.

### Record acceptance and replication separately

[Valkey accepted 208](cases/valkeyduet.html#replica-window), but B never saw it.
The `--require-replica` setting allowed more writes for a while after the cut. Record the request ID,
A’s reply, the result of any `WAIT` on that connection and the values read on each side.
Hold automatic retries and promotion if either copy is missing or they disagree.

### Before relying on last night’s archive

[Simulate losing the closing file](cases/s3duet.html#saved-invoice) on both sides and `verify` passes.
Keep the reviewed `standby_sha256` separately at closing time and [check B against that value](validation.md#saved-invoice).
Hold the switch if metadata is incomplete or the closing ledger disagrees.

### Before replacing Git refs

[Find the original 700](cases/gitduet.html#saved-refs) uses standalone `gitduet` 18b6ed22.
Keep the installed clients intact. [Repeat the restore in an empty repository](validation.md#saved-refs).
If the earlier approval matters, retain the originals until you have checked the old IDs, tag target and annotation.

### The container is up. Can I move to the next host?

On one ClickHouse host we saw `Up` in Podman while the server was still
starting. First check whether the local server answers. Then check the peer
and replication with `clickduet check --json`. Before opening traffic,
pause writes and DDL, [compare the required tables](https://github.com/fjvbn2003/clickduet/blob/main/docs/operations.md#verify-the-expected-tables)
and reconcile accepted requests. If any step is inconclusive, stop here.
Changing the client on the second host will not fix missing rows.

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

These examples use the full twelve-tool tar. On each host, work in `Duet/duet-lab` from the new kit. Set `APPROVED_SHA256` to the digest of **duet-tools.tar** from an independent review. Compare it with `examples/duet-tools.sha256`. The ZIP has a different digest.

### First installation

Choose a fresh private path owned by your account. `stage` checks the file list, hashes, permissions and canonical tar format, then unpacks the tools. The selection stays at `none` until you use `switch --apply`.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy stage --root "$root" ../duet-tools.tar --expect-sha256 "$pin"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin"
)
```

Look for the tools you need under `Added`. Stop if you see unfamiliar paths or an active selection. To stage a [smaller archive](bundle.md), use its own digest and the same `--tool` list used to build it.

## Apply to one host at a time

**For a first installation only**, run this after reviewing the plan. The last line prints the PostgreSQL tool version.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin" --apply
  tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin")
  printf '%s\n' "$tools"
  "$tools/bin/pgduet" --version
)
```

RC2 and the build we tested both printed `pgduet 0.1.0`. Check the **64 hex digits at the end
of the path** printed just above it. If the approved tar is not active,
`deploy path` fails without printing a path. Stop and compare the `active`
field from `deploy status --json` with the change record.

`path` returns an absolute directory once it verifies the active files against the approved digest. Resolve it once per job. A later switch leaves the files at that path intact. The commands leave `PATH` and system files alone. Native Windows shells, shared filesystems and multi-user installations are outside the tested scope.

The same version string can hide a change in the available checks. In the verified directory,
look for `--check-drain` in `bin/pgduet --config /dev/null check --help`.
RC2 predates this option. See [the late order](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.md) for a query to count
sessions on each side.

For MariaDB, look for `--check-xa` in `bin/mariaduet check --help`.
RC2 also predates this option. [Follow one order on two servers](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en)
and [read the check results](https://github.com/fjvbn2003/mariaduet/blob/main/docs/xa.md).

### Both servers print the same version. Why stop?

The handover says B was updated first. A and B both print `pgduet 0.1.0`.
You would see the same output if both hosts still used the old kit.
Compare **each selection with the tar approved for this change**.

`deploy compare` was added after RC2. Run it in `Duet/duet-lab` from a `main` build that includes the command.
Start with [A](../examples/deploy-compare/a.json) and [B](../examples/deploy-compare/b.json).
These are separate `deploy status --json` exports from two test hosts.
Use the independently reviewed digest of the new `duet-tools.tar` for `APPROVED_SHA256`.

```sh
python3 -B duet-lab deploy compare ../duet-tools.tar \
  --expect-sha256 "${APPROVED_SHA256:?approved tar digest required}" \
  --a examples/deploy-compare/a.json --b examples/deploy-compare/b.json --json
```

Expect **exit code 1** for these examples. Only B matches the new kit. A lacks `lib/serve.py`
and has different contents at 13 other paths. Try [steps 2 and 4 in the diagram](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Client-rollout).
Switching B first on the way up and rolling A back first give identical reports.

| Exit | Question | What to check |
| --- | --- | --- |
| 0 | Do both reports match? | `matches_expected` is true. Check running processes, replication and write permissions separately. |
| 1 | Does either report differ? | Read `active`, `missing_files`, `extra_files` and `changed_files` under `nodes.a` and `nodes.b`. The reports may still have `reports_agree` set to true. |
| 2 | Did the comparison fail to run? | An input was rejected. There is no result JSON. Check the tar, approved digest and original status exports. |

For a real check, connect to each host separately and confirm the account and installation path.
Run this on each host. It prints the path of the private report only on success. Stop if no path appears.
Output from `stage` and `switch` is rejected.

```sh
(
  umask 077
  dir=$(mktemp -d "$HOME/duet-status.XXXXXXXX") || exit 2
  python3 -B duet-lab deploy status --root "$HOME/duet-clients" --json > "$dir/status.json" &&
    printf '%s\n' "$dir/status.json"
)
```

Transfer the two reports through a trusted channel and use their paths in `--a` and `--b`.
The limit is 16 KiB each. Symlinks and two paths pointing at the same file are rejected.
A copy of yesterday’s report could still parse correctly. Record **where and when** you collected each file.
The reports contain no host identity or capture time.

Compare **the same two reports** with RC2. Keep using the new Lab.
Set `RC2_TAR` to the path of the verified RC2 tar and `PREVIOUS_SHA256` to its approved digest.

```sh
python3 -B duet-lab deploy compare "${RC2_TAR:?verified RC2 tar required}" --rc2 \
  --expect-sha256 "${PREVIOUS_SHA256:?approved RC2 digest required}" \
  --a examples/deploy-compare/a.json --b examples/deploy-compare/b.json --json
```

The exit code is still 1. This time only A matches, and B lists `lib/serve.py` in `extra_files`.

For a subset tar, name every tool it contains, for example `--tool pgduet --tool sqliteduet`.
This check reads files offline without extracting them or changing an installation.
Consult the change log before touching the other host. The output grants no permission to move writes.

### What if both files came from A?

The handover folder has `a.json` and `b.json`. Both match the approved archive.
Nobody logged into B. Someone saved A’s report under both names. A plain `deploy compare` cannot tell those copies apart.

Use `deploy capture` and `deploy compare-signed` to check **two different signing keys and one fresh request**.
Both commands and the walkthrough arrived on `main` after RC2. The signed workflow uses a different format from `status`.
Try [the walkthrough](../examples/signed_rollout.py) in `Duet/duet-lab` from the new kit.
It needs the full tar and [OpenSSH signing and verification](https://man.openbsd.org/ssh-keygen).
It creates two temporary installations and two disposable keys, then removes them on exit. It makes no network connections.

```sh
python3 -B examples/signed_rollout.py ../duet-tools.tar \
  "${APPROVED_SHA256:?approved tar digest required}"
```

| Step | Comparison exit | What did the check establish? |
| --- | ---: | --- |
| Select the new tools on B only | 1 | Only B matches. |
| Select them on A and collect both reports under a new request | 0 | Both match. |
| Use the second pair of reports for a third request | 2 | The request differs. |
| Copy A’s report and signature over B’s copies | 2 | There is no verified observation from B. |

The four numbers are exit codes from the comparisons. The walkthrough exits 0 when it sees all four expected outcomes.

#### Start on the review machine

1. Give A and B separate signing keys. In this example the reviewer obtained each public key independently
   and saved it as `$HOME/duet-trust/a.pub` or `b.pub`. Never trust a key simply because it arrived with a report.
   Supply one plain OpenSSH public key per file. The verifier accepts Ed25519, ECDSA and RSA.
2. Record the accounts, installation paths, pair name and approved tar digest.
   The pair in this exercise is `orders`. Generate and record a **fresh value for every collection**.

```sh
REQUEST=$(python3 -c 'import secrets; print(secrets.token_hex(32))') &&
  printf '%s\n' "${REQUEST:?new request required}"
```

#### Collect on A and B

Give both hosts the **same** value and set `REQUEST` on each one.
As the installation owner, set `NODE` to `a` on A and `b` on B.
Set `SIGNING_KEY` to the path of that host’s signing key. Check the account and installation path first.

```sh
file=
case "${NODE-}" in
  a|b)
    dir=$(mktemp -d "$HOME/duet-report.XXXXXXXX") &&
      python3 -B duet-lab deploy capture --root "$HOME/duet-clients" \
        --pair orders --node "$NODE" --challenge "${REQUEST:?use the recorded request}" \
        > "$dir/$NODE.json" &&
      cat "$dir/$NODE.json" &&
      file="$dir/$NODE.json"
    ;;
  *) printf '%s\n' 'Set NODE to a or b.' >&2; false ;;
esac
```

Read the pair, node, challenge, `observed_at` (Unix seconds), active archive and file list.
Stop if the node or request belongs to another collection. After reviewing the output, sign it in the same shell.

```sh
ssh-keygen -Y sign -n duet-client-status@fjvbn2003.github.io \
  -f "${SIGNING_KEY:?local signing key required}" "${file:?review the local record first}"
```

Transfer just the JSON file and its adjacent `.sig` from each host into a new private directory on the review machine.
Keep each private key on its host. Reformatting JSON or changing line endings invalidates the signature.

#### Compare on the review machine

Set `REPORTS` to the directory holding those four files. Use the original `REQUEST` from the reviewer’s record.
Here a report may be up to 300 seconds old at the end of verification. Choose your own limit and synchronize the three clocks.

```sh
python3 -B duet-lab deploy compare-signed ../duet-tools.tar \
  --expect-sha256 "${APPROVED_SHA256:?approved tar digest required}" \
  --a "${REPORTS:?private folder required}/a.json" --b "${REPORTS:?private folder required}/b.json" \
  --a-key "$HOME/duet-trust/a.pub" --b-key "$HOME/duet-trust/b.pub" \
  --pair orders --challenge "${REQUEST:?use the recorded request}" \
  --max-age-seconds 300 --json
```

If you maintain a revocation list, pass an independently supplied public key list or OpenSSH KRL with `--revoked-keys`.
For an RC2 target, use the new Lab, add `--rc2` and change both the archive and its digest.
For a subset, list every included tool with `--tool`.

- **0 or 1** means both signatures verified. Look at the fingerprints in `nodes.a.signer` and `nodes.b.signer`,
  the `age_seconds` values and the file differences. Two identical reports still give 1 if they miss the approved target.
- **2** means there is no verdict or JSON output. Check the keys, signatures, pair, node, request and clock.
  Future times, expired reports and a shared key are rejected. Keep the signed check in place while investigating.

**A signer can sign a file collected elsewhere.** Reusing a challenge can admit an earlier report within the time limit.
The command keeps no history of requests. The selection could have changed since collection, or an existing process could
still be using old files. Check both live paths, replication and write access before acting. Authorize any writer change separately.

### Updating an existing installation

[![A runs RC2 and B runs the new tools at both steps 2 and 4. Check the log for the direction of travel.](rollout.en.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Client-rollout)

Follow the [five steps](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Client-rollout) to see what happens if only B has switched. Set `PREVIOUS_SHA256` to the previously approved tar digest and `APPROVED_SHA256` to the new one. When both hosts run clients, start on B.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  old="${PREVIOUS_SHA256:?previously approved tar digest required}"
  test "$old" != "$pin"
  python3 -B duet-lab deploy stage --root "$root" ../duet-tools.tar --expect-sha256 "$pin"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy switch --root "$root" --from "$old" --to "$pin"
)
```

Compare `active` in the status output with your previous approval. `Changed files` lists paths with different contents. `Added files` and `Removed files` include supporting files as well as executables. Moving from RC2 to this kit adds `lib/serve.py`. The `file_sha256` field describes the active selection.

**After approving the plan on B**, run this in the same directory. Check roles, data and replication before reviewing the plan on A. Each host switches independently.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  old="${PREVIOUS_SHA256:?previously approved tar digest required}"
  test "$old" != "$pin"
  python3 -B duet-lab deploy switch --root "$root" --from "$old" --to "$pin" --apply
  tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin")
  printf '%s\n' "$tools"
  "$tools/bin/pgduet" --version
)
```

## Roll back or recover after an interruption

**Use the new kit’s Lab for rollback too.** The RC2 reader cannot verify an installation containing the new `lib/serve.py`. Keep the previous version staged in the same root. Leave both digest variables set as they were for the update.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  old="${PREVIOUS_SHA256:?previously approved tar digest required}"
  test "$old" != "$pin"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy switch --root "$root" --from "$pin" --to "$old"
)
```

Check that the plan goes from the new digest to the previous one. Removing `lib/serve.py` from the selection means the RC2 PostgreSQL tool cannot serve the new probes. Check proxy compatibility and monitoring first. Consult the change log and roll back the last host you switched.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  old="${PREVIOUS_SHA256:?previously approved tar digest required}"
  test "$old" != "$pin"
  python3 -B duet-lab deploy switch --root "$root" --from "$pin" --to "$old" --apply
  tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$old")
  printf '%s\n' "$tools"
  "$tools/bin/pgduet" --version
)
```

- Applying a change that drops tools requires `--allow-remove`. Review the list and impact first. The same applies to `--to none`. Files stay in place.
- After a lost connection or interrupted command, check `status` and resolve `path` against the expected digest. A failed response can follow a successful switch. Avoid blindly retrying the previous `--from`.
- Use a private local directory with a trusted parent and trusted account. Cooperating Duet commands coordinate with `flock` and replace one `ACTIVE` file. `status` checks internal consistency only. Retain independent approval records.
- If an installation is incomplete, linked, tampered with or has changed permissions, preserve evidence and start in a fresh root from trusted originals. Keep the previous archive with its matching Lab checkout. A rollback leaves any previous database changes in place.

### No output after a switch

[Both VMs started on RC2](../examples/switch-output.json). We used Lab `20b296a1` with `python3 -u` for unbuffered output.
[See if you can tell which host switched](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Switch-output).

| First trial | `switch` exit | First 8 digits of `active` from `status` | `path` against the target tar |
| --- | --- | --- | --- |
| Another operation held the lock on A | 1 | `49cd6b6b` · RC2 | No path, exit 1 |
| The pipe reader on B had closed | 1 | `18df762c` · new clients | Printed directory, exit 0 |

We swapped the two conditions and only A switched the second time.
The older Lab reported `Broken pipe`. The new Lab stops before applying if its standard output stream is absent or already closed.
If writing or flushing the result fails, it prints `Switch output failed` on standard error.
You might miss that warning if the terminal disconnects.

**Do not repeat the update.** Wait for other operations to finish. Use a working terminal, the same Lab, account and installation root.
The example uses the default location from this guide.
Set `APPROVED_SHA256` to the **full 64-digit digest** of the target tar from an independent change record.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin"
)
```

Stop if `status` fails. Otherwise compare `active` with the change record.
A successful `path` confirms the selected client directory at that moment.
If results differ or output is missing, save both hosts’ records and errors. Hold the rollout.
For an interrupted rollback use the rollback target’s digest. Check database write access and replication separately.

## What the two-VM trial covered

### From RC2 to the new kit

Compare the second and fourth entries in `selections` in the
[two-VM record](../examples/upgrade-rc2.json). Both read `["RC2", "candidate"]`.
The preceding step tells you which way the change was going.

| Step | A | B | What we checked |
|---|---|---|---|
| 1 | RC2 | RC2 | Both hosts verified all 12 tools. Staging the new files left both paths alone. |
| 2 | RC2 | New | A took a snapshot before accepting order 43. B restored just 42. Offering that snapshot for the next request created no file. |
| 3 | New | New | A took a fresh snapshot. B restored both 42 and 43. |
| 4 | RC2 | New | We rolled A back. Updating A here would undo that rollback. |
| 5 | RC2 | RC2 | We rolled B back and restored the snapshot from step 3 to a new file. Both orders were there. |

SQLite returned `ok` on all three restores, including the one missing order 43.
Keep the application's receipts so you can compare them with the restored orders.

We used an unprivileged account on two Ubuntu 24.04.5 guests. The install and
restore processes had only loopback. We transferred the sample snapshots over SSH.
Each guest checked 18 reports in RC2 and 23 in the new kit. Both rejected a wrong
tar digest, a symlink to the tar and a repeated switch with a stale `--from`.

**Does a 200 from `/state` mean we can write?** We ran the installed `pgduet serve`
without a database connection. It returned 200 from `/state` with diagnostics,
and 503 from `/writer` and `/health`.
[See what each endpoint checks](https://github.com/fjvbn2003/pgduet/blob/main/docs/routing.md).
We left database server versions and roles alone in this trial.

### Earlier Valkey trials

We used a Valkey pair on Rocky Linux 9.8 with rootless Podman 5.8.2. With networking disabled for the install processes, we changed from a Valkey-only client set to the full set, rolled back and reselected the full set. Process start times and roles stayed the same. B rejected writes. We paused changes during a detected replication break. After recovery both hosts returned all four confirmed writes. The two selections shared the same Valkey executable. Server upgrades and availability guarantees are outside this test.

In a [second trial](../examples/client-rollout.json) the executable changed too.
We reconstructed a single-tool archive of the [previous Valkey client](https://github.com/fjvbn2003/valkeyduet/commit/f36d59b4b10acf3c9afdd6869ef35bf2e8fd3156)
using [earlier test pins](https://github.com/fjvbn2003/duet-lab/blob/f545b85935e4eaf19bf85cb33cf60a80e7198e6a/examples/fieldwork.json).
This was a test fixture. We installed it first, switched B then A to the full kit with the [client used in that trial](https://github.com/fjvbn2003/valkeyduet/commit/49603164562df1a22ace9bb188bbe26217671e5a),
broke and restored replication, then rolled back and reselected in the same order.
At every connected step we ran `verify` on each node and checked the selected executable hashes,
roles and server processes. B rejected writes throughout.

### Upgrading both clients from RC1

In the [two-host upgrade trial](../examples/upgrade-rc1.json) two Ubuntu 24.04 guests started with the [RC1 tar](../examples/fieldwork.sha256). The operator staged [the RC2 archive](../examples/rc2/duet-tools.sha256) on both guests, previewed each change and selected B, then A. Only `bin/clickduet`, `bin/etcdduet` and `bin/valkeyduet` changed. The installer ran as an ordinary user with only a loopback interface. The test controller carried the synthetic SQLite stream between hosts over SSH.

| A tools | B tools | Observation |
|---|---|---|
| RC1 | RC2 | Both orders were acknowledged on A. The first snapshot predated order 43. B verified the snapshot and restored only 42. Reusing it for a new request published no file. |
| RC2 | RC2 | B restored 42 and 43 from a fresh snapshot. |
| RC1 | RC1 | After rolling back A and then B, a new restore of the second snapshot still returned both orders. |

Both guests rejected a wrong digest, a tar from the wrong build, a stale switch, an inactive path, an altered trial report and a modified staged program. SQLite client bytes stayed identical throughout. This exercise checks tool selection and file recovery. It cannot establish database upgrade compatibility, write ownership or the retention of real customer requests.
