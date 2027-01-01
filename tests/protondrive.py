"""Exercise sekai and stock rclone against an isolated remote or a test account."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

sekai = str(Path(__file__).resolve().parents[1] / "sekai")
env = os.environ.copy()
remote = env.get("SEKAI_TEST_PROTON_REMOTE")


def run(*args, fail=False):
    result = subprocess.run(args, env=env, capture_output=True)
    assert (result.returncode != 0) == fail, (args, result.stderr)
    return result.stdout


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    if not remote:
        remote = "fixture"
        env = {k: v for k, v in env.items() if not k.startswith("RCLONE_")}
        env.update(RCLONE_CONFIG=os.devnull, RCLONE_CONFIG_FIXTURE_TYPE="alias",
                   RCLONE_CONFIG_FIXTURE_REMOTE=str(root / "drive"))
        env["RCLONE_CONFIG_EMPTY_TYPE"] = "protondrive"
        run(sekai, "protondrive", "--remote", "empty", "receive", "file",
            "--out", root / "unauthenticated", fail=True)
        assert not (root / "unauthenticated").exists()
    else:
        configured = json.loads(run("rclone", "listremotes", "--json"))
        if not any(r["name"] == remote and r["type"] == "protondrive" for r in configured):
            raise ValueError("expected a configured protondrive remote")
    assert b"protondrive" in run("rclone", "help", "backend", "protondrive")
    cli = (sekai, "protondrive", "--remote", remote)
    source = root / "payload.bin"
    output = root / "saved.bin"
    payload = os.urandom(4 * 1024 * 1024 + 17)
    source.write_bytes(payload)
    folder = f"sekai-{uuid.uuid4().hex}"
    path = f"{folder}/test file 雪.bin"
    address = f"{remote}:{path}"
    run(*cli, "send", source, path)
    assert run("rclone", "cat", address) == payload
    source.write_bytes(b"x" * len(payload))
    env["RCLONE_IGNORE_EXISTING"] = "true"
    run(*cli, "send", source, path, fail=True)
    run(*cli, "receive", path, "--out", output)
    assert output.read_bytes() == payload
    output.write_bytes(b"keep")
    run(*cli, "receive", path, "--out", output, fail=True)
    assert output.read_bytes() == b"keep"
    for invalid in (folder, path + ".missing", "../escape"):
        run(*cli, "receive", invalid, "--out", root / "failed", fail=True)
        assert not (root / "failed").exists()
    print(f"Verified {len(payload)} bytes via {address}")
