#!/usr/bin/env bash
# Linux, KDE Connect 26.12, PyGObject, D-Bus and iproute2.
set -euo pipefail
export sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
export work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Two private LAN peers. Exiting the PID namespace stops both sessions.
unshare -Urnpf --mount-proc --kill-child bash -seuo pipefail <<'ISOLATED'
unset DISPLAY WAYLAND_DISPLAY XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME XDG_STATE_HOME
export QT_QPA_PLATFORM=offscreen
unshare -n sleep infinity &
ns=$!
until [[ $(readlink /proc/$ns/ns/net) != $(readlink /proc/self/ns/net) ]]; do sleep .05; done
ip link set lo up
ip link add left type veth peer name right netns "$ns"
ip addr add 10.0.0.1/24 brd + dev left
ip link set left up
nsenter -t "$ns" -n ip addr add 10.0.0.2/24 brd + dev right
nsenter -t "$ns" -n ip link set right up
nsenter -t "$ns" -n ip link set lo up

start() {
    local home=$work/$1
    shift
    mkdir -p -m 700 "$home/Downloads" "$home/run"
    HOME=$home XDG_RUNTIME_DIR=$home/run "$@" dbus-run-session -- bash -c '
        echo "$DBUS_SESSION_BUS_ADDRESS" > "$HOME/bus"
        exec kdeconnectd
    ' >"$home/log" 2>&1 &
}
peer() {
    local home=$work/$1
    shift
    HOME=$home XDG_RUNTIME_DIR=$home/run DBUS_SESSION_BUS_ADDRESS=$(cat "$home/bus") "$@"
}
eventually() {
    for attempt in {1..100}; do
        if "$@"; then return; fi
        sleep .1
    done
    cat "$work"/*/log >&2
    return 1
}
device() {
    peer "$1" gdbus call --session --dest org.kde.kdeconnect \
        --object-path "/modules/kdeconnect/devices/$2" --method "org.kde.kdeconnect.device.$3"
}
start a
start b nsenter -t "$ns" -n
for p in a b; do
    eventually test -s "$work/$p/bus"
    eventually test -s "$work/$p/.config/kdeconnect/certificate.pem"
done
id_of() {
    openssl x509 -in "$work/$1/.config/kdeconnect/certificate.pem" -noout -subject -nameopt multiline |
        awk '/commonName/ {print $NF}'
}
a=$(id_of a)
b=$(id_of b)
[[ -n $a && -n $b && $a != "$b" ]]
echo 'test #1' > "$work/test #1"
if peer a "$sekai" kdeconnect send --to "$b" "$work/test #1"; then exit 1; fi
eventually device a "$b" requestPairing
requested() { device b "$a" isPairRequestedByPeer | grep -q true; }
eventually requested
device b "$a" acceptPairing
paired() { peer a "$sekai" kdeconnect discover | grep -q "^$b "; }
eventually paired

head -c 131072 /dev/urandom > "$work/binary"
peer a "$sekai" kdeconnect send --to "$b" "$work/test #1" "$work/binary"
for file in 'test #1' binary; do
    eventually cmp -s "$work/$file" "$work/b/Downloads/$file"
done
peer a "$sekai" kdeconnect receive >"$work/events" &
eventually grep -q Listening "$work/events"
peer b kdeconnect-cli --device "$a" --share "$work/binary"
eventually grep -Fxq "$b file://$work/a/Downloads/binary" "$work/events"
cmp "$work/binary" "$work/a/Downloads/binary"
ISOLATED
