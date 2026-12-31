"""Run python3 tests/sftp.py with Paramiko and the OpenSSH client and server installed."""

import os
import resource
import shutil
import socket
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory


def deny_writes():
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))


def sekai(*args, fail=False, preexec_fn=None):
    result = subprocess.run(["./sekai", "sftp", "127.0.0.1", "--port", port,
                             "--identity", identity, "--known-hosts", known, *args],
                            capture_output=True, text=True, preexec_fn=preexec_fn)
    assert (result.returncode != 0) == fail, result
    assert "Traceback" not in result.stderr, result
    return result.stderr


with TemporaryDirectory() as tmp:
    root = Path(tmp)
    host, identity, known = root / "host", root / "identity", root / "known_hosts"
    for key in (host, identity):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    config = root / "sshd_config"
    config.write_text(f"""ListenAddress 127.0.0.1
Port {port}
HostKey {host}
PidFile {root}/pid
AuthorizedKeysFile {identity}.pub
AuthenticationMethods publickey
DisableForwarding yes
ForceCommand internal-sftp
Subsystem sftp internal-sftp
""")
    server = subprocess.Popen([shutil.which("sshd"), "-D", "-e", "-f", config])
    try:
        for _ in range(100):
            if (root / "pid").exists():
                break
            assert server.poll() is None
            time.sleep(0.05)
        source, remote, out = root / "source", root / "trip [1] *.bin", root / "out"
        data = os.urandom(262144)
        source.write_bytes(data)
        prefix = f"[127.0.0.1]:{port} "
        known.touch()
        assert "known_hosts" in sekai("upload", source, remote, fail=True)
        known.write_text(prefix + identity.with_suffix(".pub").read_text())
        assert "does not match" in sekai("upload", source, remote, fail=True)
        assert not remote.exists()
        trusted = prefix + host.with_suffix(".pub").read_text()
        known.write_text(trusted + "@revoked " + trusted)
        assert "--known-hosts" in sekai("upload", source, remote, fail=True)
        assert not remote.exists()
        known.write_text(trusted)
        sekai("upload", source, remote)
        source.write_bytes(b"other")
        sekai("upload", source, remote, fail=True)
        assert remote.read_bytes() == data
        peer = root / "peer"
        subprocess.run(["sftp", "-F", "/dev/null", "-b", "-", "-P", port, "-i", identity,
                        "-oIdentitiesOnly=yes", "-oStrictHostKeyChecking=yes",
                        f"-oUserKnownHostsFile={known}", "127.0.0.1"],
                       input=f'get "{remote}" {peer}\nput {peer} {root}/other\n',
                       text=True, check=True)
        assert peer.read_bytes() == data
        sekai("download", source, "--out", out, fail=True, preexec_fn=deny_writes)
        assert not out.exists()
        sekai("download", root / "other", "--out", out)
        assert out.read_bytes() == data
        out.write_bytes(b"other")
        sekai("download", remote, "--out", out, fail=True)
        assert out.read_bytes() == b"other"
    finally:
        server.terminate()
        server.wait()
