"""Run with stock qrcp 0.12.0 on PATH and the Sekai qrcp dependencies."""

import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image


@contextmanager
def peer(*args):
    command = ["qrcp", "--bind", "127.0.0.1", "--interface", "lo", *args]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True,
                          env=dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))) as proc:
        try:
            for line in proc.stdout:
                if line.startswith("http://127.0.0.1:"):
                    break
            else:
                raise RuntimeError("qrcp did not publish a loopback URL")
            # Render the two rows encoded by each terminal block character.
            pixels = []
            for row in proc.stdout:
                row = row.rstrip("\n")
                if not row:
                    break
                width = len(row)
                for white in ("█▀", "█▄"):
                    pixels.extend(255 if c in white else 0 for c in row)
            image = Image.frombytes("L", (width, len(pixels) // width), bytes(pixels))
            image.resize((width * 8, image.height * 8), Image.NEAREST).save(code)
            yield line.strip()
            assert proc.wait(timeout=5) == 0
        finally:
            proc.terminate()


def transfer(*args, success=True):
    result = subprocess.run([sys.executable, str(cli), "qrcp", *args],
                            timeout=20, capture_output=True)
    assert (result.returncode == 0) == success, result.stderr
    assert b"Traceback" not in result.stderr, result.stderr


cli = Path(__file__).resolve().parents[1] / "sekai"
with TemporaryDirectory() as directory:
    root = Path(directory)
    code = root / "screen.png"
    source = root / "hello world.bin"
    source.write_bytes(bytes(range(256)) * 1025)
    copy = root / "copy"
    with peer("send", source):
        transfer("upload", code, source, success=False)
        transfer("download", code, "--out", source, success=False)
        transfer("download", code, "--out", copy)
        assert copy.read_bytes() == source.read_bytes()

    inbox = root / "inbox"
    inbox.mkdir()
    empty = root / "empty"
    empty.touch()
    with peer("receive", "--output", inbox) as url:
        transfer("download", url, "--out", root / "wrong", success=False)
        transfer("upload", code, source, empty)
        for path in (source, empty):
            assert (inbox / path.name).read_bytes() == path.read_bytes()
