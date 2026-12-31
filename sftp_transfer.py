"""Single-file SFTP transfers using preverified OpenSSH host keys."""

import shutil
from pathlib import Path


def run(args, parser):
    try:
        import paramiko
    except ImportError as error:
        parser.error(f"install Paramiko for SFTP ({error})")

    if not 1 <= args.port <= 65535:
        parser.error("expected a port between 1 and 65535")
    local = Path(args.path)
    try:
        with paramiko.SSHClient() as client:
            known = Path(args.known_hosts).expanduser()
            with known.open() as keys:
                if any(line.lstrip().startswith("@") for line in keys):
                    parser.error("unsupported host key marker, use --known-hosts with verified plain keys")
            client.load_host_keys(str(known))
            client.connect(args.host, port=args.port, username=args.user,
                           key_filename=args.identity, allow_agent=not args.identity,
                           look_for_keys=not args.identity)
            with client.open_sftp() as sftp:
                if args.action == "upload":
                    with local.open("rb") as source, sftp.open(args.remote, "wx") as dest:
                        shutil.copyfileobj(source, dest)
                else:
                    with sftp.open(args.remote, "rb") as source:
                        dest = local.open("xb")
                        try:
                            with dest:
                                shutil.copyfileobj(source, dest)
                        except BaseException:
                            local.unlink()
                            raise
    except paramiko.hostkeys.InvalidHostKey:
        parser.error("invalid host key entry, use --known-hosts with verified plain keys")
    except (OSError, ValueError, EOFError, paramiko.SSHException) as error:
        parser.error(str(error) or "SFTP connection closed")
