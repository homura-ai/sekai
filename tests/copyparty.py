"""Run with copyparty 1.20.29 and its u2c on PATH."""

import base64
import hashlib
import json
import os
import socket
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen


def interrupt(url, source, chunks):
    # End an up2k session after one chunk, before handing it to stock u2c.
    hashes = [base64.urlsafe_b64encode(hashlib.sha512(c).digest()[:33]).decode()
              for c in chunks]
    body = json.dumps(dict(name=source.name, size=source.stat().st_size,
                           lmod=int(source.stat().st_mtime), hash=hashes)).encode()

    def handshake():
        with urlopen(Request(url, body, {"Content-Type": "application/json"})) as response:
            return json.load(response)

    session = handshake()
    headers = {"Content-Type": "application/octet-stream", "X-Up2k-Wark": session["wark"],
               "X-Up2k-Hash": hashes[0]}
    with urlopen(Request(url, chunks[0], headers)) as response:
        response.read()
    assert handshake()["hash"] == hashes[1:]


with TemporaryDirectory() as directory:
    root = Path(directory)
    dest = root / "dest"
    dest.mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = "http://127.0.0.1:%d/" % port
    env = dict(os.environ, HOME=directory, XDG_CONFIG_HOME=directory, U2C_PW="")
    command = ["copyparty", "-i", "127.0.0.1", "-p", str(port), "-v", str(dest) + "::rw",
               "-e2d", "--wram", "--no-thumb", "--no-mutagen"]
    log = root / "server.log"
    with log.open("wb") as output, subprocess.Popen(command, env=env, stdout=output) as server:
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("copyparty exited")
                try:
                    with urlopen(url):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("copyparty did not start")

            source = root / "resume #1.bin"
            chunks = [os.urandom(1024 * 1024), os.urandom(23)]
            source.write_bytes(b"".join(chunks))
            interrupt(url, source, chunks)
            upload = [str(Path(__file__).resolve().parents[1] / "sekai"),
                      "copyparty", "upload", url, str(source)]
            result = subprocess.run(upload, env=env, capture_output=True, timeout=30)
            assert result.returncode == 0, result
            assert ("Verified " + url + "resume%20%231.bin").encode() in result.stdout
            remote = dest / source.name
            assert remote.read_bytes() == source.read_bytes()

            # The index still reports a complete file after on-disk corruption.
            with remote.open("r+b") as f:
                f.write(bytes([chunks[0][0] ^ 1]))
            result = subprocess.run(upload, env=env, capture_output=True, timeout=30)
            assert result.returncode != 0 and b"contents differ" in result.stderr, result
        finally:
            server.terminate()

    writes = [line for line in log.read_bytes().splitlines() if b"LOG: writing " in line
              and b".PARTIAL" in line]
    assert len(writes) == 2 and b"[1048576]+23 " in writes[1], writes
