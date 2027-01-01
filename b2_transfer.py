"""Upload Backblaze B2 files and retrieve immutable versions by file ID."""

import os
from pathlib import Path
import tempfile


def run(args, parser):
    try:
        from b2sdk.v2 import B2Api, InMemoryAccountInfo
        from b2sdk.v2.exception import B2Error
    except ImportError:
        parser.error("install b2sdk>=2,<3 to use Backblaze B2")

    if args.action == "send":
        bucket, _, name = args.remote[5:].partition("/")
        if not args.remote.startswith("b2://") or not bucket or not name:
            parser.error("expected b2://bucket/file")
        if not Path(args.path).is_file():
            parser.error("expected a regular local file")
    else:
        path = Path(args.out)
        if os.path.lexists(path):
            parser.error(f"destination exists: {path}")

    key_id = os.environ.get("B2_APPLICATION_KEY_ID")
    key = os.environ.get("B2_APPLICATION_KEY")
    if not key_id or not key:
        parser.error("set B2_APPLICATION_KEY_ID and B2_APPLICATION_KEY")

    try:
        api = B2Api(InMemoryAccountInfo())
        api.authorize_account("production", key_id, key)
        if args.action == "send":
            version = api.get_bucket_by_name(bucket).upload_local_file(args.path, name)
            print(version.id_)
        else:
            with tempfile.TemporaryDirectory(dir=path.parent) as folder:
                staged = Path(folder) / "file"
                api.download_file_by_id(args.file_id).save_to(staged)
                os.link(staged, path)
    except (B2Error, OSError, ValueError) as exc:
        parser.error(str(exc))
