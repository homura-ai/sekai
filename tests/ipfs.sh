#!/usr/bin/env bash
set -euo pipefail
sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
work=$(mktemp -d)
pids=()
cleanup() {
    for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
    wait
    rm -rf "$work"
}
trap cleanup EXIT
cd "$work"
for node in alice bob; do
    export IPFS_PATH="$work/$node"
    ipfs init --profile=test
    ipfs daemon --routing=none >"$node.log" 2>&1 &
    pids+=("$!")
    for _ in {1..100}; do
        if grep -q 'Daemon is ready' "$node.log"; then break; fi
        sleep 0.1
    done
    grep -q 'Daemon is ready' "$node.log" || { cat "$node.log"; exit 1; }
done

alice() { IPFS_PATH="$work/alice" "$@"; }
bob() { IPFS_PATH="$work/bob" "$@"; }
bob ipfs swarm connect "$(alice ipfs id -f='<addrs>' | head -n1)"

head -c 2500000 /dev/urandom >"test file"
cid=$(alice "$sekai" ipfs send "test file")
alice ipfs pin ls --type=recursive "$cid"
bob timeout 20 ipfs cat "$cid" >native
cmp "test file" native

head -c 1500000 /dev/urandom >reverse
cid=$(bob ipfs add -Q reverse)
alice timeout 20 "$sekai" ipfs receive "$cid" --out "received file"
cmp reverse "received file"
if alice "$sekai" ipfs receive "$cid" --out native; then exit 1; fi
cmp "test file" native
if alice "$sekai" ipfs receive invalid --out missing; then exit 1; fi
test ! -e missing
head -c 350000 /dev/urandom >direct
cid=$(alice "$sekai" ipfs send direct)
bob timeout 20 "$sekai" ipfs receive "$cid" --out copy
cmp direct copy
touch empty
cid=$(alice "$sekai" ipfs send empty)
bob timeout 20 "$sekai" ipfs receive "$cid" --out received
cmp empty received
