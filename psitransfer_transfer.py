"""Upload and retrieve a flat group of files through PsiTransfer."""

from base64 import b64encode
from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import secrets
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


def request(client, method, path, status=200, body=None, **headers):
    client.request(method, path, body, headers)
    reply = client.getresponse()
    if reply.status != status:
        reply.close()
        raise ValueError(f"{method} returned HTTP {reply.status}")
    return reply


def check_name(name, names):
    if (not isinstance(name, str) or not name or name in (".", "..")
            or Path(name).name != name or "\\" in name
            or re.search(r"[\x00-\x1f\x7f]", name) or name.strip() != name):
        raise ValueError(f"unsafe file name: {name!r}")
    if name in names:
        raise ValueError(f"duplicate file name: {name}")
    names.add(name)


def send(client, base, paths):
    names = set()
    for path in paths:
        check_name(path.name, names)
        if not path.is_file():
            raise ValueError(f"expected a regular file: {path}")

    with request(client, "GET", base + "/config.json") as reply:
        config = json.load(reply)
    if config.get("requireBucketPassword"):
        raise ValueError("this server requires password-protected shares")
    sid = secrets.token_hex(16)
    endpoint = base + "/files"
    tus = {"Tus-Resumable": "1.0.0"}
    for path in paths:
        metadata = dict(sid=sid, retention=str(config["defaultRetention"]), name=path.name,
                        type="application/octet-stream")
        encoded = ",".join(k + " " + b64encode(v.encode()).decode() for k, v in metadata.items())
        with path.open("rb") as source:
            size = os.fstat(source.fileno()).st_size
            headers = {"Upload-Length": str(size), "Upload-Metadata": encoded}
            with request(client, "POST", endpoint, 201, b"", **tus, **headers) as reply:
                location = reply.getheader("Location", "")
                reply.read()
            if not re.fullmatch(re.escape(endpoint + "/" + sid + "++") + r"[\w-]+", location):
                raise ValueError("invalid upload location")

            offset = 0
            while True:
                chunk = source.read(5_000_000)
                if (not chunk and offset < size) or offset + len(chunk) > size:
                    raise ValueError(f"file size changed: {path}")
                headers = {"Content-Type": "application/offset+octet-stream",
                           "Upload-Offset": str(offset)}
                with request(client, "PATCH", location, 204, chunk, **tus, **headers) as reply:
                    offset += len(chunk)
                    if reply.getheader("Upload-Offset") != str(offset):
                        raise ValueError("incorrect upload offset")
                    reply.read()
                if offset == size:
                    break

    with request(client, "PATCH", endpoint + "/" + sid + "?lock=yes", 204, b"") as reply:
        reply.read()
    return sid


def receive(client, link, output):
    base, _, sid = link.rpartition("/")
    if not re.fullmatch(r"[\w-]+", sid) or not output.is_dir():
        raise ValueError("expected a PsiTransfer link and an existing destination directory")
    with request(client, "GET", link + ".json") as reply:
        items = json.load(reply)["items"]
    if not isinstance(items, list) or not items:
        raise ValueError("empty or invalid file list")

    names = set()
    files = []
    for item in items:
        name = item["metadata"]["name"]
        check_name(name, names)
        if os.path.lexists(output / name):
            raise FileExistsError(f"destination already exists: {name}")
        key = item["key"]
        if item.get("isPartial") or not re.fullmatch(r"[\w-]+", key):
            raise ValueError("incomplete or invalid file")
        files.append((name, base + "/files/" + sid + "++" + key, item["size"]))

    with TemporaryDirectory(dir=output) as directory:
        for name, target, size in files:
            with (Path(directory) / name).open("xb") as dest:
                with request(client, "GET", target) as reply:
                    shutil.copyfileobj(reply, dest)
                if dest.tell() != size:
                    raise ValueError(f"incomplete download: {name}")
            os.link(Path(directory) / name, output / name)


def run(args, parser):
    try:
        sending = args.action == "send"
        url = urlsplit(args.server if sending else args.link)
        if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
                or url.query or url.fragment):
            raise ValueError("expected an HTTP(S) PsiTransfer URL")
        client = HTTPSConnection if url.scheme == "https" else HTTPConnection
        path = url.path.rstrip("/")
        with closing(client(url.hostname, url.port)) as connection:
            if sending:
                sid = send(connection, path, [Path(p) for p in args.paths])
                print(url._replace(path=path + "/" + sid).geturl())
            else:
                receive(connection, path, Path(args.out))
    except (KeyError, TypeError, AttributeError):
        parser.exit(1, "psitransfer: invalid server response\n")
    except (OSError, HTTPException, ValueError) as error:
        parser.exit(1, f"psitransfer: {error}\n")
