# Bring the tested tools into a restricted network

[한국어](bundle.ko.md) · [Client revisions](../clients.lock.json) · [Two-guest trials](../examples/client-trials.json) · [Full archive SHA-256](../examples/duet-tools.sha256) · [Recovery drill](manual.md)

Use an approved copy of Duet Lab on Linux or macOS with Python 3.9 or newer. Keep the same reviewed commit on both sides of the transfer. Before selecting it, review the [client files](../clients.lock.json) and [service images](../engines.lock.json). The bundle includes twelve command-line tools, PostgreSQL SQL, their license, a source manifest and `SHA256SUMS`. It excludes Duet Lab itself, service images, credentials and system dependencies. No root access is needed to prepare the tools.

### Which inputs does this build use?

- **Current kit.** `clients.lock.json` identifies every program, the PostgreSQL SQL file and the raw reports by SHA-256. The ZIP build recomputes [the measured values](../examples/client-trials.json) from all twelve source trees. Check [one tool offline](deployment.md#check-the-record-behind-one-tool) before staging it.
- **New drills.** `run`, `restore` and new receipt comparisons use the selected clients and the image digests in `engines.lock.json`. For a tar-only delivery, use `bundle verify`. The tar omits the source trees and trial reports.
- **Earlier measurements.** [Field guide](../examples/fieldwork.json) entries, the [RC1 digest](../examples/fieldwork.sha256) and schema 1 receipt comparisons refer to the original inputs. Keep the earlier checkout with that archive for replay. Never copy a newer executable over an older installation.

## 1. Get or rebuild the archive

Choose a successful [main CI run](https://github.com/fjvbn2003/duet-lab/actions/workflows/ci.yml?query=branch%3Amain) for your approved commit. Download `duet-tools.tar` from Artifacts. [GitHub requires sign-in and read access](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts). The workflow requests 30 days of retention. Alternatively, run the following commands in your trusted Duet Lab checkout. Use a new file name. `--fetch` contacts GitHub and downloads only the selected first-party files.

```sh
./duet-lab bundle build --fetch --out duet-tools.tar --json
```

An offline builder can use `--checkouts /reviewed` instead of `--fetch`. The directory contains `/reviewed/pgduet/bin/pgduet`, `/reviewed/pgduet/sql/pgduet.sql` and the equivalent `bin/` files from the other projects. The builder checks the exact file contents against this checkout. Local branch names and unrelated files are ignored. It neither packages nor executes the checkout’s tests.

## 2. Verify, unpack and recheck

Transfer the archive to a protected directory. On the receiving host get the expected digest from an **independently trusted** copy of the reviewed commit. Never approve a digest just because it arrived with the archive. Here `examples/duet-tools.sha256` is in that trusted checkout. A hash establishes byte equality with that record. It cannot establish who authorized the record.

Run these commands from the trusted checkout in one shell. Adjust the archive path if needed. Choose a fresh destination in a private parent directory.

```sh
set -eu
umask 077
pin=$(awk 'NR == 1 {print $1}' examples/duet-tools.sha256)
tools="$HOME/duet-tools-$pin"
./duet-lab bundle verify duet-tools.tar --expect-sha256 "$pin"
./duet-lab bundle unpack duet-tools.tar --expect-sha256 "$pin" --directory "$tools"
./duet-lab bundle verify "$tools" --expect-sha256 "$pin"
"$tools/bin/pgduet" --version
```

The verifier checks the specific file set, sizes, contents, permissions and canonical uncompressed tar bytes. It reads bounded entries against the trusted file list and never invokes a general archive extractor. The unpacker verifies a private temporary directory before publishing to a new name. It refuses existing paths. An error at the final filesystem operations may leave an empty or complete directory. Stop on any failure and use a fresh path for retry. Keep the parent directory private during the entire operation.

The directory is private to its owner. Commands have mode `0700` and other files `0600`. Extra files, links, edits or changed permissions cause verification to fail. Keep logs, data and credentials elsewhere. Record the commit and expected digest. Several revisions may print the same `--version`.

## 3. Rehearse an outage without downloading clients

For real operations, read the chosen tool’s [tested guide](compare.md) and provision its runtime first. Examples include Bash and PostgreSQL client tools for pgduet, Python for the other tools and Git 2.39+ for gitduet. The following lab exercise needs a dedicated local Docker host. Preload and verify exact [image references](../engines.lock.json) on that host. Keep external access blocked if the environment requires it.

```sh
./duet-lab run valkey --bundle-dir "$tools" --expect-sha256 "$pin" --json cut.json
./duet-lab restore valkey --bundle-dir "$tools" --expect-sha256 "$pin" --json restored.json
```

Replace `valkey` with another replication engine or `all`. Before creating any pair the lab rechecks the bundle directory, holds the verified bytes in memory and checks all required images locally. Missing images abort the operation. The lab skips its source downloads and explicit image pulls. This option cannot enforce network isolation for Docker or other processes. Use a separate test host. Both commands operate on disposable test data. Neither routes client writes or promotes a standby.

## Smaller sets and rollback

Choose the same explicit tools at build, verify and unpack time. These sets have a different digest. This example builds an archive for PostgreSQL and S3. Save the reported hash with your independent review. Set `APPROVED_SUBSET_SHA256` from that review on the receiving host, before the second command.

```sh
./duet-lab bundle build --fetch --tool pgduet --tool s3duet --out selected.tar --json
./duet-lab bundle verify selected.tar --tool pgduet --tool s3duet \
  --expect-sha256 "$APPROVED_SUBSET_SHA256"
./duet-lab bundle unpack selected.tar --tool pgduet --tool s3duet \
  --expect-sha256 "$APPROVED_SUBSET_SHA256" --directory "$HOME/duet-selected-1"
```

For an upgrade, unpack into another directory. Rehearse each command on disposable data, review compatibility with peers and keep the earlier verified directory and its trusted checkout. To roll back the client, stop using the new path and reverify the old one with its original digest. Switching executables does not undo database migrations, restore missing data or change node ownership.

Use [deploy](deployment.md) to stage, preview and switch between retained versions.
