"""Exercise Sekai and stock rclone with a disposable folder."""
import os
from pathlib import Path
import subprocess
import tempfile


SEKAI = Path(__file__).resolve().parents[1] / "sekai"


def run(*args, fails=False):
    result = subprocess.run(args, capture_output=True, env=env)
    assert bool(result.returncode) == fails, (args, result.stderr)
    return result.stdout


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    env = {k: v for k, v in os.environ.items() if not k.startswith("RCLONE_")}
    env.update(RCLONE_CONFIG=os.devnull, RCLONE_CONFIG_MEGA_TYPE="alias",
               RCLONE_CONFIG_MEGA_REMOTE=str(root / "cloud"))
    source = root / "test file.bin"
    output = root / "saved"
    data = bytes(range(256)) * 1025
    source.write_bytes(data)
    remote = "private/sub/test file.bin"
    run(SEKAI, "mega", "send", source, "--folder", "private/sub")
    assert run("rclone", "cat", "mega:" + remote) == data
    source.write_bytes(data[::-1])
    run(SEKAI, "mega", "send", source, "--folder", "private/sub", fails=True)
    assert run("rclone", "cat", "mega:" + remote) == data

    run("rclone", "copyto", source, "mega:private/from client")
    run(SEKAI, "mega", "receive", "private/from client", "--out", output)
    run(SEKAI, "mega", "receive", remote, "--out", output, fails=True)
    assert output.read_bytes() == data[::-1]
    for name in ("private/sub", "private/missing", "../outside", "/absolute", "root-file"):
        run(SEKAI, "mega", "receive", name, "--out", root / "failed", fails=True)
        assert not (root / "failed").exists()
    run(SEKAI, "mega", "send", root, "--folder", "private", fails=True)
    run(SEKAI, "mega", "send", source, "--folder", "../outside", fails=True)
