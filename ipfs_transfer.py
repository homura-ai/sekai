"""Transfer individual files through the local Kubo node."""

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


def run(args, parser):
    ipfs = shutil.which("ipfs")
    if not ipfs:
        parser.error("install Kubo and put ipfs on PATH")
    try:
        if args.action == "send":
            path = Path(args.path)
            if not path.is_file():
                parser.error(f"expected a regular file: {path}")
            with path.open("rb") as source:
                subprocess.run([ipfs, "add", "-Q", "--pin=true"], stdin=source, check=True)
            return

        if not args.cid or "/" in args.cid:
            parser.error("expected a bare file CID")
        target = Path(args.out)
        if os.path.lexists(target):
            parser.error(f"destination already exists: {target}")
        with TemporaryDirectory(dir=target.parent) as directory:
            pending = Path(directory) / "download"
            with pending.open("xb") as output:
                subprocess.run([ipfs, "cat", "/ipfs/" + args.cid], stdout=output, check=True)
            os.link(pending, target)
    except subprocess.CalledProcessError:
        parser.exit(1, "ipfs: Kubo transfer failed\n")
    except OSError as error:
        parser.exit(1, f"ipfs: {error}\n")
