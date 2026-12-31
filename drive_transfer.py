"""Google Drive binary transfers using the official Drive v3 client."""

from pathlib import Path
import re


def run(args, parser):
    identifier = args.folder if args.action == "send" else args.file_id
    if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier):
        parser.error("expected a Drive ID or root, not a URL")

    try:
        import google.auth
        from google.auth.exceptions import GoogleAuthError
        from googleapiclient.discovery import build
        from googleapiclient.errors import Error
        from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload
        from httplib2 import HttpLib2Error
    except ImportError:
        parser.error("install google-api-python-client to use Google Drive")

    try:
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
        files = build("drive", "v3", credentials=credentials).files()
        if args.action == "send":
            path = Path(args.path)
            with path.open("rb") as source:
                media = MediaIoBaseUpload(source, mimetype="application/octet-stream",
                                          chunksize=8 * 1024 * 1024, resumable=True)
                result = files.create(body={"name": path.name, "parents": [identifier]},
                                      media_body=media, fields="id",
                                      supportsAllDrives=True).execute()
            print(result["id"])
        else:
            request = files.get_media(fileId=identifier, supportsAllDrives=True)
            path = Path(args.out)
            output = path.open("xb")
            try:
                with output:
                    download = MediaIoBaseDownload(output, request, chunksize=8 * 1024 * 1024)
                    done = False
                    while not done:
                        _, done = download.next_chunk()
            except BaseException:
                path.unlink()
                raise
    except (GoogleAuthError, Error, HttpLib2Error, OSError) as exc:
        parser.error(str(exc))
