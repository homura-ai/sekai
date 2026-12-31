"""Exchange attachments using a matrix-commander device and its key store."""

import asyncio
import json
import mimetypes
import os
from pathlib import Path


def checked(response):
    from nio import ErrorResponse

    if isinstance(response, ErrorResponse):
        raise ValueError(str(response))
    status = response.transport_response.status
    if not 200 <= status < 300:
        raise ValueError(f"Matrix request failed with HTTP {status}")
    return response


async def send(client, args, encrypted):
    path = Path(args.path)
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    with path.open("rb") as source:
        size = os.fstat(source.fileno()).st_size
        upload, keys = await client.upload(
            source, content_type=mime, filesize=size, encrypt=encrypted,
            filename=None if encrypted else path.name,
        )
    uri = checked(upload).content_uri
    content = {"msgtype": "m.file", "body": path.name,
               "info": {"mimetype": mime, "size": size}}
    if encrypted:
        content["file"] = dict(keys, url=uri)
    else:
        content["url"] = uri
    result = await client.room_send(args.room, "m.room.message", content,
                                    ignore_unverified_devices=args.allow_unverified)
    print(checked(result).event_id)


async def receive(client, args, encrypted):
    from nio import MegolmEvent
    from nio.crypto import decrypt_attachment

    event = checked(await client.room_get_event(args.room, args.event)).event
    if isinstance(event, MegolmEvent):
        raise ValueError("missing room key for this event")
    content = event.source["content"]
    if event.source["type"] != "m.room.message" or content.get("msgtype") not in (
            "m.file", "m.image", "m.video", "m.audio"):
        raise ValueError("event is not a file attachment")
    file = content.get("file")
    if encrypted and (not event.decrypted or not file):
        raise ValueError("expected an encrypted attachment in this room")
    uri = (file if file is not None else content)["url"]
    if not uri.startswith("mxc://"):
        raise ValueError("expected a Matrix media URI")
    data = checked(await client.download(mxc=uri)).body
    if file is not None:
        data = decrypt_attachment(data, file["key"]["k"], file["hashes"]["sha256"], file["iv"])
    path = Path(args.out)
    dest = path.open("xb")
    try:
        with dest:
            dest.write(data)
    except BaseException:
        path.unlink()
        raise


async def transfer(args):
    from nio import AsyncClient, AsyncClientConfig

    session = Path(args.session).expanduser()
    credentials = json.loads((session / "credentials.json").read_text())
    store = session / "store"
    if not store.is_dir():
        raise ValueError("missing matrix-commander store directory")
    config = AsyncClientConfig(encryption_enabled=True, store_sync_tokens=True, max_timeouts=0)
    client = AsyncClient(credentials["homeserver"], credentials["user_id"],
                         device_id=credentials["device_id"], store_path=str(store), config=config)
    try:
        client.restore_login(credentials["user_id"], credentials["device_id"],
                             credentials["access_token"])
        checked(await client.sync(full_state=True, sync_filter={"room": {"rooms": [args.room]}}))
        if args.room not in client.rooms:
            raise ValueError("expected a joined room ID")
        if client.should_upload_keys:
            checked(await client.keys_upload())
        encrypted = client.rooms[args.room].encrypted
        if args.action == "send":
            await send(client, args, encrypted)
        else:
            await receive(client, args, encrypted)
    finally:
        await client.close()


def run(args, parser):
    try:
        asyncio.run(transfer(args))
    except ImportError as error:
        parser.error(f"install matrix-nio[e2e] for Matrix ({error})")
    except Exception as error:
        parser.error(str(error) or type(error).__name__)
