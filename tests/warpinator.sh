#!/usr/bin/env bash
# Linux, Warpinator 2.0.10, broadwayd, PyGObject, D-Bus and iproute2.
set -euo pipefail
export sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
export work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Two private LAN peers. Exiting the PID namespace stops both sessions.
unshare -Urnpf --mount-proc --kill-child bash -seuo pipefail <<'ISOLATED'
unset DISPLAY WAYLAND_DISPLAY XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME XDG_STATE_HOME
unshare -n sleep infinity &
ns=$!
until [[ $(readlink /proc/$ns/ns/net) != $(readlink /proc/self/ns/net) ]]; do sleep .05; done
ip link set lo up
ip link add left type veth peer name right netns "$ns"
ip addr add 10.0.0.1/24 brd + dev left
ip link set left addrgenmode none up
nsenter -t "$ns" -n ip addr add 10.0.0.2/24 brd + dev right
nsenter -t "$ns" -n ip link set right addrgenmode none up
nsenter -t "$ns" -n ip link set lo up

export GSETTINGS_BACKEND=keyfile GDK_BACKEND=broadway BROADWAY_DISPLAY=:5
start() {
    local home=$work/$1
    shift
    mkdir -p -m 700 "$home/inbox" "$home/run" "$home/.config/glib-2.0/settings"
    cat > "$home/.config/glib-2.0/settings/keyfile" <<SETTINGS
[org/x/warpinator/preferences]
group-code='sekai-test'
receiving-folder='file://$home/inbox'
preferred-network-iface='${home##*/}'
ask-for-send-permission=false
show-notifications=false
use-tray-icon=false
SETTINGS
    HOME=$home XDG_RUNTIME_DIR=$home/run "$@" unshare --map-user=1000 --map-group=1000 \
        dbus-run-session -- bash -ec '
        echo "$DBUS_SESSION_BUS_ADDRESS" > "$HOME/bus"
        broadwayd --address 127.0.0.1 :5 &
        sleep .5
        if [[ $HOME == */left ]]; then exec "$sekai" warpinator receive; fi
        exec warpinator
    ' >"$home/log" 2>&1 &
}
start left
start right nsenter -t "$ns" -n
peer() {
    local home=$work/$1
    shift
    HOME=$home XDG_RUNTIME_DIR=$home/run DBUS_SESSION_BUS_ADDRESS=$(cat "$home/bus") \
        unshare --map-user=1000 --map-group=1000 "$@"
}
eventually() {
    for attempt in {1..150}; do
        if "$@"; then return; fi
        sleep .2
    done
    cat "$work"/*/log >&2
    return 1
}
discover() {
    peer "$1" "$sekai" warpinator discover > "$work/$1/peers" 2>/dev/null &&
        test -s "$work/$1/peers"
}
for p in left right; do
    eventually test -s "$work/$p/bus"
    eventually discover "$p"
done
right=$(cut -d' ' -f1 "$work/left/peers")
left=$(cut -d' ' -f1 "$work/right/peers")
head -c 524289 /dev/urandom > "$work/binary"
echo 'hello' > "$work/test #1"
if peer left "$sekai" warpinator send --to missing "$work/binary"; then exit 1; fi
if peer left "$sekai" warpinator send --to "$right" "$work/missing"; then exit 1; fi
echo other > "$work/left/binary"
if peer left "$sekai" warpinator send --to "$right" "$work/binary" "$work/left/binary"; then exit 1; fi
peer left "$sekai" warpinator send --to "$right" "$work/test #1" "$work/binary"
for file in 'test #1' binary; do
    eventually cmp -s "$work/$file" "$work/right/inbox/$file"
done
peer right gdbus call --session --dest org.x.Warpinator --object-path /org/x/Warpinator \
    --method org.x.Warpinator.SendFiles "$left" "['file://$work/right/inbox/binary']"
eventually cmp -s "$work/binary" "$work/left/inbox/binary"
ISOLATED
