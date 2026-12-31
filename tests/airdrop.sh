#!/usr/bin/env bash
set -euo pipefail
# Keep OpenDrop's unauthenticated listener off the host network.
exec unshare --user --map-root-user --net bash -eu -o pipefail -s "$(realpath "$(dirname "$0")/../sekai")" <<'TEST'
sekai=$1
umask 077
work=$(mktemp -d)
cleanup() {
    if [[ -n ${pid:-} ]]; then kill "$pid" 2>/dev/null || true; fi
    rm -rf "$work"
}
trap cleanup EXIT
cd "$work"
mkdir sender receiver incoming
ip link set lo up
ip link add dev od1 type veth peer name od2
ip link set dev od1 up
ip link set dev od2 up
sleep 2
head -c 65536 /dev/urandom >"test file"
export HOME=$work/sender
if timeout 5 "$sekai" airdrop receive --out incoming 2>error; then exit 1; fi
grep -q -- '--yes' error

transfer() {
    HOME=$work/receiver "$@" &
    pid=$!
    sleep 2
    kill -0 "$pid"
    timeout -k 10 -s INT 6 "${discover[@]}" || [[ $? == 124 ]]
    timeout 15 "${send[@]}"
    cmp "test file" "incoming/test file"
    kill "$pid"
    wait "$pid" || true
    unset pid
    rm "incoming/test file"
}

discover=("$sekai" airdrop --interface od1 discover)
send=("$sekai" airdrop --interface od1 send --to 0 "test file")
transfer bash -c 'cd incoming && exec opendrop receive -i od1'

discover=(opendrop find -i od1)
send=(opendrop send -i od1 -r 0 -f "test file")
transfer "$sekai" airdrop --interface od1 receive --yes --out incoming
TEST
