"""Run with python tests/drive.py and google-api-python-client installed."""

import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import threading
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from google.auth.credentials import AnonymousCredentials
import httplib2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class Drive(BaseHTTPRequestHandler):
    def do_POST(self):
        url = urlsplit(self.path)
        assert url.path == "/upload/drive/v3/files"
        assert parse_qs(url.query)["uploadType"] == ["resumable"]
        self.server.metadata = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/session")
        self.end_headers()

    def do_PUT(self):
        assert self.path == "/session"
        self.server.data = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"id":"file_42"}')

    def do_GET(self):
        url = urlsplit(self.path)
        assert parse_qs(url.query)["alt"] == ["media"]
        if url.path != "/drive/v3/files/file_42":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(self.server.data)))
        self.end_headers()
        self.wfile.write(self.server.data)


def cli(*args, fails=False):
    output = io.StringIO()
    with patch.object(sys, "argv", ["sekai", "drive", *args]), contextlib.redirect_stdout(output):
        try:
            runpy.run_path(str(ROOT / "sekai"), run_name="__main__")
        except SystemExit as exc:
            if not fails or exc.code != 2:
                raise
        else:
            assert not fails
    return output.getvalue().strip()


with HTTPServer(("127.0.0.1", 0), Drive) as server, tempfile.TemporaryDirectory() as tmp:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    request = httplib2.Http.request

    def local(http, uri, *args, **kwargs):
        url = urlsplit(uri)
        return request(http, url._replace(scheme="http", netloc=f"127.0.0.1:{server.server_port}").geturl(),
                       *args, **kwargs)

    with patch("google.auth.default", return_value=(AnonymousCredentials(), None)), \
            patch.object(httplib2.Http, "request", local):
        source = Path(tmp) / "trip notes.bin"
        source.write_bytes(bytes(range(256)) * 1025)
        file_id = cli("send", "--folder", "folder-7", str(source))
        assert file_id == "file_42"
        assert server.metadata == {"name": source.name, "parents": ["folder-7"]}
        assert server.data == source.read_bytes()
        out = Path(tmp) / "saved"
        cli("receive", file_id, "--out", str(out))
        assert out.read_bytes() == source.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()):
            cli("receive", "missing", "--out", str(source), fails=True)
            assert source.read_bytes() == server.data
            cli("receive", "missing", "--out", str(out) + ".failed", fails=True)
            assert not Path(str(out) + ".failed").exists()
    server.shutdown()
