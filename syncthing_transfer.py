"""Offer a folder through the local Syncthing REST API."""

import http.client
import json
import os
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4


def request(port, key, method, endpoint, body=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        headers = {"X-API-Key": key, "Content-Type": "application/json"}
        data = None if body is None else json.dumps(body)
        connection.request(method, "/rest/" + endpoint, data, headers)
        response = connection.getresponse()
        content = response.read()
        if not 200 <= response.status < 300:
            raise ValueError(f"Syncthing returned HTTP {response.status} for {endpoint}")
        if method == "GET":
            return json.loads(content)
    finally:
        connection.close()


def run(args, parser):
    key = os.environ.get("SYNCTHING_API_KEY")
    if not key:
        parser.error("set SYNCTHING_API_KEY to the local Syncthing API key")
    if not 1 <= args.port <= 65535:
        parser.error("invalid GUI port")
    try:
        path = Path(args.folder).resolve(strict=True)
        if not path.is_dir():
            parser.error("select a directory")

        def api(method, endpoint, body=None):
            return request(args.port, key, method, endpoint, body)

        local = api("GET", "system/status")["myID"]
        config = api("GET", "config")
        peer = args.to.upper()
        devices = {d["deviceID"]: d for d in config["devices"]}
        if peer == local or peer not in devices:
            parser.error("use the full ID of a paired remote device")
        if devices[peer]["paused"] or devices[peer].get("untrusted"):
            parser.error("choose an active, trusted device")

        for folder in config["folders"]:
            configured = Path(folder["path"])
            if configured.expanduser().resolve() != path:
                continue
            if not configured.is_absolute():
                parser.error("set an absolute folder path in Syncthing before sharing")
            if folder["paused"] or folder["type"] != "sendonly":
                parser.error("existing folder must be active and send-only")
            folder_id = folder["id"]
            members = folder["devices"]
            if not any(d["deviceID"] == peer for d in members):
                api("PATCH", "config/folders/" + quote(folder_id, safe=""),
                    {"devices": members + [{"deviceID": peer}]})
            break
        else:
            folder_id = str(uuid4())
            api("POST", "config/folders", {
                "id": folder_id, "path": str(path), "label": path.name,
                "type": "sendonly",
                "devices": [{"deviceID": local}, {"deviceID": peer}],
            })
    except (OSError, http.client.HTTPException, ValueError, KeyError) as error:
        parser.error(str(error))
    print(f"Offered {path} ({folder_id}) to {peer}. Accept the folder in Syncthing on the peer.")
