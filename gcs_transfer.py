"""Transfer one Google Cloud Storage object by generation."""

import os
from pathlib import Path
import tempfile


def run(args, parser):
    try:
        from google.api_core.exceptions import GoogleAPIError
        from google.auth.exceptions import GoogleAuthError
        from google.cloud import storage
        from google.cloud.storage.exceptions import DataCorruption, InvalidResponse
        from requests.exceptions import RequestException
    except ImportError:
        parser.error("install google-cloud-storage>=3 to use Google Cloud Storage")

    bucket, _, name = args.remote[5:].partition("/")
    if not args.remote.startswith("gs://") or not bucket or not name:
        parser.error("expected gs://bucket/object")

    try:
        if args.action == "send":
            if not Path(args.path).is_file():
                parser.error("expected a regular local file")
            blob = storage.Client().bucket(bucket).blob(name)
            blob.upload_from_filename(args.path)
            if blob.generation is None:
                parser.error("upload response omitted the object generation")
            print(blob.generation)
        else:
            generation = args.generation
            if not generation.isascii() or not generation.isdecimal() or int(generation) < 1:
                parser.error("expected a positive generation number")
            path = Path(args.out)
            if os.path.lexists(path):
                parser.error(f"destination exists: {path}")
            blob = storage.Client().bucket(bucket).blob(name, generation=int(generation))
            with tempfile.TemporaryDirectory(dir=path.parent) as folder:
                staged = Path(folder) / "object"
                blob.download_to_filename(str(staged), raw_download=True)
                os.link(staged, path)
    except (GoogleAPIError, GoogleAuthError, DataCorruption, InvalidResponse,
            RequestException, OSError, ValueError) as exc:
        parser.error(str(exc))
