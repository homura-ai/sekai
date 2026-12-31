"""Run with python tests/box.py and boxsdk 10 installed."""

import contextlib
from email.parser import BytesParser
from email.policy import default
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

from box_sdk_gen import BaseUrls, BoxClient, NetworkSession

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class Box(BaseHTTPRequestHandler):
    def reply(self, status, body, mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        assert self.path == "/api/2.0/files/content"
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers["Authorization"] == "Bearer viewer":
            self.reply(403, b'{"type":"error","status":403,"code":"access_denied_insufficient_permissions"}')
            return
        assert self.headers["Authorization"] == "Bearer editor"
        header = f"Content-Type: {self.headers['Content-Type']}\r\n\r\n".encode()
        parts = BytesParser(policy=default).parsebytes(header + body)
        attributes, file = parts.iter_parts()
        assert json.loads(attributes.get_payload(decode=True)) == {
            "parent": {"id": "42"}, "name": "trip notes.bin"}
        assert file.get_param("name", header="content-disposition") == "file"
        self.server.data = file.get_payload(decode=True)
        self.reply(201, b'{"total_count":1,"entries":[{"type":"file","id":"81","etag":"0","name":"trip notes.bin"}]}')

    def do_GET(self):
        assert self.headers["Authorization"] == "Bearer viewer"
        if self.path == "/2.0/files/82/content":
            self.reply(202, b"")
            return
        assert self.path == "/2.0/files/81/content"
        self.reply(200, self.server.data, "application/octet-stream")


def cli(token, *args, error=None):
    output, errors = io.StringIO(), io.StringIO()
    with patch.dict(os.environ, BOX_ACCESS_TOKEN=token), \
            patch.object(sys, "argv", ["sekai", "box", *args]), \
            contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
        try:
            runpy.run_path(str(ROOT / "sekai"), run_name="__main__")
        except SystemExit as exc:
            assert exc.code == 2 and error and error in errors.getvalue(), errors.getvalue()
        else:
            assert error is None
    return output.getvalue().strip()


with HTTPServer(("127.0.0.1", 0), Box) as server, tempfile.TemporaryDirectory() as tmp:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    session = NetworkSession(base_urls=BaseUrls(base_url=url, upload_url=url + "/api"))
    source = Path(tmp, "trip notes.bin")
    target = Path(tmp, "saved.bin")
    source.write_bytes(bytes(range(256)) * 513)
    with patch("box_sdk_gen.BoxClient", lambda auth: BoxClient(auth, network_session=session)):
        send = ("send", "--folder", "42", str(source))
        file_id = cli("editor", *send)
        assert file_id == "81" and server.data == source.read_bytes()
        cli("viewer", *send, error="403")
        cli("viewer", "receive", "82", "--out", str(target), error="preparing")
        assert not target.exists()
        cli("viewer", "receive", file_id, "--out", str(target))
        assert target.read_bytes() == source.read_bytes()
        cli("viewer", "receive", "82", "--out", str(target), error="File exists")
        assert target.read_bytes() == source.read_bytes()
    server.shutdown()
