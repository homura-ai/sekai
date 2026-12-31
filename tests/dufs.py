"""Run python3 tests/dufs.py with Dufs 0.49.0 and curl on PATH."""

import os
import socket
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote


def sekai(*args, fail=False, password="test"):
    result = subprocess.run(["./sekai", "dufs", url, "--user", "alice", *args],
                            env=dict(os.environ, DUFS_PASSWORD=password),
                            capture_output=True, text=True)
    assert (result.returncode != 0) == fail, result
    return result.stdout.splitlines()


with TemporaryDirectory() as tmp:
    root = Path(tmp)
    share = root / "share"
    (share / "trip notes").mkdir(parents=True)
    source = root / "source"
    source.write_bytes(bytes(range(256)) * 1024)
    out = root / "out"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    server = subprocess.Popen(["dufs", "-b", "127.0.0.1", "-p", port, "--path-prefix", "files",
                               "-A", "-a", "alice:test@/:rw", share],
                              stdout=subprocess.PIPE, text=True)
    try:
        url = server.stdout.readline().strip().split()[-1]
        assert url.startswith("http://127.0.0.1:") and url.endswith("/files/"), url
        sekai("list", password="wrong", fail=True)
        assert sekai("list") == ["trip notes/"]
        name = "雪 & #100%.bin"
        remote = "trip notes/" + name
        sekai("upload", source, remote)
        assert sekai("list", "trip notes") == [name]
        assert sekai("list", "trip notes/") == [name]
        curl = ["curl", "-q", "-fsS", "-u", "alice:test"]
        assert subprocess.check_output([*curl, url + quote(remote)]) == source.read_bytes()
        subprocess.check_call([*curl, "-T", source, url + "peer.bin"])
        sekai("download", "peer.bin", "--out", out)
        assert out.read_bytes() == source.read_bytes()
        source.write_bytes(b"replacement")
        sekai("upload", source, remote, fail=True)
        assert (share / remote).read_bytes() == out.read_bytes()
        sekai("download", remote, "--out", source, fail=True)
        assert source.read_bytes() == b"replacement"
        sekai("download", "trip notes", "--out", root / "dir", fail=True)
        assert not (root / "dir").exists()
        sekai("upload", source, "../outside", fail=True)
    finally:
        server.terminate()
        server.wait()
