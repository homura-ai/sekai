#!/usr/bin/env bash
# Keep discovery and auto-accept off the host LAN.
set -euo pipefail
export sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
unshare -Urn bash -seuo pipefail <<'ISOLATED'
ip link set lo up
ip link add dummy0 type dummy
ip addr add 192.168.1.2/24 dev dummy0
ip link set dummy0 up
ip route add default dev dummy0

work=$(mktemp -d)
stop_receiver() {
    kill "$receiver" 2>/dev/null || true
    wait "$receiver" 2>/dev/null || true
    unset receiver
}
cleanup() {
    if [[ -n ${receiver:-} ]]; then stop_receiver; fi
    rm -rf "$work"
}
trap cleanup EXIT
cd "$work"
export HOME="$work" XDG_DATA_HOME="$work" XDG_CONFIG_HOME="$work" ZAPSEND_CONFIG="$work/hosts.json"
mkdir peer received
head -c 300000 /dev/urandom >"binary data"
echo hello >note.txt

zapsend receive --alias TestPeer --dir peer </dev/null &
receiver=$!
timeout 15 "$sekai" localsend discover | grep TestPeer
timeout 20 "$sekai" localsend send --to TestPeer "binary data" note.txt
cmp "binary data" "peer/binary data"
cmp note.txt peer/note.txt
stop_receiver

"$sekai" localsend receive --out received --yes &
receiver=$!
timeout 10 bash -c 'until (: >/dev/tcp/127.0.0.1/53317) 2>/dev/null; do sleep .1; done'
timeout 20 zapsend send --ip 127.0.0.1 --tofu "binary data" note.txt
cmp "binary data" "received/binary data"
cmp note.txt received/note.txt
ISOLATED
