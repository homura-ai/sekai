"""Transfer individual files using rclone's configured mega: remote."""

import os
from pathlib import Path
import subprocess
import tempfile


def run(args, parser):
    if args.action == "send":
        source = Path(args.path).absolute()
        if not source.is_file() or source.is_symlink():
            parser.error("expected a regular local file")
        remote = f"{args.folder}/{source.name}"
    else:
        remote = args.remote
    if "/" not in remote or "\n" in remote or "\r" in remote or "\\" in remote or any(
            part in ("", ".", "..") for part in remote.split("/")):
        parser.error("expected a relative MEGA folder and filename")

    try:
        if args.action == "send":
            # MEGA lacks hashes. Force comparison to fail even for same-size collisions.
            subprocess.run(["rclone", "copyto", "--immutable", "--ignore-times",
                            "--", source, "mega:" + remote], check=True)
            print(remote)
        else:
            output = Path(args.out).absolute()
            if os.path.lexists(output):
                parser.error(f"destination exists: {output}")
            with tempfile.TemporaryDirectory(dir=output.parent) as directory:
                folder, name = remote.rsplit("/", 1)
                staged = Path(directory) / name
                subprocess.run(["rclone", "copy", "--no-traverse", "--files-from-raw", "-",
                                "--", "mega:" + folder, directory],
                               input=(name + "\n").encode(), check=True)
                if not staged.is_file():
                    parser.error("expected a MEGA file")
                os.link(staged, output)
    except subprocess.CalledProcessError:
        parser.error("rclone transfer failed. Check the mega: remote and file path.")
    except OSError as exc:
        parser.error(str(exc))
