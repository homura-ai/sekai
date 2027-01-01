"""Exercise Sekai and stock rclone with a disposable folder."""
import os
from pathlib import Path
import subprocess


SEKAI = Path(__file__).resolve().parents[1] / "sekai"


def check(backend, directory):
    def run(*args, fails=False):
        result = subprocess.run(args, capture_output=True, env=env)
        assert bool(result.returncode) == fails, (args, result.stderr)
        return result.stdout

    root = Path(directory)
    env = {k: v for k, v in os.environ.items() if not k.startswith("RCLONE_")}
    env.update(RCLONE_CONFIG=os.devnull, **{
        f"RCLONE_CONFIG_{backend.upper()}_TYPE": "alias",
        f"RCLONE_CONFIG_{backend.upper()}_REMOTE": str(root / "cloud"),
    })
    source = root / "test file.bin"
    output = root / "saved"
    data = bytes(range(256)) * 1025
    source.write_bytes(data)
    remote = "private/sub/test file.bin"
    assert run(SEKAI, backend, "send", source, "--folder", "private/sub") == (remote + "\n").encode()
    assert run("rclone", "cat", f"{backend}:{remote}") == data
    source.write_bytes(data[::-1])
    run(SEKAI, backend, "send", source, "--folder", "private/sub", fails=True)
    assert run("rclone", "cat", f"{backend}:{remote}") == data

    run("rclone", "copyto", source, f"{backend}:private/from client")
    run(SEKAI, backend, "receive", "private/from client", "--out", output)
    run(SEKAI, backend, "receive", remote, "--out", output, fails=True)
    assert output.read_bytes() == data[::-1]
    for name in ("private/sub", "private/missing", "../outside", "/absolute", "root-file"):
        run(SEKAI, backend, "receive", name, "--out", root / "failed", fails=True)
        assert not (root / "failed").exists()
    run(SEKAI, backend, "send", root, "--folder", "private", fails=True)
    run(SEKAI, backend, "send", source, "--folder", "../outside", fails=True)
