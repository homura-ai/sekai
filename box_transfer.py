"""Transfer files in shared folders with Box's Python SDK."""

import os
from pathlib import Path
import re
import shutil


def run(args, parser):
    identifier = args.folder if args.action == "send" else args.file_id
    if not re.fullmatch("[0-9]+", identifier):
        parser.error("expected a numeric Box ID")
    token = os.environ.get("BOX_ACCESS_TOKEN")
    if not token:
        parser.error("set BOX_ACCESS_TOKEN for the Box account")

    try:
        from box_sdk_gen import (BoxAPIError, BoxClient, BoxDeveloperTokenAuth,
                                 BoxSDKError, UploadFileAttributes,
                                 UploadFileAttributesParentField)
        from requests.exceptions import RequestException
    except ImportError:
        parser.error("install boxsdk 10 to use Box")

    client = BoxClient(auth=BoxDeveloperTokenAuth(token=token))
    try:
        if args.action == "send":
            path = Path(args.path)
            attributes = UploadFileAttributes(
                name=path.name, parent=UploadFileAttributesParentField(id=identifier))
            with path.open("rb") as source:
                result = client.uploads.upload_file(attributes, source, file_file_name=path.name)
            print(result.entries[0].id)
        else:
            path = Path(args.out)
            output = path.open("xb")
            try:
                with output:
                    stream = client.downloads.download_file(identifier)
                    if stream is None:
                        parser.error("Box is preparing the file, retry the download later")
                    with stream:
                        shutil.copyfileobj(stream, output)
            except BaseException:
                path.unlink()
                raise
    except BoxAPIError as exc:
        status = exc.response_info.status_code
        if status == 403:
            parser.error("Box denied access (403). Check folder permissions and token scopes.")
        parser.error(f"Box request failed (HTTP {status})")
    except (BoxSDKError, RequestException):
        parser.error("Box transfer failed. Check your connection and access token.")
    except OSError as exc:
        parser.error(str(exc))
