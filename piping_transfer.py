"""Stream one file through Piping Server."""

from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection, HTTPException
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


def response(connection):
    reply = connection.getresponse()
    if reply.status != 200:
        reply.close()
        raise ValueError(f"Piping Server returned HTTP {reply.status}")
    return reply


def send(connection, target, path):
    if not path.is_file():
        raise ValueError(f"expected a regular file: {path}")
    with path.open("rb") as source:
        headers = {"Content-Length": str(os.fstat(source.fileno()).st_size),
                   "Content-Type": "application/octet-stream"}
        connection.request("PUT", target, source, headers)
    # The server sends 200 as soon as it starts waiting for a receiver.
    with response(connection) as reply:
        if b"All receiver(s) was/were received successfully." not in reply.read(4096):
            raise ValueError("Piping Server did not confirm delivery")


def receive(connection, target, path):
    if os.path.lexists(path):
        raise FileExistsError(f"destination already exists: {path}")
    with TemporaryDirectory(dir=path.parent) as directory:
        pending = Path(directory) / "download"
        with pending.open("xb") as output:
            connection.request("GET", target)
            with response(connection) as reply:
                length = reply.length
                shutil.copyfileobj(reply, output)
                if length is not None and output.tell() != length:
                    raise ValueError("incomplete download")
        # Publish without overwriting a file created during the transfer.
        os.link(pending, path)


def run(args, parser):
    try:
        url = urlsplit(args.url)
        if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
                or url.fragment or url.path in ("", "/", "/noscript", "/version", "/help",
                                                "/favicon.ico", "/robots.txt")
                or any(part in (".", "..") for part in url.path.split("/"))):
            raise ValueError("expected an HTTP(S) Piping Server URL with a shared path")
        target = url.path + ("?" + url.query if url.query else "")
        client = HTTPSConnection if url.scheme == "https" else HTTPConnection
        with closing(client(url.hostname, url.port)) as connection:
            if args.action == "send":
                send(connection, target, Path(args.path))
            else:
                receive(connection, target, Path(args.out))
    except (OSError, HTTPException, ValueError) as error:
        parser.exit(1, f"piping: {error}\n")
