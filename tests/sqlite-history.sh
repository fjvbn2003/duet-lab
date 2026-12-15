#!/usr/bin/env bash
# Trusted Linux x86-64 CI only. No system packages or pre-existing databases.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
if [[ "$(uname -sm)" != "Linux x86_64" ]]; then
  echo "Use compare-sqlite with a trusted local Litestream binary on this platform." >&2
  exit 2
fi
work=$(mktemp -d /tmp/duet-history.XXXXXXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
archive=litestream-0.5.20-linux-x86_64.tar.gz
digest=4e1688865b0b3e064de9ca3c6b4145389c4835b05c416e584f034b9c3bf424f6
curl --disable --proto '=https' --proto-redir '=https' --fail --silent --show-error \
  --location --max-time 90 --retry 2 --output "$work/$archive" \
  "https://github.com/benbjohnson/litestream/releases/download/v0.5.20/$archive"
(
  cd "$work"
  printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --strict -
  tar -xOzf "$archive" litestream > stream
  chmod 500 stream
)
./duet-lab compare-sqlite --litestream "$work/stream" --fetch --json "$work/recovery.json"
