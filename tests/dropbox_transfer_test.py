"""Run with python tests/dropbox_transfer_test.py and the Dropbox SDK installed."""

import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import threading
from unittest.mock import patch
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import dropbox_transfer


class Dropbox(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.headers["Authorization"] == "Bearer test-token"
        args = json.loads(self.headers["Dropbox-API-Arg"])
        data = self.rfile.read(int(self.headers["Content-Length"]))
        versions = self.server.versions
        if self.path == "/2/files/upload_session/start":
            self.server.pending = data
            return self.reply(b'{"session_id":"session"}')
        if self.path in ("/2/files/upload_session/append_v2", "/2/files/upload_session/finish"):
            assert args["cursor"] == {"session_id": "session", "offset": len(self.server.pending)}
            self.server.pending += data
            if "commit" not in args:
                return self.reply(b"null")
            data = self.server.pending
            args = args["commit"]
        elif self.path == "/2/files/download":
            rev = args["path"].split(":", 1)[1]
            assert args["path"] == "rev:" + rev
            metadata, data = versions[rev]
            return self.reply(data, metadata)
        else:
            assert self.path == "/2/files/upload"

        assert args["path"] == "/notes.bin" and args["strict_conflict"]
        if versions:
            assert args["mode"] == {".tag": "update", "update": "100000001"}
        else:
            assert args["mode"] == {".tag": "add"}
        rev = str(100000001 + len(versions))
        metadata = json.dumps(dict(name="notes.bin", id="id:notes", rev=rev, size=len(data),
                                   client_modified="2025-01-01T00:00:00Z",
                                   server_modified="2025-01-01T00:00:00Z"))
        versions[rev] = metadata, data
        self.reply(metadata.encode())

    def reply(self, body, metadata=None):
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream" if metadata else "application/json")
        if metadata:
            self.send_header("Dropbox-API-Result", metadata)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def cli(*args, fails=False):
    output = io.StringIO()
    with patch.object(sys, "argv", ["sekai", "dropbox", *args]), contextlib.redirect_stdout(output):
        try:
            runpy.run_path(str(ROOT / "sekai"), run_name="__main__")
        except SystemExit as exc:
            if not fails or exc.code != 2:
                raise
        else:
            assert not fails
    return output.getvalue().strip()


with HTTPServer(("127.0.0.1", 0), Dropbox) as server, tempfile.TemporaryDirectory() as tmp:
    server.versions = {}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    send = requests.Session.send

    def local(session, request, **kwargs):
        request.url = f"http://127.0.0.1:{server.server_port}" + urlsplit(request.url).path
        kwargs["proxies"] = {}
        return send(session, request, **kwargs)

    with patch.dict(os.environ, DROPBOX_ACCESS_TOKEN="test-token"), \
            patch.object(requests.Session, "send", local), patch.object(dropbox_transfer, "CHUNK", 128):
        source = Path(tmp) / "notes.bin"
        out = Path(tmp) / "original.bin"
        original = bytes(range(256)) + b"tail"
        source.write_bytes(original)
        first = cli("send", str(source), "/notes.bin")
        source.write_bytes(b"edited")
        second = cli("send", str(source), "/notes.bin", "--update", first)
        assert first == "100000001" and second == "100000002"
        assert server.versions[second][1] == b"edited"
        cli("receive", first, "--out", str(out))
        assert out.read_bytes() == original
        with contextlib.redirect_stderr(io.StringIO()):
            cli("receive", second, "--out", str(out), fails=True)
            assert out.read_bytes() == original
            metadata, data = server.versions[first]
            server.versions[first] = metadata, data[:-1]
            partial = Path(tmp) / "partial"
            cli("receive", first, "--out", str(partial), fails=True)
            assert not partial.exists()
    server.shutdown()
