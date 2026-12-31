"""Create or resume a known-length tus 1.0 upload."""

from base64 import b64encode
from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection, HTTPException
import os
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit


def origin(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
        raise ValueError("expected an HTTP(S) URL without credentials")
    return parts.scheme, parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)


def request(method, url, body=None, **headers):
    scheme, host, port = origin(url)
    connection = HTTPSConnection if scheme == "https" else HTTPConnection
    parts = urlsplit(url)
    target = (parts.path or "/") + ("?" + parts.query if parts.query else "")
    with closing(connection(host, port)) as client:
        client.request(method, target or "/", body, {"Tus-Resumable": "1.0.0", **headers})
        with client.getresponse() as reply:
            expected = {"POST": (201,), "HEAD": (200, 204), "PATCH": (204,)}
            if reply.status not in expected[method]:
                raise ValueError(f"{method} returned HTTP {reply.status}")
            if reply.getheader("Tus-Resumable") != "1.0.0":
                raise ValueError("expected a tus 1.0 response")
            return reply.headers


def position(url, size):
    headers = request("HEAD", url)
    if headers.get("Upload-Length") != str(size):
        raise ValueError("upload length does not match the local file")
    offset = headers.get("Upload-Offset", "")
    if not re.fullmatch("[0-9]+", offset) or int(offset) > size:
        raise ValueError("invalid upload offset")
    return int(offset)


def run(args, parser):
    try:
        path = Path(args.path)
        if not path.is_file():
            raise ValueError(f"expected a regular file: {path}")
        with path.open("rb") as source:
            size = os.fstat(source.fileno()).st_size
            url = args.url
            if args.action == "send":
                name = b64encode(path.name.encode()).decode()
                headers = request("POST", url, b"", **{
                    "Upload-Length": str(size), "Upload-Metadata": "filename " + name})
                location = headers.get("Location")
                if not location:
                    raise ValueError("missing upload location")
                upload = urljoin(url, location)
                if origin(upload) != origin(url):
                    raise ValueError("refusing a cross-origin upload location")
                url = upload
                print(url, flush=True)

            offset = position(url, size)
            source.seek(offset)
            while offset < size:
                chunk = source.read(min(4 * 1024 * 1024, size - offset))
                if not chunk:
                    raise ValueError("local file shortened during upload")
                headers = request("PATCH", url, chunk, **{
                    "Content-Type": "application/offset+octet-stream",
                    "Upload-Offset": str(offset)})
                offset += len(chunk)
                if headers.get("Upload-Offset") != str(offset):
                    raise ValueError("incorrect PATCH offset")
            if position(url, size) != size:
                raise ValueError("server reports an incomplete upload")
    except (OSError, HTTPException, ValueError) as error:
        parser.error(str(error))
