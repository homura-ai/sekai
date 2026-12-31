"""Run from the checkout with libtorrent 2 and aria2c installed."""

import hashlib
import os
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

import libtorrent as lt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bittorrent_transfer import verify


class Tracker(BaseHTTPRequestHandler):
    def do_GET(self):
        query = parse_qs(urlsplit(self.path).query)
        port = int(query["port"][0])
        if query["left"] == ["0"]:
            self.server.seed = port
        peers = b""
        if self.server.seed and self.server.seed != port:
            peers = socket.inet_aton("127.0.0.1") + struct.pack("!H", self.server.seed)
        body = lt.bencode({b"interval": 1, b"peers": peers})
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def exchange(seed, download):
    tracker.seed = None
    with subprocess.Popen(seed) as process:
        try:
            deadline = time.monotonic() + 15
            while not tracker.seed:
                assert process.poll() is None and time.monotonic() < deadline, seed
                time.sleep(0.1)
            subprocess.run(download, check=True, timeout=30)
        finally:
            if seed[0] == sys.executable:
                process.send_signal(signal.SIGINT)
                assert process.wait(timeout=5) == 130
            else:
                process.terminate()
                process.wait(timeout=5)


with TemporaryDirectory() as tmp, HTTPServer(("127.0.0.1", 0), Tracker) as tracker:
    threading.Thread(target=tracker.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{tracker.server_port}/announce"
    root = Path(tmp)
    source = root / "sample.bin"
    data = os.urandom(1024 * 1024 + 7)
    source.write_bytes(data)
    torrent = root / "sample.torrent"
    native = root / "native"
    native.mkdir()
    received = root / "received"
    sekai = [sys.executable, "sekai", "bittorrent"]
    aria = ["aria2c", "--no-conf", "--enable-dht=false", "--enable-dht6=false",
            "--bt-enable-lpd=false", "--check-integrity=true", "--dir", native, torrent]
    exchange(sekai + ["seed", source, "--tracker", url, "--torrent", torrent],
             aria + ["--seed-time=0"])
    assert (native / source.name).read_bytes() == data
    info = lt.torrent_info(str(torrent))
    size = info.piece_length()
    assert info.num_pieces() > 1
    for i in range(info.num_pieces()):
        assert info.hash_for_piece(i) == hashlib.sha1(data[i*size:(i+1)*size]).digest()
    download = sekai + ["download", torrent, "--out", received]
    exchange(aria + ["--seed-ratio=0.0"], download)
    assert received.read_bytes() == data
    assert subprocess.run(download, capture_output=True).returncode == 2
    assert received.read_bytes() == data
    received.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    try:
        verify(info, received)
    except ValueError as error:
        assert f"piece {info.num_pieces() - 1} failed" in str(error)
    else:
        raise AssertionError("accepted a corrupt final piece")
    tracker.shutdown()
