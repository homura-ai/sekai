"""Run with matrix-synapse, matrix-commander and matrix-nio[e2e] installed."""

import asyncio
import json
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
from aiohttp import web
from aiohttp.test_utils import TestServer
from nio import AsyncClient, KeysUploadResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from matrix_transfer import checked


async def failed_download():
    async def bad_gateway(request):
        return web.Response(status=502, text="<html>Bad gateway</html>", content_type="text/html")

    app = web.Application()
    app.router.add_get("/{path:.*}", bad_gateway)
    async with TestServer(app) as server:
        client = AsyncClient(str(server.make_url("/")).rstrip("/"))
        try:
            client.access_token = "test"
            checked(await client.download(mxc="mxc://localhost/file"))
        except ValueError as error:
            assert "502" in str(error), error
        else:
            raise AssertionError("accepted the gateway error page as an attachment")
        finally:
            await client.close()


def api(method, path, user=None, **body):
    headers = {"Authorization": "Bearer " + user["access_token"]} if user else {}
    response = requests.request(method, url + "/_matrix/client/v3/" + path,
                                headers=headers, json=body, timeout=10)
    response.raise_for_status()
    return response.json()


async def device(name):
    user = api("POST", "register", username=name, password=secrets.token_hex(16),
               auth={"type": "m.login.dummy"})
    store = root / name / "store"
    store.mkdir(parents=True)
    client = AsyncClient(url, user["user_id"], device_id=user["device_id"], store_path=str(store))
    try:
        client.restore_login(user["user_id"], user["device_id"], user["access_token"])
        assert isinstance(await client.keys_upload(), KeysUploadResponse)
    finally:
        await client.close()
    return dict(user, homeserver=url)


def exchange(encrypted):
    state = []
    if encrypted:
        state.append({"type": "m.room.encryption", "state_key": "",
                      "content": {"algorithm": "m.megolm.v1.aes-sha2"}})
    room = api("POST", "createRoom", alice, invite=[bob["user_id"]], initial_state=state)["room_id"]
    api("POST", "join/" + room, bob)
    for name, user in (("alice", alice), ("bob", bob)):
        (root / name / "credentials.json").write_text(json.dumps(dict(user, room_id=room)))

    sekai = ["./sekai", "matrix", "--session", root / "alice", "--room", room]
    peer = ["matrix-commander", "--credentials", root / "bob/credentials.json",
            "--store", root / "bob/store", "--room", room]
    folder = root / ("encrypted" if encrypted else "plain")
    folder.mkdir()
    source = folder / "payload.bin"
    source.write_bytes(secrets.token_bytes(8193))
    if encrypted:
        refused = subprocess.run([*sekai, "send", source], capture_output=True, text=True)
        assert refused.returncode and "verified" in refused.stderr, refused.stderr
    event = subprocess.check_output([*sekai, "send", "--allow-unverified", source], text=True).strip()
    raw = api("GET", f"rooms/{room}/event/{event}", bob)
    if encrypted:
        assert raw["type"] == "m.room.encrypted" and source.name not in json.dumps(raw)
    else:
        assert raw["type"] == "m.room.message" and raw["content"]["url"].startswith("mxc://")
    downloads = folder / "downloads"
    downloads.mkdir()
    subprocess.run([*peer, "--tail", "1", "--download-media", downloads], check=True,
                   stdout=subprocess.DEVNULL)
    assert (downloads / source.name).read_bytes() == source.read_bytes()

    source.write_bytes(secrets.token_bytes(12345))
    if encrypted:
        attachment = ["--file", source]
    else:
        # matrix-commander --file encrypts media even in a plain room.
        upload = requests.post(url + "/_matrix/media/v3/upload", data=source.read_bytes(),
                               headers={"Authorization": "Bearer " + bob["access_token"]}, timeout=10)
        upload.raise_for_status()
        message = folder / "event.json"
        message.write_text(json.dumps({"type": "m.room.message", "content": {
            "msgtype": "m.file", "body": source.name, "url": upload.json()["content_uri"]}}))
        attachment = ["--event", message]
    reply = subprocess.check_output([*peer, "--print-event-id", *attachment], text=True)
    event = reply.split()[0]
    dest = folder / "received"
    receive = [*sekai, "receive", event, "--out", dest]
    subprocess.run(receive, check=True)
    assert dest.read_bytes() == source.read_bytes()
    dest.write_bytes(b"existing")
    conflict = subprocess.run(receive, capture_output=True, text=True)
    assert conflict.returncode and "File exists" in conflict.stderr, conflict.stderr
    assert dest.read_bytes() == b"existing"
    print(folder.name, "passed", flush=True)


asyncio.run(failed_download())
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    (root / "server.yaml").write_text(f"""
server_name: localhost
default_room_version: "11"
report_stats: false
enable_registration: true
enable_registration_without_verification: true
listeners:
  - port: {port}
    type: http
    bind_addresses: ['127.0.0.1']
    resources: [{{names: [client]}}]
database:
  name: sqlite3
  args: {{database: synapse.db}}
""")
    server = subprocess.Popen(["synapse_homeserver", "-c", "server.yaml"], cwd=root)
    try:
        for _ in range(150):
            if server.poll() is not None:
                raise RuntimeError("Synapse exited")
            try:
                requests.get(url + "/_matrix/client/versions", timeout=1).raise_for_status()
                break
            except requests.ConnectionError:
                time.sleep(0.1)
        alice = asyncio.run(device("alice"))
        bob = asyncio.run(device("bob"))
        exchange(False)
        exchange(True)
    finally:
        server.terminate()
        server.wait()
