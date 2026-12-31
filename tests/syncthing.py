"""Run with python3 tests/syncthing.py and Syncthing v2 on PATH."""

import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


def wait(check):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except (OSError, ConnectionError):
            pass
        time.sleep(0.25)
    raise AssertionError(f"timed out waiting for {check}")


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Peer:
    def __init__(self, home):
        self.home = home
        subprocess.run(["syncthing", "generate", "--home", home], check=True,
                       stdout=subprocess.DEVNULL)
        config = ET.parse(home / "config.xml")
        self.id = config.find("device").get("id")
        self.key = config.findtext("gui/apikey")
        self.port = port()
        self.address = f"tcp://127.0.0.1:{port()}"
        config.find("gui/address").text = f"127.0.0.1:{self.port}"
        config.find("options/listenAddress").text = self.address
        for option in ("globalAnnounce", "localAnnounce", "relays", "nat", "crashReporting"):
            config.find(f"options/{option}Enabled").text = "false"
        config.write(home / "config.xml")

    def api(self, endpoint, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(f"http://127.0.0.1:{self.port}/rest/{endpoint}", data,
                      {"X-API-Key": self.key, "Content-Type": "application/json"})
        with urlopen(req, timeout=5) as response:
            return json.loads(response.read() or b"null")

    def start(self):
        self.process = subprocess.Popen(
            ["syncthing", "serve", "--home", self.home, "--no-browser",
             "--no-restart", "--no-upgrade"], cwd=self.home, stdout=subprocess.DEVNULL)

    def pair(self, peer):
        wait(lambda: self.api("system/ping"))
        self.api("config/devices", {"deviceID": peer.id, "addresses": [peer.address]})


def transfer(root, sender, receiver):
    source = root / "selected folder"
    target = root / "received"
    (source / "nested").mkdir(parents=True)
    file = Path("nested/test.bin")
    (source / file).write_bytes(os.urandom(300000))
    cmd = [Path(__file__).resolve().parents[1] / "sekai", "syncthing",
           "--port", str(sender.port), "offer", "--to"]
    env = dict(os.environ, SYNCTHING_API_KEY=sender.key)
    assert subprocess.run(cmd + [sender.id, source], env=env).returncode != 0
    assert not sender.api("config/folders")
    sender.pair(receiver)
    receiver.pair(sender)
    for _ in range(2):
        subprocess.run(cmd + [receiver.id, source], env=env, check=True)
    folder, = sender.api("config/folders")
    assert folder["type"] == "sendonly"
    fid = folder["id"]
    wait(lambda: fid in receiver.api("cluster/pending/folders"))
    receiver.api("config/folders", {"id": fid, "path": str(target),
                                    "devices": [{"deviceID": sender.id}]})
    wait(lambda: (target / file).read_bytes() == (source / file).read_bytes())
    (source / file).write_bytes(b"updated")
    sender.api("db/scan?folder=" + fid, {})
    wait(lambda: (target / file).read_bytes() == b"updated")
    existing = root / "existing"
    existing.mkdir()
    sender.api("config/folders", {"id": "existing", "path": str(existing),
                                  "type": "sendonly"})
    subprocess.run(cmd + [receiver.id, existing], env=env, check=True)
    wait(lambda: "existing" in receiver.api("cluster/pending/folders"))
    # The daemon and Sekai resolve "photos" against different directories.
    (sender.home / "photos").mkdir()
    (root / "photos").mkdir()
    sender.api("config/folders", {"id": "private", "path": "photos", "type": "sendonly"})
    before = sender.api("config/folders/private")
    result = subprocess.run(cmd + [receiver.id, "photos"], cwd=root, env=env)
    assert sender.api("config/folders/private") == before
    assert result.returncode != 0
    print("Verified pending offer, nested binary transfer and subsequent update.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        peers = [Peer(root / name) for name in ("sender", "receiver")]
        try:
            for peer in peers:
                peer.start()
            wait(lambda: peers[0].api("system/ping"))
            transfer(root, *peers)
        finally:
            for peer in peers:
                if hasattr(peer, "process"):
                    peer.process.terminate()
                    peer.process.wait()
