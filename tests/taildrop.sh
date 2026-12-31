#!/usr/bin/env bash
set -euo pipefail
export sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
work=$(mktemp -d)
export work
trap 'rm -rf "$work"' EXIT

# Use the upstream test network with both nodes assigned to one user.
version=v1.104.1
go mod download tailscale.com@"$version"
(
    cd "$(go env GOMODCACHE)/tailscale.com@$version"
    sed '/control := \&testcontrol.Server{/a\        AllNodesSameUser: true,' \
        cmd/testcontrol/testcontrol.go > "$work/control.go"
    go build -o "$work/control" "$work/control.go"
)

unshare -Urn bash -seuo pipefail <<'ISOLATED'
ip link set lo up
ip link add dummy0 type dummy
ip addr add 192.168.1.2/24 dev dummy0
ip link set dummy0 up
ip route add default dev dummy0
cd "$work"
export HOME="$work" TS_NO_LOGS_NO_SUPPORT=true
pids=()
cleanup() {
    kill "${pids[@]}" 2>/dev/null || true
    wait || true
}
trap cleanup EXIT
./control >control.log 2>&1 &
pids+=($!)
for node in sender peer; do
    mkdir "$node"
    tailscaled --tun=userspace-networking --statedir="$work/$node" \
        --socket="$work/$node.sock" >"$node.log" 2>&1 &
    pids+=($!)
    timeout 30 tailscale --socket="$work/$node.sock" up --hostname="$node" \
        --login-server=http://127.0.0.1:9911 --accept-dns=false
done
sekai_cli=(timeout 30 "$sekai" taildrop --socket "$work/sender.sock")
peer_cli=(timeout 30 tailscale --socket="$work/peer.sock" file)
mkdir inbox received
head -c 300000 /dev/urandom >"binary data"
echo hello > ./-note
for i in {1..50}; do
    targets=$("${sekai_cli[@]}" discover)
    if grep -qw peer <<<"$targets"; then break; fi
    sleep .2
done
grep -w peer <<<"$targets"
"${sekai_cli[@]}" send --to peer -- "binary data" -note
"${peer_cli[@]}" get --wait inbox
cmp "binary data" "inbox/binary data"
cmp ./-note inbox/-note
"${peer_cli[@]}" cp "inbox/binary data" sender:
if "${sekai_cli[@]}" receive --out /dev/null; then exit 1; fi
"${sekai_cli[@]}" receive --wait --out received
cmp "binary data" "received/binary data"
ISOLATED
