"""Transfer individual files using rclone's configured cloud remote."""

import os
from pathlib import Path
import subprocess
import tempfile


def run(args, parser):
    prefix = args.backend + ":"
    client = ["rclone"]
    if args.backend == "protondrive":
        client.append("--protondrive-original-file-size")
    if args.action == "send":
        source = Path(args.path).absolute()
        if not source.is_file() or source.is_symlink():
            parser.error("expected a regular local file")
        remote = f"{args.folder}/{source.name}"
    else:
        remote = args.remote
    if "/" not in remote or "\n" in remote or "\r" in remote or "\\" in remote or any(
            part in ("", ".", "..") for part in remote.split("/")):
        parser.error("expected a relative folder and filename")

    try:
        if args.action == "send":
            # MEGA lacks hashes. Force comparison to fail even for same-size collisions.
            subprocess.run([*client, "copyto", "--immutable", "--ignore-times", "--ignore-existing=false",
                            "--", source, prefix + remote], check=True)
            print(remote)
        else:
            output = Path(args.out).absolute()
            if os.path.lexists(output):
                parser.error(f"destination exists: {output}")
            with tempfile.TemporaryDirectory(dir=output.parent) as directory:
                folder, name = remote.rsplit("/", 1)
                staged = Path(directory) / name
                subprocess.run([*client, "copy", "--no-traverse", "--files-from-raw", "-",
                                "--", prefix + folder, directory],
                               input=(name + "\n").encode(), check=True)
                if not staged.is_file():
                    parser.error("expected a remote file")
                os.link(staged, output)
    except subprocess.CalledProcessError:
        parser.error(f"rclone transfer failed. Check the {prefix} remote and file path.")
    except OSError as exc:
        parser.error(str(exc))
