"""Run python3 tests/smb.py PORT SHARE against a writable loopback guest share."""

import os
import resource
import subprocess
import sys
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory


port, share = sys.argv[1:]
directory = "sekai test " + uuid.uuid4().hex
remote = directory + "/photo 1.bin"


def sekai(*args, fail=False, preexec_fn=None):
    result = subprocess.run(["./sekai", "smb", "127.0.0.1", "--port", port, "--guest", *args],
                            capture_output=True, text=True, preexec_fn=preexec_fn)
    assert (result.returncode != 0) == fail, result
    assert "Traceback" not in result.stderr, result
    return result.stdout


def samba(command, **options):
    return subprocess.run(["smbclient", "-U", "guest", "-N", "-E", "-p", port,
                           "//127.0.0.1/" + share, "-c", command], check=True, **options)


assert share in sekai("shares")
samba(f'mkdir "{directory}"')
try:
    with TemporaryDirectory() as tmp:
        source, out = Path(tmp) / "input; file", Path(tmp) / "output"
        data = os.urandom(524288)
        source.write_bytes(data)
        assert directory in sekai("list", share)
        if Path("/proc/self/mem").exists():
            # Opening succeeds, but reading at offset zero fails on Linux.
            sekai("upload", share, "/proc/self/mem", remote, fail=True)
        sekai("upload", share, source, remote)
        source.write_bytes(b"changed")
        sekai("upload", share, source, remote, fail=True)
        listing = sekai("list", share, directory)
        assert "photo 1.bin" in listing and ".sekai-" not in listing, listing
        assert samba(f'get "{remote}" -', stdout=subprocess.PIPE).stdout == data

        samba(f'put - "{remote}"', input=data[::-1])
        sekai("download", share, remote + ".missing", "--out", out, fail=True)
        assert not out.exists()
        sekai("download", share, remote, "--out", out, fail=True,
              preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (100, 100)))
        assert not out.exists()
        sekai("download", share, remote, "--out", out)
        assert out.read_bytes() == data[::-1]
        sekai("download", share, remote, "--out", source, fail=True)
        assert source.read_bytes() == b"changed"
        sekai("upload", share, source, remote + "; ls", fail=True)
finally:
    samba(f'del "{remote}"; rmdir "{directory}"')
