#!/usr/bin/env bash
# Requires Akesi, upstream croc, GNU timeout and diff on PATH.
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
export HOME="$work"
unset XDG_CONFIG_HOME AKESI_CONFIG_DIR CROC_CONFIG_DIR AKESI_SECRET CROC_SECRET
unset AKESI_PASS CROC_PASS DISPLAY WAYLAND_DISPLAY
export CROC_PASS="$(python3 -c 'import secrets; print(secrets.token_hex(16))')"
cd "$work"
akesi --version
croc --version
relay=127.0.0.1:29109
croc relay --host 127.0.0.1 --ports 29109,29110,29111,29112,29113 >relay.log 2>&1 &
relay_pid=$!
mkdir -p "test folder/nested"
head -c 300000 /dev/urandom >"test folder/nested/data.bin"
echo "text fixture" >"test folder/note.txt"

transfer() {
    local from=$1 to=$2 code=$3 dest="$1-to-$2"
    local -a send receive
    mkdir "$dest"
    if [[ $from == sekai ]]; then
        send=("$sekai" akesi --relay "$relay" send --no-local)
        if [[ $to == croc ]]; then send+=(--croc); fi
    else
        send=("$from" --relay "$relay" --ignore-stdin send --no-local)
    fi
    if [[ $to == sekai ]]; then
        receive=("$sekai" akesi --relay "$relay" receive --yes --out "$dest")
    else
        receive=("$to" --relay "$relay" --ignore-stdin --yes --out "$dest")
    fi
    CROC_SECRET="$code" timeout 45 "${send[@]}" "test folder" >send.log 2>&1 &
    sender_pid=$!
    sleep 2
    if ! CROC_SECRET="$code" timeout 40 "${receive[@]}" >receive.log 2>&1 || ! wait "$sender_pid"; then
        cat relay.log send.log receive.log >&2
        exit 1
    fi
    unset sender_pid
    diff -r "test folder" "$dest/test folder"
    echo "$dest passed"
}

sleep 1
kill -0 "$relay_pid" || { cat relay.log >&2; exit 1; }
transfer sekai akesi 22-acid-23-craft
transfer akesi sekai 24-acre-25-craft
transfer sekai croc acts-acid-acorn
transfer croc sekai 7351-acid-acorn-acre
