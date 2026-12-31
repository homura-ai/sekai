"""Resume with copyparty's u2c and verify the server-assigned file."""

import http.client
import os
import subprocess
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


def verify(source, url):
    connection = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    headers = {}
    if os.environ.get("U2C_PW"):
        headers["PW"] = os.environ["U2C_PW"]
    with closing(connection(url.netloc)) as conn:
        target = url.path + ("?" + url.query if url.query else "")
        conn.request("GET", target, headers=headers)
        with conn.getresponse() as response, source.open("rb") as local:
            if response.status != 200:
                raise ValueError("verification download returned HTTP %d" % response.status)
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    if local.read(1):
                        raise ValueError("verification failed: truncated download")
                    return
                if local.read(len(block)) != block:
                    raise ValueError("verification failed: contents differ")


def run(args, parser):
    source = Path(args.path)
    if not source.is_file():
        parser.error("expected a local file")
    try:
        folder = urlsplit(args.url)
        if (folder.scheme not in ("http", "https") or not folder.hostname
                or folder.username is not None or folder.query or folder.fragment):
            parser.error("expected an HTTP(S) folder URL without credentials, query or fragment")
        with TemporaryDirectory() as directory:
            links = Path(directory) / "links"
            result = subprocess.run(["u2c", "-uf", str(links), "--", args.url, str(source.absolute())])
            if result.returncode:
                raise SystemExit(result.returncode)
            entries = links.read_text(encoding="utf-8").splitlines()
        if len(entries) != 1 or urlsplit(entries[0])[:2] != folder[:2]:
            parser.error("u2c did not return one download link on the destination server")
        verify(source, urlsplit(entries[0]))
        print("Verified", entries[0])
    except (OSError, ValueError, http.client.HTTPException) as exc:
        parser.error(str(exc))
