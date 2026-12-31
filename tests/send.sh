#!/usr/bin/env bash
set -euo pipefail
sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
host=${1:?pass the base URL of a running Send server}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
export HOME="$work" FFSEND_HISTORY="$work/history"
head -c 300000 /dev/urandom >"-test file"

link=$("$sekai" send upload --host "$host" -- "-test file")
[[ $link == "${host%/}/download/"*"#"?* ]]
ffsend download --output received "$link"
cmp "./-test file" received

link=$(ffsend upload --quiet --host "$host" received)
echo keep >existing
if "$sekai" send download --out existing "$link"; then exit 1; fi
grep -qx keep existing
"$sekai" send download --out "received file" "$link"
cmp received "received file"
