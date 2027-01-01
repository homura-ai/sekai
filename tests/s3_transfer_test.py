"""Exercise Sekai and AWS CLI in both directions on Moto or a disposable bucket."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

import boto3

SEKAI = Path(__file__).resolve().parents[1] / "sekai"


def public_download():
    uri = ("s3://noaa-goes16/ABI-L1b-RadF/2023/001/00/"
           "OR_ABI-L1b-RadF-M6C01_G16_s20230010030206_e20230010039514_c20230010039573.nc")
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "sekai.nc"
        reference = Path(folder) / "aws.nc"
        subprocess.run([sys.executable, SEKAI, "s3", "receive", "--no-sign-request",
                        uri, "--out", output], check=True)
        subprocess.run(["aws", "s3", "cp", "--no-sign-request", uri, reference,
                        "--only-show-errors"], check=True)
        assert output.stat().st_size == 26704009
        assert output.read_bytes() == reference.read_bytes()


def exercise(bucket, endpoint, *, multipart_etag=True):
    client = boto3.client("s3", endpoint_url=endpoint)
    sekai = [sys.executable, SEKAI, "s3"]
    aws = ["aws"]
    if endpoint:
        sekai.extend(["--endpoint-url", endpoint])
        aws.extend(["--endpoint-url", endpoint])
    prefix = "sekai-test/" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "input"
        source.write_bytes(os.urandom(17 * 1024**2))
        output = Path(folder) / "output"
        for sender in ("sekai", "aws"):
            key = f"{prefix}/{sender} file.txt"
            uri = f"s3://{bucket}/{key}"
            try:
                if sender == "sekai":
                    subprocess.run([*sekai, "send", source, uri], check=True)
                    subprocess.run([*aws, "s3", "cp", uri, output, "--only-show-errors"], check=True)
                else:
                    subprocess.run([*aws, "s3", "cp", source, uri, "--only-show-errors"], check=True)
                    receive = [*sekai, "receive", uri, "--out", output]
                    subprocess.run(receive, check=True)
                    assert subprocess.run(receive, capture_output=True).returncode != 0
                metadata = client.head_object(Bucket=bucket, Key=key)
                assert metadata["ContentLength"] == source.stat().st_size
                if multipart_etag:
                    assert metadata["ETag"].strip('"').endswith("-3"), metadata["ETag"]
                assert output.read_bytes() == source.read_bytes()
                output.unlink()
            finally:
                client.delete_object(Bucket=bucket, Key=key)

        missing = f"s3://{bucket}/{prefix}/missing"
        result = subprocess.run([*sekai, "receive", missing, "--out", output], capture_output=True)
        assert result.returncode != 0 and not output.exists()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--public", action="store_true", help="read a public NOAA object on Amazon S3")
    target.add_argument("--bucket", help="existing disposable bucket for a live test")
    parser.add_argument("--endpoint-url", help="custom endpoint for --bucket")
    args = parser.parse_args()
    if args.bucket:
        exercise(args.bucket, args.endpoint_url, multipart_etag=not args.endpoint_url)
    elif args.endpoint_url:
        parser.error("--endpoint-url requires --bucket")
    elif args.public:
        public_download()
    else:
        from moto.server import ThreadedMotoServer

        os.environ.update(AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test",
                          AWS_DEFAULT_REGION="us-east-1", AWS_CONFIG_FILE=os.devnull,
                          AWS_SHARED_CREDENTIALS_FILE=os.devnull)
        server = ThreadedMotoServer(ip_address="127.0.0.1", port=0)
        server.start()
        try:
            endpoint = "http://%s:%d" % server.get_host_and_port()
            boto3.client("s3", endpoint_url=endpoint).create_bucket(Bucket="sekai-test")
            exercise("sekai-test", endpoint)
        finally:
            server.stop()
