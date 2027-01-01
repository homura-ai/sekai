"""Exchange a file with Safari via the system file picker."""

from html import escape
from ipaddress import IPv4Address
import os
from pathlib import Path
import secrets
from tempfile import NamedTemporaryFile


def run(args, parser):
    try:
        from werkzeug.serving import make_server, WSGIRequestHandler
        from werkzeug.utils import send_file
        from werkzeug.wrappers import Request, Response
    except ImportError:
        parser.error("install Werkzeug with python3 -m pip install Werkzeug")

    try:
        address = IPv4Address(args.bind)
    except ValueError:
        parser.error("--bind needs a local IPv4 address")
    if address.is_unspecified or address.is_multicast:
        parser.error("--bind needs a specific local IPv4 address")

    sending = args.action == "send"
    path = Path(args.path if sending else args.out).absolute()
    if sending:
        download_name = path.name
        if not path.is_file():
            parser.error("send requires a regular file")
        path = path.resolve()
    if not sending and (not path.parent.is_dir() or os.path.lexists(path)):
        parser.error("--out must be a new file in an existing directory")

    route = "/" + secrets.token_urlsafe(24) + "/"

    class PrivateHandler(WSGIRequestHandler):
        def log_request(self, *args, **kwargs):
            pass  # Keep the secret URL out of access logs.

    def page(body):
        return Response(
            '<!doctype html><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Sekai</title><h1>iCloud Drive</h1>' + body,
            mimetype="text/html",
        )

    def transfer(request):
        if sending and request.path == route + "file" and request.method in ("GET", "HEAD"):
            return send_file(path, request.environ, as_attachment=True, download_name=download_name,
                             mimetype="application/octet-stream")
        if request.path != route:
            return Response("Unknown transfer", 404)
        if request.method == "GET":
            if sending:
                return page('<p>Save the download to iCloud Drive in Files.</p>'
                            f'<a href="file" download>Download {escape(download_name)}</a>')
            return page('<p>Choose a file from iCloud Drive in Files.</p>'
                        '<form method="post" enctype="multipart/form-data">'
                        '<input type="file" name="file" required>'
                        '<button>Send to Sekai</button></form>')
        if sending or request.method != "POST":
            return Response("Unsupported method", 405)
        upload = request.files.get("file")
        if not upload:
            return Response("Choose a file", 400)
        with NamedTemporaryFile(dir=path.parent) as staged:
            upload.save(staged)
            staged.flush()
            try:
                os.link(staged.name, path)
            except FileExistsError:
                return Response("Destination already exists", 409)
        print(f"Saved {path}", flush=True)
        return page("<p>File saved. You can close this page.</p>")

    @Request.application
    def app(request):
        response = transfer(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; form-action 'self'; frame-ancestors 'none'"
        )
        return response

    with make_server(str(address), 0, app, threaded=True, request_handler=PrivateHandler) as server:
        print(f"http://{address}:{server.server_port}{route}", flush=True)
        print("Open privately in Safari on a trusted network. Press Ctrl+C to stop.", flush=True)
        server.serve_forever()
