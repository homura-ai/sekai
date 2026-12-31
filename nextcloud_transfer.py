"""Single-file WebDAV transfers for Nextcloud accounts and public links."""

import base64
import http.client
import os
import shutil
from contextlib import closing
from pathlib import Path
from urllib.parse import quote, urlsplit


def transfer(args):
    server = urlsplit(args.server)
    if (server.scheme not in ("https", "http") or not server.hostname
            or server.username is not None or server.query or server.fragment):
        raise ValueError("expected a Nextcloud installation URL without credentials, query or fragment")
    if server.scheme == "http" and server.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("use HTTPS outside localhost")

    headers = {"X-Requested-With": "XMLHttpRequest"}
    identity = args.user if args.user is not None else args.share
    if not identity or identity in (".", "..") or "/" in identity or ":" in identity:
        raise ValueError("invalid user ID or share token")
    if args.user is not None:
        endpoint = "remote"
        username = args.user
        password = os.environ.get("NEXTCLOUD_PASSWORD")
        if not password:
            raise ValueError("set NEXTCLOUD_PASSWORD to your app password")
    else:
        endpoint = "public"
        username = "anonymous"
        password = os.environ.get("NEXTCLOUD_SHARE_PASSWORD")
    if password:
        auth = (username + ":" + password).encode()
        headers["Authorization"] = "Basic " + base64.b64encode(auth).decode("ascii")

    target = server.path.rstrip("/") + "/" + endpoint + ".php/dav/files/" + quote(identity)
    if not (args.share and args.action == "download" and args.remote == "."):
        if any(part in ("", ".", "..") for part in args.remote.split("/")):
            raise ValueError("expected a relative remote filename")
        target += "/" + quote(args.remote)

    connection = http.client.HTTPSConnection if server.scheme == "https" else http.client.HTTPConnection
    path = Path(args.path)
    with closing(connection(server.netloc)) as conn:
        if args.action == "upload":
            if not path.is_file():
                raise ValueError("expected a local file")
            with path.open("rb") as source:
                headers["Content-Length"] = str(os.fstat(source.fileno()).st_size)
                headers["If-None-Match"] = "*"
                conn.request("PUT", target, source, headers)
            with conn.getresponse() as response:
                if response.status not in (200, 201, 204):
                    raise ValueError("upload returned HTTP %d" % response.status)
        else:
            conn.request("GET", target, headers=headers)
            with conn.getresponse() as response:
                if response.status != 200:
                    raise ValueError("download returned HTTP %d" % response.status)
                output = path.open("xb")
                try:
                    with output:
                        shutil.copyfileobj(response, output)
                        if response.length:
                            raise ValueError("incomplete download")
                except BaseException:
                    path.unlink()
                    raise


def run(args, parser):
    try:
        transfer(args)
    except (OSError, ValueError, http.client.HTTPException) as exc:
        parser.error(str(exc))
