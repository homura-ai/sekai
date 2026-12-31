#!/usr/bin/env bash
set -euo pipefail
sekai="$(cd "$(dirname "$0")/.." && pwd)/sekai"
work=$(mktemp -d)
stop_sender() {
    if [[ -n ${sender_pid:-} ]]; then
        kill "$sender_pid" 2>/dev/null || true
        wait "$sender_pid" 2>/dev/null || true
        unset sender_pid
    fi
}
trap 'stop_sender; rm -rf "$work"' EXIT
cd "$work"
mkdir incoming outgoing
head -c 300000 /dev/urandom >"outgoing/test file"

start_send() {
    : >send.log
    timeout 45 "$@" >send.log 2>&1 &
    sender_pid=$!
    for _ in {1..200}; do
        ticket=$(sed -n 's/^sendme receive \(blob[^ ]*\)$/\1/p' send.log)
        if [[ -n $ticket ]]; then return; fi
        kill -0 "$sender_pid" 2>/dev/null || break
        sleep .1
    done
    cat send.log >&2
    exit 1
}

start_send "$sekai" sendme --no-relay send outgoing
(cd incoming && timeout 30 sendme receive --relay disabled "$ticket")
diff -r outgoing incoming/outgoing
stop_sender

start_send sendme send --relay disabled "outgoing/test file"
timeout 30 "$sekai" sendme --no-relay receive --out incoming "$ticket"
cmp "outgoing/test file" "incoming/test file"
