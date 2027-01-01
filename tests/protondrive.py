"""Exercise sekai and stock rclone against an isolated remote or a test account."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

from rclone_folder import check

sekai = str(Path(__file__).resolve().parents[1] / "sekai")
env = os.environ.copy()
remote = "protondrive"


def run(*args, fail=False):
    result = subprocess.run(args, env=env, capture_output=True)
    assert (result.returncode != 0) == fail, (args, result.stderr)
    return result.stdout


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    if env.get("SEKAI_TEST_PROTON_LIVE") != "1":
        check(remote, directory)
        env = {k: v for k, v in env.items() if not k.startswith("RCLONE_")}
        env.update(RCLONE_CONFIG=os.devnull, RCLONE_CONFIG_PROTONDRIVE_TYPE="protondrive",
                   RCLONE_CONFIG_PROTONDRIVE_REMOTE=str(root / "drive"))
        run(sekai, remote, "receive", "folder/file",
            "--out", root / "unauthenticated", fail=True)
        assert not (root / "unauthenticated").exists()
        env["RCLONE_CONFIG_PROTONDRIVE_TYPE"] = "alias"
    else:
        configured = json.loads(run("rclone", "listremotes", "--json"))
        if not any(r["name"] == remote and r["type"] == "protondrive" for r in configured):
            raise ValueError("expected a configured protondrive remote")
    assert b"protondrive" in run("rclone", "help", "backend", "protondrive")
    cli = (sekai, remote)
    source = root / "test file 雪.bin"
    output = root / "saved.bin"
    payload = os.urandom(4 * 1024 * 1024 + 17)
    source.write_bytes(payload)
    folder = f"sekai-{uuid.uuid4().hex}"
    path = f"{folder}/{source.name}"
    address = f"{remote}:{path}"
    run(*cli, "send", source, "--folder", folder)
    assert run("rclone", "cat", address) == payload
    source.write_bytes(b"x" * len(payload))
    env["RCLONE_IGNORE_EXISTING"] = "true"
    run(*cli, "send", source, "--folder", folder, fail=True)
    run(*cli, "receive", path, "--out", output)
    assert output.read_bytes() == payload
    output.write_bytes(b"keep")
    run(*cli, "receive", path, "--out", output, fail=True)
    assert output.read_bytes() == b"keep"
    for invalid in (folder + "/sub", path + ".missing", "../escape"):
        run(*cli, "receive", invalid, "--out", root / "failed", fail=True)
        assert not (root / "failed").exists()
    print(f"Verified {len(payload)} bytes via {address}")
