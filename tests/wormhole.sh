#!/usr/bin/env bash
set -euo pipefail
sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
work=$(mktemp -d)
cleanup() {
    for pid in ${sender_pid:-} ${relay_pid:-}; do
        kill "$pid" 2>/dev/null || true
        wait "$pid" 2>/dev/null || true
    done
    rm -rf "$work"
}
trap cleanup EXIT
cd "$work"
export WORMHOLE_RELAY_URL=ws://127.0.0.1:29400/v1 WORMHOLE_QR=0
export WORMHOLE_TRANSIT_HELPER=tcp:127.0.0.1:29401
twistd -n wormhole-mailbox --port=tcp:29400:interface=127.0.0.1 >relay.log 2>&1 &
relay_pid=$!
mkdir incoming outgoing
head -c 300000 /dev/urandom >"outgoing/test file"
for _ in {1..100}; do
    if (echo >/dev/tcp/127.0.0.1/29400) 2>/dev/null; then break; fi
    sleep .1
done
kill -0 "$relay_pid" || { cat relay.log >&2; exit 1; }

start_send() {
    : >send.log
    timeout 45 "$@" >send.log 2>&1 &
    sender_pid=$!
    for _ in {1..200}; do
        code=$(sed -n 's/^Wormhole code is: //p' send.log)
        if [[ -n $code ]]; then return; fi
        kill -0 "$sender_pid" 2>/dev/null || break
        sleep .1
    done
    cat relay.log send.log >&2
    exit 1
}

start_send "$sekai" wormhole send outgoing
(cd incoming && timeout 30 wormhole receive --accept-file "$code")
wait "$sender_pid"
unset sender_pid
diff -r outgoing incoming/outgoing

start_send wormhole send "outgoing/test file"
timeout 30 "$sekai" wormhole receive --yes --out incoming "$code"
wait "$sender_pid"
unset sender_pid
cmp "outgoing/test file" "incoming/test file"

echo original >"incoming/test file"
start_send wormhole send "outgoing/test file"
if timeout 30 "$sekai" wormhole receive --yes --out incoming "$code" >receive.log 2>&1; then
    exit 1
fi
grep 'refusing to overwrite' receive.log
test "$(cat "incoming/test file")" = original
