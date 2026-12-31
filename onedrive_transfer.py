"""Microsoft Graph upload sessions and file downloads."""

import json
import os
from pathlib import Path
from urllib.parse import quote

DRIVE = "https://graph.microsoft.com/v1.0/me/drive"
CHUNK = 32 * 320 * 1024


def authorization():
    token = os.getenv("ONEDRIVE_TOKEN")
    if not token:
        raise ValueError("set ONEDRIVE_TOKEN to a Microsoft Graph access token")
    return {"Authorization": "Bearer " + token}


def upload(http, args, source):
    path = Path(args.path)
    session = Path(args.session)
    stat = os.fstat(source.fileno())
    size = stat.st_size
    if not size:
        raise ValueError("upload sessions require a nonempty file")
    identity = [stat.st_dev, stat.st_ino, size, stat.st_mtime_ns]
    if args.action == "send":
        url = f"{DRIVE}/root:/{quote(path.name, safe='')}:/createUploadSession"
        response = http.post(url, headers=authorization(), timeout=60,
                             json={"item": {"@microsoft.graph.conflictBehavior": "fail"}})
        response.raise_for_status()
        upload_url = response.json()["uploadUrl"]
        with os.fdopen(os.open(session, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            json.dump({"source": identity, "url": upload_url}, f)
        offset = 0
    else:
        state = json.loads(session.read_text())
        if state["source"] != identity:
            raise ValueError("source file differs from the upload session")
        upload_url = state["url"]
        response = http.get(upload_url, timeout=60)
        response.raise_for_status()
        offset = next_offset(response)

    while 0 <= offset < size:
        source.seek(offset)
        data = source.read(min(CHUNK, size - offset))
        if not data:
            raise ValueError("source file shortened during upload")
        end = offset + len(data)
        headers = {"Content-Range": f"bytes {offset}-{end - 1}/{size}"}
        response = http.put(upload_url, headers=headers, data=data, timeout=120)
        response.raise_for_status()
        if response.status_code in (200, 201):
            item = response.json()
            if end != size or item["size"] != size:
                raise ValueError("unexpected completed file size")
            print(item["id"])
            session.unlink()
            return
        if response.status_code != 202 or next_offset(response) != end:
            raise ValueError("unexpected upload progress")
        offset = end
    raise ValueError("upload session has no remaining bytes but did not complete")


def next_offset(response):
    return int(response.json()["nextExpectedRanges"][0].split("-", 1)[0])


def download(http, args):
    url = f"{DRIVE}/items/{quote(args.file_id, safe='')}/content"
    path = Path(args.out)
    headers = authorization()
    output = path.open("xb")
    try:
        with output, http.get(url, headers=headers, stream=True, timeout=60) as response:
            response.raise_for_status()
            for data in response.iter_content(1024 * 1024):
                output.write(data)
            if "Content-Length" in response.headers and "Content-Encoding" not in response.headers:
                if output.tell() != int(response.headers["Content-Length"]):
                    raise ValueError("incomplete download")
    except BaseException:
        path.unlink()
        raise


def run(args, parser):
    try:
        import requests
    except ImportError:
        parser.error("install requests to use OneDrive")
    try:
        if args.action == "receive":
            download(requests, args)
        else:
            with open(args.path, "rb") as source:
                upload(requests, args, source)
    except requests.RequestException as exc:
        # Session and download URLs can contain bearer credentials.
        status = exc.response.status_code if exc.response is not None else type(exc).__name__
        parser.error(f"OneDrive request failed ({status})")
    except (KeyError, IndexError, TypeError, AttributeError):
        parser.error("invalid OneDrive session or response")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
