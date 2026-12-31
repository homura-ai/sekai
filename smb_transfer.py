"""Browse SMB shares and transfer individual files with Samba's smbclient."""

import shutil
import subprocess
import uuid
from pathlib import Path, PurePosixPath


def run(args, parser):
    if not 1 <= args.port <= 65535:
        parser.error("expected a port between 1 and 65535")
    if not args.host or any(c in args.host for c in "/\\%") or args.host.startswith("-"):
        parser.error("expected a hostname or IP address")
    client = ["smbclient", "-p", str(args.port)]
    client += ["-U", "guest", "-N"] if args.guest else ["-A", args.auth_file]

    def command(line):
        return [*client, f"//{args.host}/{args.share}", "-c", line]

    def transfer(line, source=None, output=None):
        # smbclient can report success on local read errors and short writes.
        with subprocess.Popen(command(line), stdin=subprocess.PIPE if source else None,
                              stdout=subprocess.PIPE if output else None) as process:
            if source:
                with process.stdin:
                    shutil.copyfileobj(source, process.stdin)
            else:
                with process.stdout:
                    shutil.copyfileobj(process.stdout, output)
            if process.wait():
                raise subprocess.CalledProcessError(process.returncode, process.args)

    try:
        if args.action == "shares":
            subprocess.run([*client, "-L", args.host], check=True)
            return
        if not args.share or any(c in args.share for c in "/\\"):
            parser.error("expected a share name")
        # smbclient parses -c itself, including semicolons inside quotes.
        remote = args.remote
        if remote is not None:
            remote = remote.replace("\\", "/")
            if (any(c in remote for c in '";*?:\r\n') or
                    any(part in ("", ".", "..") for part in remote.split("/"))):
                parser.error("expected a literal, share-relative path")
        if args.action == "list":
            subprocess.run(command(f'ls "{remote}/*"' if remote else "ls"), check=True)
        elif args.action == "download":
            path = Path(args.path)
            output = path.open("xb")
            try:
                with output:
                    # Keep smbclient diagnostics out of the binary stream.
                    client.append("-E")
                    transfer(f'get "{remote}" -', output=output)
            except BaseException:
                path.unlink()
                raise
        else:
            # put overwrites. Publish only a successful upload, without replacing a file.
            staging = PurePosixPath(remote).with_name(f".sekai-{uuid.uuid4().hex}")
            with open(args.path, "rb") as source:
                try:
                    transfer(f'put - "{staging}"', source=source)
                    subprocess.run(command(f'rename "{staging}" "{remote}"'), check=True)
                except BaseException:
                    subprocess.run(command(f'del "{staging}"'))
                    raise
    except (OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
