"""Run with a dedicated OnionShare Tor control port and a client Tor SOCKS port."""

import json
import os
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


@contextmanager
def peer(*args):
    command = ["onionshare-cli", "--config", str(config), "--public", *args]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          env=dict(os.environ, HOME=str(root), PYTHONUNBUFFERED="1")) as proc:
        try:
            log = []
            for line in proc.stdout:
                if re.fullmatch(r"http://[a-z2-7]{56}\.onion", line.strip()):
                    yield line.strip()
                    return
                log.append(line)
            raise RuntimeError("OnionShare exited before publishing a link\n" + "".join(log))
        finally:
            proc.terminate()


def transfer(*args, success=True):
    result = subprocess.run([sys.executable, str(cli), "onionshare", "--socks-port",
                             socks_port, *args], timeout=120, capture_output=True)
    assert (result.returncode == 0) == success, result.stderr


control_port, socks_port = sys.argv[1:]
cli = Path(__file__).resolve().parents[1] / "sekai"
with TemporaryDirectory() as tmp:
    root = Path(tmp)
    config = root / "config.json"
    config.write_text(json.dumps({"connection_type": "control_port",
                                  "control_port_port": int(control_port)}))
    first = root / "sample data.bin"
    first.write_bytes(os.urandom(300000))
    second = root / "notes.txt"
    second.write_bytes(b"sekai\n")
    out = root / "shared.zip"
    inbox = root / "inbox"
    inbox.mkdir()
    transfer("upload", "http://example.org", first, success=False)
    with peer(first) as link:
        single = root / "download.bin"
        transfer("download", link + "/download", "--out", single)
        assert single.read_bytes() == first.read_bytes()
        print("OnionShare single-file download verified")
    with peer(first, second) as link:
        transfer("download", link, "--out", second, success=False)
        assert second.read_bytes() == b"sekai\n"
        transfer("download", link + "/", "--out", out)
        with ZipFile(out) as archive:
            for path in (first, second):
                assert archive.read(path.name) == path.read_bytes()
        print("OnionShare download verified")
    with peer("--receive", "--disable-files", "--data-dir", inbox) as link:
        transfer("upload", link, first, success=False)
        assert not any(p.is_file() for p in inbox.rglob("*"))
        print("OnionShare upload rejection verified")
    with peer("--receive", "--data-dir", inbox) as link:
        transfer("download", link, "--out", root / "wrong", success=False)
        assert not (root / "wrong").exists()
        unusual = root / "trailing\\"
        unusual.write_bytes(b"backslash")
        transfer("upload", link, unusual)
        assert [p.read_bytes() for p in inbox.rglob("*") if p.is_file()] == [b"backslash"]
        transfer("upload", link, first, second, unusual)
        assert sorted(p.read_bytes() for p in inbox.rglob("*") if p.is_file()) == sorted(
            [first.read_bytes(), second.read_bytes(), b"backslash", b"backslash"])
        print("OnionShare upload verified")
