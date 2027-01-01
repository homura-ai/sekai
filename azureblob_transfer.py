"""Stage Azure blocks, commit in file order and verify the committed version."""

import hashlib
import os
from pathlib import Path
import tempfile
import uuid


def upload(blob, path):
    from azure.core import MatchConditions

    digest = hashlib.sha256()
    blocks = []
    prefix = uuid.uuid4().hex
    with path.open("rb") as source:
        # Azure permits at most 50,000 committed blocks per blob.
        size = max(8 * 1024**2, (os.fstat(source.fileno()).st_size + 49999) // 50000)
        while data := source.read(size):
            block = f"{prefix}{len(blocks):05d}"
            blob.stage_block(block, data)
            blocks.append(block)
            digest.update(data)

    result = blob.commit_block_list(blocks, match_condition=MatchConditions.IfMissing)
    download = blob.download_blob(etag=result["etag"], match_condition=MatchConditions.IfNotModified)
    actual = hashlib.sha256()
    for chunk in download.chunks():
        actual.update(chunk)
    if digest.digest() != actual.digest():
        raise ValueError("committed blob failed SHA-256 verification")


def run(args, parser):
    try:
        from azure.core.exceptions import AzureError
        from azure.storage.blob import BlobClient
    except ImportError:
        parser.error("install the azure-storage-blob Python package to use Azure Blob Storage")

    container, _, name = args.remote.partition("/")
    if not container or not name:
        parser.error("expected container/blob")
    connection = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
    if not connection:
        parser.error("set AZURE_STORAGE_CONNECTION_STRING")

    try:
        with BlobClient.from_connection_string(connection, container, name) as blob:
            if args.action == "send":
                path = Path(args.path)
                if not path.is_file():
                    parser.error("expected a regular local file")
                upload(blob, path)
                print(args.remote)
            else:
                path = Path(args.out)
                if os.path.lexists(path):
                    parser.error(f"destination exists: {path}")
                with tempfile.TemporaryDirectory(dir=path.parent) as directory:
                    staged = Path(directory) / "blob"
                    with staged.open("wb") as output:
                        blob.download_blob().readinto(output)
                    os.link(staged, path)
    except (AzureError, OSError, ValueError) as exc:
        parser.error(str(exc))
