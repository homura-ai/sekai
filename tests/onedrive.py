"""Run with python tests/onedrive.py, requests and rclone on PATH."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


class Graph(BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        assert self.path == "/me/drive/root:/test.bin:/createUploadSession"
        assert self.headers["Authorization"] == "Bearer test"
        assert json.loads(self.rfile.read(int(self.headers["Content-Length"]))) == {
            "item": {"@microsoft.graph.conflictBehavior": "fail"}}
        self.reply(200, {"uploadUrl": base + "/session?private"})

    def do_PUT(self):
        assert self.path == "/session?private"
        assert "Authorization" not in self.headers
        start = len(stored)
        data = self.rfile.read(int(self.headers["Content-Length"]))
        stored.extend(data)
        assert self.headers["Content-Range"] == f"bytes {start}-{len(stored)-1}/{len(payload)}"
        if not start:
            assert len(data) % (320 * 1024) == 0
            return  # Simulate a lost acknowledgement.
        if len(stored) < len(payload):
            self.reply(202, {"nextExpectedRanges": [f"{len(stored)}-"]})
        else:
            self.reply(201, item)

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.path == "/session?private":
            assert "Authorization" not in self.headers
            self.reply(200, {"nextExpectedRanges": [f"{len(stored)}-"]})
        elif path == "/v2.0/drives/test/root":
            self.reply(200, {"id": "root", "folder": {}, "name": "root"})
        elif path.endswith("/items/root/children"):
            self.reply(200, {"value": [item]})
        elif path.rstrip(":").endswith(":/test.bin"):
            self.reply(200, item)
        elif path.endswith("/items/file42/content"):
            assert self.headers["Authorization"] == "Bearer test"
            self.send_response(302)
            self.send_header("Location", base + "/download")
            self.end_headers()
        elif path == "/download":
            self.reply(200, bytes(stored))
        else:
            self.send_error(404)


def cli(*args, fails=False):
    # Give each invocation fresh process state, redirecting only Graph discovery.
    code = ("import onedrive_transfer, runpy; onedrive_transfer.DRIVE = "
            + repr(base + "/me/drive") + "; runpy.run_path('sekai', run_name='__main__')")
    result = subprocess.run([sys.executable, "-c", code, "onedrive", *args], cwd=ROOT,
                            env=dict(os.environ, ONEDRIVE_TOKEN="test"), capture_output=True)
    assert result.returncode == (2 if fails else 0), result.stderr
    assert b"private" not in result.stderr
    return result.stdout.strip()


with HTTPServer(("127.0.0.1", 0), Graph) as server, tempfile.TemporaryDirectory() as tmp:
    base = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    source = Path(tmp) / "test.bin"
    session = Path(tmp) / "session"
    output = Path(tmp) / "received"
    payload = os.urandom(21 * 1024 * 1024 + 17)
    stored = bytearray()
    item = {"id": "file42", "name": source.name, "size": len(payload), "file": {}}
    source.write_bytes(payload)
    cli("send", source, "--session", session, fails=True)
    assert 0 < len(stored) < len(payload)
    assert session.stat().st_mode & 0o777 == 0o600
    cli("resume", session, "--session", session, fails=True)
    assert cli("resume", source, "--session", session) == b"file42"
    assert not session.exists() and stored == payload
    cli("receive", "file42", "--out", output)
    assert output.read_bytes() == payload
    cli("receive", "file42", "--out", output, fails=True)
    data = subprocess.check_output([
        "rclone", "cat", ":onedrive:test.bin", "--config", os.devnull,
        "--onedrive-tenant-url", base, "--onedrive-drive-id", "test",
        "--onedrive-drive-type", "business", "--onedrive-token",
        '{"access_token":"test","token_type":"Bearer"}', "--retries", "1",
        "--low-level-retries", "1"])
    assert data == payload
    server.shutdown()
