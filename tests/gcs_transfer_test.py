"""Exchange object versions with rclone on an in-memory fake-gcs-server."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

from google.cloud import storage

SEKAI = Path(__file__).resolve().parents[1] / "sekai"


def exercise():
    endpoint = os.environ.get("STORAGE_EMULATOR_HOST", "").rstrip("/")
    if not endpoint.strip():
        raise SystemExit("Set STORAGE_EMULATOR_HOST to the fake-gcs-server URL")
    bucket = storage.Client().bucket("sekai-" + uuid.uuid4().hex)
    bucket.versioning_enabled = True
    bucket.create()
    name = "folder/a file.bin"
    uri = f"gs://{bucket.name}/{name}"
    remote = f":gcs:{bucket.name}/{name}"
    rclone = ["rclone", "--config", os.devnull, "--gcs-anonymous",
              "--gcs-endpoint", endpoint + "/storage/v1/"]
    sekai = [sys.executable, SEKAI, "gcs"]
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "input"
        output = Path(folder) / "output"
        source.write_bytes(os.urandom(9 * 1024**2))
        first = subprocess.check_output(sekai + ["send", source, uri], text=True).strip()
        assert first == str(bucket.get_blob(name).generation)
        assert subprocess.check_output(rclone + ["cat", remote]) == source.read_bytes()
        subprocess.run(rclone + ["rcat", remote], input=b"second version", check=True)
        second = str(bucket.get_blob(name).generation)
        assert second != first

        receive = sekai + ["receive", uri, "--out", output, "--generation"]
        for invalid in ("0", "latest", "1"):
            result = subprocess.run(receive + [invalid], capture_output=True)
            assert result.returncode == 2 and not output.exists()
        subprocess.run(receive + [first], check=True)
        assert subprocess.run(receive + [second], capture_output=True).returncode == 2
        assert output.read_bytes() == source.read_bytes()
        output.unlink()
        subprocess.run(receive + [second], check=True)
        assert output.read_bytes() == b"second version"


if __name__ == "__main__":
    exercise()
