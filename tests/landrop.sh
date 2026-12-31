#!/usr/bin/env bash
# Confine multicast and automatic acceptance to a private LAN.
set -euo pipefail
export sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
unshare -Urn bash -seuo pipefail <<'ISOLATED'
ip link set lo up
ip link add dummy0 type dummy
ip addr add 192.168.1.2/24 dev dummy0
ip link set dummy0 up
ip route add default dev dummy0

work=$(mktemp -d)
cleanup() {
    if [[ -n ${receiver:-} ]]; then
        kill "$receiver" 2>/dev/null || true
        wait "$receiver" 2>/dev/null || true
    fi
    rm -rf "$work"
}
trap cleanup EXIT
cd "$work"
export LANDROP_CLI_CONFIG_DIR="$work/sekai-config"
peer=(landrop-cli --config-dir "$work/peer-config")
mkdir peer received
head -c 300000 /dev/urandom >"binary data"
echo hello >-note.txt

mkdir -p folder/nested
ln -s ../../-note.txt folder/nested/link
if "$sekai" landrop send --to Desktop folder 2>error; then exit 1; fi
grep -F 'symbolic link: folder/nested/link' error
unlink folder/nested/link
echo inside >folder/nested/file

timeout 25 "${peer[@]}" receive --name Desktop --dir peer --yes --once &
receiver=$!
timeout 10 "$sekai" landrop discover | grep Desktop
timeout 15 "$sekai" landrop send --to Desktop -- "binary data" -note.txt folder
wait "$receiver"
unset receiver
cmp "binary data" "peer/binary data"
cmp ./-note.txt peer/-note.txt
cmp folder/nested/file peer/folder/nested/file

"$sekai" landrop receive --name Sekai --out received --yes &
receiver=$!
timeout 10 "${peer[@]}" discover | grep Sekai
timeout 15 "${peer[@]}" send --yes --to Sekai -- "peer/binary data" peer/-note.txt
timeout 10 bash -c 'until cmp -s "binary data" "received/binary data" && cmp -s ./-note.txt received/-note.txt; do sleep .1; done'
cmp "binary data" "received/binary data"
cmp ./-note.txt received/-note.txt
ISOLATED
