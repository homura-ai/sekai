"""Run against a disposable Nextcloud 29+ account with public links enabled.

Set NEXTCLOUD_PASSWORD and run python3 tests/nextcloud.py SERVER USER.
The test creates a temporary shared folder and deletes it on exit.
"""

import base64
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote


server, user = sys.argv[1:]
folder = "sekai-" + uuid.uuid4().hex
dav = server + "/remote.php/dav/files/" + quote(user) + "/" + folder
account = ["--user", user]


def curl(*args):
    auth = (user + ":" + os.environ["NEXTCLOUD_PASSWORD"]).encode()
    header = b"Authorization: Basic " + base64.b64encode(auth) + b"\n"
    return subprocess.check_output(["curl", "-q", "-fsS", "-H", "@-", *args], input=header)


def share(path, permissions, password=None):
    options = ["--data-urlencode", "password=" + password] if password else []
    result = curl("-H", "OCS-APIRequest: true", "-d", "shareType=3",
                  "-d", "permissions=" + str(permissions), "--data-urlencode", "path=/" + path,
                  *options, server + "/ocs/v2.php/apps/files_sharing/api/v1/shares?format=json")
    return ["--share", json.loads(result)["ocs"]["data"]["token"]]


def sekai(access, *args, password="", fail=False):
    env = dict(os.environ, NEXTCLOUD_SHARE_PASSWORD=password)
    result = subprocess.run(["./sekai", "nextcloud", server, *access, *args],
                            env=env, stderr=subprocess.PIPE)
    assert (result.returncode != 0) == fail, result.stderr


curl("-X", "MKCOL", dav)
try:
    with TemporaryDirectory() as directory:
        source = Path(directory) / "source"
        source.write_bytes(os.urandom(180000))
        name = "雪 #1%.bin"
        remote = folder + "/" + name
        sekai(account, "upload", source, remote)
        assert curl(dav + "/" + quote(name)) == source.read_bytes()
        curl("-T", str(source), dav + "/peer")
        out = Path(directory) / "out"
        sekai(account, "download", folder + "/peer", "--out", out)
        assert out.read_bytes() == source.read_bytes()
        out.write_bytes(b"keep")
        sekai(account, "download", remote, "--out", out, fail=True)
        sekai(account, "upload", out, remote, fail=True)
        assert out.read_bytes() == b"keep"
        assert curl(dav + "/" + quote(name)) == source.read_bytes()

        reader = share(folder, 1)
        sekai(reader, "upload", source, "denied", fail=True)
        sekai(reader, "download", name, "--out", out.with_suffix(".public"))
        assert out.with_suffix(".public").read_bytes() == source.read_bytes()
        password = uuid.uuid4().hex
        drop = share(folder, 4, password)
        sekai(drop, "upload", source, "wrong", fail=True)
        sekai(drop, "upload", source, "deposit", password=password)
        assert curl(dav + "/deposit") == source.read_bytes()
        sekai(drop, "download", "deposit", "--out", out.with_suffix(".denied"),
              password=password, fail=True)
        assert not out.with_suffix(".denied").exists()
        single = share(remote, 1, password)
        sekai(single, "download", ".", "--out", out.with_suffix(".single"), password=password)
        assert out.with_suffix(".single").read_bytes() == source.read_bytes()
finally:
    curl("-X", "DELETE", dav)
