#!/usr/bin/env bash
set -euo pipefail
sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
relay=${1:?pass a running Portal relay address}
work=$(mktemp -d)
cleanup() {
    if [[ -n ${sender:-} ]]; then
        kill "$sender" 2>/dev/null || true
        wait "$sender" 2>/dev/null || true
    fi
    rm -rf "$work"
}
trap cleanup EXIT
cd "$work"
export HOME="$work" TMPDIR="$work" XDG_CONFIG_HOME="$work"
mkdir incoming outgoing
head -c 300000 /dev/urandom >"outgoing/test file"
echo extra > ./-extra

start_send() {
    : >code
    timeout 45 "$@" >code &
    sender=$!
    for _ in {1..200}; do
        if read -r password <code; then return; fi
        kill -0 "$sender" 2>/dev/null || break
        sleep .1
    done
    echo "No Portal code received" >&2
    exit 1
}

start_send "$sekai" portal --relay "$relay" send -- outgoing -extra
(cd incoming && timeout 30 portal receive --relay "$relay" --tui-style raw "$password")
wait "$sender"
unset sender
diff -r outgoing incoming/outgoing
cmp ./-extra incoming/-extra

start_send portal send --relay "$relay" --tui-style raw "outgoing/test file" ./-extra
echo keep >incoming/-extra
printf 'n\n' | timeout 30 "$sekai" portal --relay "$relay" receive --out incoming "$password"
wait "$sender"
unset sender
cmp "outgoing/test file" "incoming/test file"
grep -qx keep incoming/-extra
