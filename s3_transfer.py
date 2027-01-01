"""Single-object transfers using boto3's managed multipart uploader and downloader."""

import os
from pathlib import Path
import tempfile


def run(args, parser):
    try:
        import boto3
        from boto3.exceptions import Boto3Error
        from boto3.s3.transfer import TransferConfig
        from botocore import UNSIGNED
        from botocore.config import Config
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        parser.error("install the boto3 Python package to use S3")

    bucket, _, key = args.remote[5:].partition("/")
    if not args.remote.startswith("s3://") or not bucket or not key:
        parser.error("expected s3://bucket/key")

    config = TransferConfig(multipart_threshold=8 * 1024**2, multipart_chunksize=8 * 1024**2,
                            preferred_transfer_client="classic")
    try:
        anonymous = args.action == "receive" and args.no_sign_request
        client = boto3.client("s3", endpoint_url=args.endpoint_url,
                              config=Config(signature_version=UNSIGNED) if anonymous else None)
        if args.action == "send":
            if not Path(args.path).is_file():
                parser.error("expected a regular local file")
            client.upload_file(args.path, bucket, key, Config=config)
            print(args.remote)
        else:
            path = Path(args.out)
            if os.path.lexists(path):
                parser.error(f"destination exists: {path}")
            with tempfile.TemporaryDirectory(dir=path.parent) as folder:
                staged = Path(folder) / "object"
                client.download_file(bucket, key, str(staged), Config=config)
                os.link(staged, path)
    except (Boto3Error, BotoCoreError, ClientError, OSError, ValueError) as exc:
        parser.error(str(exc))
