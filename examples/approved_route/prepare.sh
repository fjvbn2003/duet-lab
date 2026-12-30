#!/usr/bin/env bash
# Build a local HAProxy with the Lua API used by this exercise. Leave system packages alone.
set -euo pipefail
umask 077
if [[ $# -ne 0 || $EUID -eq 0 ]]; then
    echo "Run as a regular user, with no arguments." >&2
    exit 2
fi

case "$(uname -s)" in
    Darwin) target=osx; flags=-DLUA_USE_MACOSX; check=(shasum -a 256 --check) ;;
    Linux)  target=linux-glibc; flags=-DLUA_USE_LINUX; check=(sha256sum --check --strict) ;;
    *) echo "Use macOS or Linux with glibc." >&2; exit 2 ;;
esac
for command in make cc tar curl "${check[0]}"; do
    command -v "$command" >/dev/null || { echo "Install $command first." >&2; exit 1; }
done
work=$(mktemp -d /tmp/duet-build.XXXXXXXX)
printf 'Building in %s\n' "$work" >&2
cd "$work"

download() {
    curl --fail --silent --show-error --proto '=https' --location --proto-redir '=https' \
        --max-time 100 --retry 2 "$1" --output "$2"
}

download https://www.lua.org/ftp/lua-5.4.9.tar.gz lua-5.4.9.tar.gz
download https://www.haproxy.org/download/3.2/src/haproxy-3.2.31.tar.gz haproxy-3.2.31.tar.gz
revision=37f1683c0bf5362870ae40542f33aeabfe23f32d
mkdir -p pgduet/{bin,lib,sql}
for path in bin/pgduet lib/serve.py sql/pgduet.sql; do
    download "https://raw.githubusercontent.com/fjvbn2003/pgduet/$revision/$path" "pgduet/$path"
done
"${check[@]}" >&2 <<'SUMS'
74779f18382b71097b422342cdf336bffc31a306a8934049706ba4090a17f83d  haproxy-3.2.31.tar.gz
2335b6c582a52654f94612bf10d2f4672805d05329aa6568b1d8cd9e5c6fb8e6  lua-5.4.9.tar.gz
5dbc8316dc5a6442ea3d156e1707e99312acd66eb48c4b6f3fb71bae198be0c3  pgduet/bin/pgduet
120012270435c855321389bc08c58f158d5894cc7dbe6d4adb497df228f57a49  pgduet/lib/serve.py
eb9f9a2ee9c37203776c5f6e57d8443bfe5b10d4c29b6003025885cfbc4cba08  pgduet/sql/pgduet.sql
SUMS

tar -xzf lua-5.4.9.tar.gz
tar -xzf haproxy-3.2.31.tar.gz
lua="$work/lua-5.4.9/src"
make -C "$lua" -j2 liblua.a SYSCFLAGS="$flags" MYCFLAGS=-fPIC >lua.log
make -C haproxy-3.2.31 -j2 TARGET="$target" USE_LUA=1 LUA_LIB_NAME=lua \
    LUA_INC="$lua" LUA_LIB="$lua" USE_OPENSSL= USE_ZLIB= USE_PCRE= USE_PCRE2= >haproxy.log
mkdir bin
cp haproxy-3.2.31/haproxy bin/
bin/haproxy -vv | grep -E '^Built with Lua version[[:space:]]*: Lua 5\.4\.9$' >&2
printf '%s\n' "$work"
