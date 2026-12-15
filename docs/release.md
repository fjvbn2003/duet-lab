# Verify an offline release

[한국어](release.ko.md) · [First use](deployment.md) · [Build just the tools](bundle.md) · [Contribute](../CONTRIBUTING.md)

## Choose a download

| Release file | Includes | First step |
|---|---|---|
| `Duet-offline.zip` | English and Korean start pages, six offline exercises, the clients, all thirteen source trees with licenses and recorded trials | Verify, extract and open `Duet/START.en.html` |
| `duet-tools.tar` | The same twelve tools and pgduet SQL as in the ZIP | Run `bundle verify` in the matching approved Lab revision |
| `SHA256SUMS` | Digests of the two files above | Compare with an independent approval record |

Download from [GitHub Releases](https://github.com/fjvbn2003/duet-lab/releases). The automatic source archives contain only Duet Lab. Supply your own service images, databases and credentials. Prereleases are for evaluation. Recovering a two-node service needs operator judgment and independently tested backups.

## Check origin and contents

Start in a new directory. This example targets the first prerelease. For a different build change both the tag and the reviewed 40-character Lab commit. Set `REVIEWED_COMMIT` independently from your approval records or a trusted Git checkout. A checksum from the same location cannot identify the publisher.

```sh
set -eu
repo=fjvbn2003/duet-lab
tag=v0.1.0-rc.1
rev="${REVIEWED_COMMIT:?approved Lab commit required}"
gh release download "$tag" --repo "$repo" \
  -p Duet-offline.zip -p duet-tools.tar -p SHA256SUMS
for asset in Duet-offline.zip duet-tools.tar
do
  gh attestation verify "$asset" --repo "$repo" \
    --signer-workflow "$repo/.github/workflows/ci.yml" \
    --source-ref refs/heads/main --source-digest "$rev" \
    --deny-self-hosted-runners
done
shasum -a 256 duet-tools.tar Duet-offline.zip | cmp - SHA256SUMS
```

Use a connected verification host with [GitHub CLI support for these flags](https://cli.github.com/manual/gh_attestation_verify). On Linux without `shasum`, replace each `shasum -a 256` with `sha256sum`. Transfer the two reviewed hashes separately and recheck them inside the restricted network. Provenance binds a build to its outputs. Production approval and recovery guarantees require separate evidence.

```sh
test ! -e Duet && test ! -L Duet || exit 1
unzip -q Duet-offline.zip
cmp duet-tools.tar Duet/duet-tools.tar
(cd Duet && shasum -a 256 -c SHA256SUMS)
python3 -B Duet/duet-lab/duet-lab doctor
python3 -B Duet/duet-lab/duet-lab demo
```

Check the thirteen revisions in `Duet/SOURCES.txt`. If you only downloaded the ZIP, check its provenance and approved hash and skip `cmp`. For real client use, follow [installation and rollback](deployment.md).

## Reproduce the outputs

Use a clean Git checkout at the approved Lab commit, Git and Python 3.9+. The source files in the ZIP do not include the Git objects needed here. Set `DOWNLOADS` to the absolute directory containing both approved files.

```sh
set -eu
test "$(git rev-parse HEAD)" = "${REVIEWED_COMMIT:?approved Lab commit required}"
python3 -B duet-lab bundle build --fetch --out rebuilt.tar
python3 -B -m duet_lab.kit --fetch --archive rebuilt.tar --out rebuilt.zip
cmp rebuilt.tar "$DOWNLOADS/duet-tools.tar"
cmp rebuilt.zip "$DOWNLOADS/Duet-offline.zip"
```

For offline builds replace each `--fetch` with `--checkouts "$SOURCES"`. Place the twelve Git repositories under `SOURCES` by tool name. The tar build checks working files against approved hashes. The ZIP reads only the specified Git revisions. It fixes member order, dates and permissions, and stores uncompressed bytes to avoid compressor differences.

## For release maintainers

Public pull requests run only on GitHub-hosted runners in [CI](../.github/workflows/ci.yml). Only successful `main` runs with the offline, browser and six engine checks can build the packages. Request `attest` in a manual run at the reviewed commit. A separate job generates [build provenance](https://docs.github.com/en/actions/concepts/security/artifact-attestations) for both outputs of that run. This job never runs project scripts or publishes a release.

Upload a draft only after independently rebuilding, running the demo, installing, rolling back and testing across systems. Record the full revision, SHA-256 digests, compatibility, limits and rollback steps. Download and check the draft before publishing a prerelease. Verify public downloads too. Use a new version for corrections and keep released tags fixed.
