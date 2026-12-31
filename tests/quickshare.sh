#!/usr/bin/env bash
# Give each endpoint a separate network and keep auto-accept off the host LAN.
set -euo pipefail
export sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
unshare -Urn bash -seuo pipefail <<'ISOLATED'
work=$(mktemp -d)
cd "$work"
export HOME="$work" XDG_CONFIG_HOME="$work" DBUS_SYSTEM_BUS_ADDRESS="unix:path=$work/no-bus"
mkdir peer received
head -c 300000 /dev/urandom >"binary data"
echo hello >note.txt

unshare -n bash -c 'touch ready; exec sleep infinity' &
ns=$!
cleanup() {
    kill "$ns" ${receiver:+"$receiver"} 2>/dev/null || true
    wait || true
    rm -rf "$work"
}
trap cleanup EXIT
timeout 5 bash -c 'until test -e ready; do sleep .05; done'
peer() { nsenter -t "$ns" -n "$@"; }
ip link set lo up
ip link add eth0 type veth peer name eth1 netns "$ns"
ip addr add 192.168.1.2/24 dev eth0
ip link set eth0 up
peer ip link set lo up
peer ip addr add 192.168.1.3/24 dev eth1
peer ip link set eth1 up

timeout 50 nsenter -t "$ns" -n quickshare receive --name TestPeer --dir "$work/peer" --auto-accept --once &
receiver=$!
timeout 20 "$sekai" quickshare discover | grep TestPeer
timeout 20 "$sekai" quickshare send --to TestPeer "binary data" note.txt <<<y
wait "$receiver"
unset receiver
cmp "binary data" "peer/binary data"
cmp note.txt peer/note.txt

"$sekai" quickshare receive --name Sekai --out received --yes &
receiver=$!
peer timeout 20 quickshare send --to Sekai -y "binary data" note.txt
cmp "binary data" "received/binary data"
cmp note.txt received/note.txt
ISOLATED
