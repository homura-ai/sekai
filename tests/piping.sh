#!/usr/bin/env bash
# Requires piping-server 1.12.9 and curl on PATH.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
port=$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
base="http://127.0.0.1:$port"
piping-server --host 127.0.0.1 --http-port "$port" >"$tmp/log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true; rm -rf "$tmp"' EXIT
curl -fsS --retry 5 --retry-connrefused "$base/version" >/dev/null
head -c 5000000 /dev/urandom >"$tmp/source"

timeout 15 ./sekai piping send "$base/a/b" "$tmp/source" &
sender=$!
curl -fsS --max-time 15 "$base/a/b" -o "$tmp/copy"
wait "$sender"
cmp "$tmp/source" "$tmp/copy"

timeout 15 ./sekai piping receive "$base/c" --out "$tmp/received" &
receiver=$!
curl -fsS --max-time 15 -T - "$base/c" <"$tmp/source"
wait "$receiver"
cmp "$tmp/source" "$tmp/received"

if ./sekai piping receive "$base/c" --out "$tmp/received"; then exit 1; fi
cmp "$tmp/source" "$tmp/received"
if ./sekai piping receive "$base/bad?n=0" --out "$tmp/failed"; then exit 1; fi
test ! -e "$tmp/failed"

# A different writer claims the destination while sekai waits for data.
python3 - "$tmp/race" <<'PY'
from pathlib import Path
import socket
import subprocess
import sys

out = Path(sys.argv[1])
with socket.socket() as server:
    server.bind(("127.0.0.1", 0))
    server.listen()
    server.settimeout(5)
    url = f"http://127.0.0.1:{server.getsockname()[1]}/race"
    with subprocess.Popen(["timeout", "10", "./sekai", "piping", "receive", url,
                           "--out", out]) as receiver:
        with server.accept()[0] as peer:
            peer.recv(4096)
            out.touch(exist_ok=False)
            peer.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\ndata")
        assert receiver.wait() == 1
        assert out.read_bytes() == b""
PY
