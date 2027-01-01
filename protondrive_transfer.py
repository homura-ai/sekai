"""Transfer individual Proton Drive files through a named rclone remote."""

import json
import os
from pathlib import Path
import subprocess
import tempfile


def run(args, parser):
    if not args.remote or any(c in args.remote for c in ":,\\/"):
        parser.error("use a configured rclone remote name without a colon")
    if any(part in ("", ".", "..") for part in args.remote_path.split("/")):
        parser.error("expected a relative Drive path including the filename")
    remote = f"{args.remote}:{args.remote_path}"

    def rclone(*command, capture=False):
        return subprocess.run(
            ["rclone", "--protondrive-original-file-size", *command],
            check=True, stdout=subprocess.PIPE if capture else None,
        ).stdout

    try:
        if args.action == "send":
            source = Path(args.path).resolve(strict=True)
            if not source.is_file():
                parser.error("expected a regular local file")
            # Force a transfer decision even for identical sizes and timestamps.
            rclone("copyto", "--immutable", "--ignore-times", "--ignore-existing=false",
                   "--", str(source), remote)
            return

        target = Path(args.out)
        if os.path.lexists(target):
            parser.error(f"destination already exists: {target}")
        info = json.loads(rclone("lsjson", "--stat", "--", remote, capture=True))
        if info["IsDir"]:
            parser.error("expected a file, got a Drive folder")
        with tempfile.TemporaryDirectory(dir=target.parent) as directory:
            staged = Path(directory).absolute() / "download"
            rclone("copyto", "--", remote, str(staged))
            os.link(staged, target)
    except subprocess.CalledProcessError as exc:
        parser.error(f"rclone failed (exit {exc.returncode})")
    except OSError as exc:
        parser.error(str(exc))
