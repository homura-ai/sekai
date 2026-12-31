"""Dropbox file uploads and revision downloads using the official SDK."""

import os
from pathlib import Path

CHUNK = 8 * 1024 * 1024


def upload(client, files, source, remote, update):
    mode = files.WriteMode.add if update is None else files.WriteMode.update(update)
    first = source.read(CHUNK)
    if len(first) < CHUNK:
        return client.files_upload(first, remote, mode=mode, strict_conflict=True)

    commit = files.CommitInfo(remote, mode=mode, strict_conflict=True)
    session = client.files_upload_session_start(first)
    cursor = files.UploadSessionCursor(session.session_id, len(first))
    while True:
        data = source.read(CHUNK)
        if len(data) < CHUNK:
            return client.files_upload_session_finish(data, cursor, commit)
        client.files_upload_session_append_v2(data, cursor)
        cursor.offset += len(data)


def download(client, revision, path):
    metadata, response = client.files_download("rev:" + revision)
    with response:
        if metadata.rev != revision:
            raise ValueError("Dropbox returned a different revision")
        output = path.open("xb")
        try:
            with output:
                for chunk in response.iter_content(CHUNK):
                    output.write(chunk)
                if output.tell() != metadata.size:
                    raise ValueError("incomplete Dropbox download")
        except BaseException:
            path.unlink()
            raise


def run(args, parser):
    try:
        import dropbox
        from stone.backends.python_rsrc.stone_validators import ValidationError
    except ImportError:
        parser.error("install the dropbox Python package to use Dropbox")

    token = os.environ.get("DROPBOX_ACCESS_TOKEN")
    if not token:
        parser.error("set DROPBOX_ACCESS_TOKEN")
    try:
        with dropbox.Dropbox(token) as client:
            if args.action == "send":
                with open(args.path, "rb") as source:
                    result = upload(client, dropbox.files, source, args.remote, args.update)
                print(result.rev)
            else:
                download(client, args.revision, Path(args.out))
    except (dropbox.exceptions.DropboxException, ValidationError, OSError, ValueError) as exc:
        parser.error(str(exc))
