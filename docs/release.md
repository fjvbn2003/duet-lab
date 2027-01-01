# Verify an offline release

[한국어](release.ko.md) · [First use](deployment.md) · [Build just the tools](bundle.md) · [Contribute](../CONTRIBUTING.md)

**Using HAProxy?** RC2 does not ship `examples/routing/haproxy.cfg`.
Later checkouts differ. [Distinguish](deployment.md#check-the-proxy-separately)
the example requiring `approval.lua` from the test fixture `test/routing-automatic.cfg`.

## Recovering from an S3 copy

The `s3duet` clients in RC1 and RC2 can copy an object even when the server reports omitted metadata in `x-amz-missing-meta`.
In our [invoice 43 exercise](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints), the amount was still 700 but the store number was gone.
We simulated the HTTP response. The SQLite exercise on this page uses no S3 storage.

**Pause before copying or retrying.** Find the original approved `standby_sha256` and an independent business record.
Rebuilding the checkpoint from a suspect copy can hide the loss.

| Result with the updated client | What we observed |
| --- | --- |
| `verified=true` | B matched a checkpoint that already lacked the store number. |
| `verified=false` | The same B differed from the checkpoint saved before the omission. |
| Incomplete response, no JSON | The comparison did not finish. If the error occurred during readback, B may already have the object. |

The [updated client](https://github.com/fjvbn2003/s3duet/tree/02c060f7da7d384bf144a4db4269a2fe81a48ff2) cannot recover the missing number. Keep both nodes in place.
Hold the switch until an operator confirms that writes to A are blocked and reconciles the ledger.

## Upgrading receipt alerts

In RC1 and RC2, `DuetWindowAuditIncomplete` requires an inventory entry.
The revised rule checks the [count and expiration](../monitoring/window.md)
on each fresh success and takes its labels from the collector. Test routes
and silences that depend on inventory-only labels in staging. Save the old
routing configuration and rules together. Run `promtool test rules rules.test.yml`
in `monitoring/` from the new revision. If you roll back, restore both parts
and check the raw counts and timestamps by hand while using the older rules.

## Choose a download

| Release file | Includes | First step |
|---|---|---|
| `Duet-offline.zip` | English and Korean start pages, six offline exercises, the clients, all thirteen source trees with licenses and recorded trials | Verify, extract and open `Duet/START.en.html` |
| `duet-tools.tar` | The same twelve tools and pgduet SQL as in the ZIP | Run `bundle verify` in the matching approved Lab revision |
| `Duet-offline.cdx.json` | File hashes for the ZIP, thirteen repositories and the embedded tar | Review source and declared licenses |
| `duet-tools.cdx.json` | Twelve clients, SQL and supporting files in the standalone tar | Check the tools selected for deployment |
| `duet-build.sigstore.json` | Signed build provenance for the four archives and inventories | Check the ZIP without a GitHub login or prepare an offline verification |
| `SHA256SUMS` | Digests of the four files above | Compare with an independent approval record |

Download from [GitHub Releases](https://github.com/fjvbn2003/duet-lab/releases). The automatic source archives contain only Duet Lab. Supply your own service images, databases and credentials. Prereleases are for evaluation. Recovering a two-node service needs operator judgment and independently tested backups.

## RC2 offline kit

[Get the ZIP and compare locally](https://fjvbn2003.github.io/duet-lab/download.html?lang=en) · [v0.1.0-rc.2 release notes](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) · [Two-host upgrade from RC1](../examples/upgrade-rc1.json)

| Item | Check against your approval record |
| --- | --- |
| Lab commit | `a9ebd019edb9437c608f5c020348ce8ecbb5b483` |
| `Duet-offline.zip` | 10,850,020 bytes |
| ZIP SHA-256 | `f5b8e68e8b069fb6ad26aea69864a7309596a5ae66c68e449dbf6436ba6be5a1` |

The browser compares the ZIP locally without uploading or saving it. After matching the bytes,
[verify the build source](#check-origin-and-contents) separately before running anything.
A new build from `main` may have a different hash. `duet-build.sigstore.json` covers all four
attested files. For a disconnected site, follow the [release instructions](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)
and bring in fresh trust roots independently.

The [RC2 client list](https://github.com/fjvbn2003/duet-lab/blob/a9ebd019edb9437c608f5c020348ce8ecbb5b483/clients.lock.json) pins twelve projects.
Keep writes stopped if Valkey, ClickHouse or etcd cannot read both clocks to check approval expiry.
The other nine executable clients and PostgreSQL SQL match RC1.
`doctor --evidence` compares files against archived trials. Restore a backup to check real receipts.
The ClickHouse shutdown order and SeaweedFS checks below also apply to RC2.

### A planned etcd 3.7.4 switch times out

**Keep both nodes and their data directories intact.** In one planned `switch` trial,
the leadership transfer was unconfirmed after 30 seconds. A still led and B had become
a voter. Both reported revision 382, yet status was `DEGRADED`.
[Both voters are needed](https://etcd.io/docs/v3.7/faq/) to commit writes.

1. Pause automatic retries and application writes. Keep both members running.
2. Look for `TWO VOTING MEMBERS` in `etcdduet status` on both sides. Compare member IDs,
   roles, leader, Raft term and alarms. Stop if either view is missing or uncertain.
3. An operator must choose the intended lead using the [manual switch procedure](https://github.com/fjvbn2003/etcdduet/blob/0366a1cb30448d3f4a1a0359a5b15831416ff558/docs/operations.md#an-interrupted-manual-switch).
   Check communication, rejoin and verification on both servers. Reconcile acknowledged writes.

In a separate test we dropped the request before delivery. Both `check` results showed
`invalid_roles`. Dropping only the reply after delivery let the command finish once both
members confirmed the new leader in the same term. A timeout alone cannot tell these cases apart.

## RC1 field notes

The [evaluation release](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.1) pins
[these client revisions](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/examples/fieldwork.json).
Individual repositories can move ahead of this ZIP. Compare `SOURCES.txt`
before following a newer example. Keep a verified copy of the entire kit.
Replacing one client invalidates the recorded digest.

- **Valkey, ClickHouse and etcd.** Use Python 3.9 or later for the RC1
  drills. The bundled promotion clients call [`clock_gettime_ns`](https://docs.python.org/3.12/library/time.html#time.clock_gettime_ns),
  which is unavailable on Python 3.6. A clock error blocks recovery.
  Keep writes paused. Never bypass the approval check or reuse a plan.
- **ClickHouse with rootless Quadlet.** Treat this as a correction to the
  grouped stop in RC1's recovery guide. After draining traffic, stop the
  server alone, check that it stopped cleanly and only then stop Keeper.
  One grouped stop [ended with status 137](https://github.com/fjvbn2003/clickduet/blob/c819218db74cf5541964f345a2eeb294c9bbe727/test/results/operations.md#stopping-the-server-first)
  on node B in a Rocky Linux test. If either unit fails, keep traffic blocked and inspect
  the journal. Follow the [ordered checks](https://github.com/fjvbn2003/clickduet/blob/c819218db74cf5541964f345a2eeb294c9bbe727/docs/operations.md#planned-quadlet-stop).
  The example script in those notes is separate from RC1.
  On [Ubuntu 24.04](https://github.com/fjvbn2003/clickduet/blob/c819218db74cf5541964f345a2eeb294c9bbe727/test/results/operations.md#ubuntu-2404), a
  grouped restart forced each server to stop after 60 seconds in a
  two-node test on a single VM. Check the previous exit status even if
  both units are active again. Check [Podman network DNS](https://github.com/fjvbn2003/clickduet/blob/c819218db74cf5541964f345a2eeb294c9bbe727/docs/operations.md#podman-network-check)
  before the first start on both hosts.
- **SeaweedFS 3.85.** A heartbeat can reach both sites while files are
  still missing. In [one trial](https://github.com/fjvbn2003/weedduet/blob/17c0801a7332d27d4a3fe12bf3453699bfd77932/test/results/partial-transfer.md) A had 72 of 100 files after
  120 seconds. Preserve both copies. Compare contents against the list
  of accepted uploads before repairing or removing anything.

These observations do not authorize failover. Keep two service nodes and
require the operator to confirm isolation, accepted writes and recovery.

## What worked with the RC1 ZIP

Each `demo` starts with new sample data. The first restore should return
only order 42. A request for the newer state must reject that backup.
Look for both 42 and 43 after taking a new backup.

| Platform | Python versions tested | What the automated checks covered |
| --- | --- | --- |
| macOS | 3.9.6, 3.12.14, 3.14.7 | 24 runs using four guides in both languages, with spaces and Korean characters in paths. After activation, repeating the switch with `--from none` failed and left the active version unchanged. |
| Linux ARM64 | 3.9.25, 3.12.16, 3.14.11 | Six runs as an unprivileged user. Each environment checked 741 files, then ran both languages with a read-only source tree and no external network. |

These tests cover a temporary SQLite restore with prerequisites already
installed. They do not measure how quickly a new user can set up a service.

## Check origin and contents

### Verify just the ZIP without signing in

Save [Duet-offline.zip](https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.2/Duet-offline.zip) and [duet-build.sigstore.json](https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.2/duet-build.sigstore.json) in the same new folder.
Keep the filenames. Check the commit below against a separate approval record. Run this
from that folder with an internet connection for the trusted roots. Tested with GitHub CLI 2.102.0.

```sh
gh attestation verify Duet-offline.zip \
  --bundle duet-build.sigstore.json \
  --repo fjvbn2003/duet-lab \
  --signer-workflow fjvbn2003/duet-lab/.github/workflows/ci.yml \
  --source-ref refs/heads/main \
  --source-digest a9ebd019edb9437c608f5c020348ce8ecbb5b483 \
  --deny-self-hosted-runners &&
echo "Verified Duet-offline.zip"
```

Continue only if the command succeeds and prints `Verified Duet-offline.zip`.
[The local proof](https://cli.github.com/manual/gh_attestation_verify) identifies the repository
by name at signing time. It cannot detect a later rename or name reuse. To check the
current repository, use the signed-in method below. For a disconnected machine, follow
the [offline verification procedure](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2). After verifying the ZIP, extract it
into an empty folder and [restore two orders](deployment.md).

### Check all four files against GitHub

Use a connected machine with GitHub CLI already signed in. If `gh` asks for a login,
you can use the ZIP procedure above for a local trial.

Start in a new directory. This example targets RC2. For a different build change both the tag and the reviewed 40-character Lab commit. Set `REVIEWED_COMMIT` independently from your approval records or a trusted Git checkout. A checksum from the same location cannot identify the publisher.

```sh
(
  set -eu
  repo=fjvbn2003/duet-lab
  tag=v0.1.0-rc.2
  rev="${REVIEWED_COMMIT:?approved Lab commit required}"
  gh release download "$tag" --repo "$repo" \
    -p Duet-offline.zip -p duet-tools.tar -p SHA256SUMS \
    -p duet-tools.cdx.json -p Duet-offline.cdx.json
  set -- duet-tools.tar Duet-offline.zip duet-tools.cdx.json Duet-offline.cdx.json
  for asset in "$@"
  do
    gh attestation verify "$asset" --repo "$repo" \
      --signer-workflow "$repo/.github/workflows/ci.yml" \
      --source-ref refs/heads/main --source-digest "$rev" \
      --deny-self-hosted-runners
  done
  shasum -a 256 "$@" | cmp - SHA256SUMS
)
```

Use a connected verification host with [GitHub CLI support for these flags](https://cli.github.com/manual/gh_attestation_verify). On Linux without `shasum`, replace each `shasum -a 256` with `sha256sum`. Transfer the four reviewed hashes separately and recheck them inside the restricted network. Provenance binds a build to its outputs. Production approval and recovery guarantees require separate evidence.

```sh
(
  set -eu
  test ! -e Duet && test ! -L Duet || exit 1
  unzip -q Duet-offline.zip
  cmp duet-tools.tar Duet/duet-tools.tar
  (cd Duet && shasum -a 256 -c SHA256SUMS)
  python3 -B Duet/duet-lab/duet-lab doctor --evidence Duet
  python3 -B Duet/duet-lab/duet-lab demo
)
```

Check the thirteen revisions in `Duet/SOURCES.txt`. If you only downloaded the ZIP, check its provenance and approved hash and skip `cmp`. For real client use, follow [installation and rollback](deployment.md).

## Inventory scope

The `.cdx.json` files are [CycloneDX 1.6](https://cyclonedx.org/docs/1.6/json/) software bills of materials (SBOMs). First match `metadata.component.hashes` to the verified archive. The top-level version identifies the Lab build commit. Each project version is its own source commit. Each file has an archive name (`duet:archive`), a path inside it (`duet:path`), a byte count and a SHA-256 digest. The ZIP inventory distinguishes the source trees from the files inside the embedded tar.

The scope is `incomplete_first_party_only`. The reports list declared project licenses. Inventory your Python, Git, service images, development dependencies and site configuration separately. Provenance identifies build outputs. You still need to review vulnerabilities and license obligations for your deployment.

## Reproduce the outputs

Use a clean Git checkout at the approved Lab commit, Git and Python 3.9+. The source files in the ZIP do not include the Git objects needed here. Set `DOWNLOADS` to the absolute path of the folder containing all five downloads.

```sh
(
  set -eu
  test "$(git rev-parse HEAD)" = "${REVIEWED_COMMIT:?approved Lab commit required}"
  python3 -B duet-lab bundle build --fetch --out rebuilt.tar
  python3 -B -m duet_lab.kit --fetch --archive rebuilt.tar --release-dir rebuilt
  for file in duet-tools.tar Duet-offline.zip duet-tools.cdx.json Duet-offline.cdx.json SHA256SUMS
  do
    cmp "rebuilt/$file" "${DOWNLOADS:?absolute download directory required}/$file"
  done
)
```

`--release-dir` requires a new directory. For a ZIP alone use `--out rebuilt.zip` instead. For offline builds replace each `--fetch` with `--checkouts "$SOURCES"`. Place the twelve Git repositories under `SOURCES` by tool name. The tar build checks working files against approved hashes. The ZIP reads only the specified Git revisions. It fixes member order, dates and permissions, and stores uncompressed bytes to avoid compressor differences.

## For release maintainers

Public pull requests run only on GitHub-hosted runners in [CI](../.github/workflows/ci.yml). Only successful `main` runs with the offline, browser and six engine checks can build the packages. Request `attest` in a manual run at the reviewed commit. A separate job generates [build provenance](https://docs.github.com/en/actions/concepts/security/artifact-attestations) for both archives and both inventories from that run. This job never runs project scripts or publishes a release.

Upload a draft only after independently rebuilding, running the demo, installing, rolling back and testing across systems. Record the full revision, SHA-256 digests, compatibility, limits and rollback steps. Download and check the draft before publishing a prerelease. Verify public downloads too. Use a new version for corrections and keep released tags fixed.
