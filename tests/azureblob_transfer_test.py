"""Cross-check Sekai and rclone against a local Azurite blob service."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid
from unittest.mock import Mock

from azure.storage.blob import ContainerClient

SEKAI = [sys.executable, Path(__file__).resolve().parents[1] / "sekai", "azureblob"]
RCLONE = ["rclone", "--config", os.devnull, "--azureblob-use-emulator", "copyto"]
CONNECTION = "UseDevelopmentStorage=true"


def check_corrupt_readback(source):
    sys.path.insert(0, str(SEKAI[1].parent))
    from azureblob_transfer import upload

    source.write_bytes(b"original")
    blob = Mock()
    blob.commit_block_list.return_value = {"etag": "version"}
    blob.download_blob.return_value.chunks.return_value = [b"modified"]
    try:
        upload(blob, source)
    except ValueError as exc:
        assert "SHA-256" in str(exc)
    else:
        raise AssertionError("accepted a corrupt blob")


def main():
    os.environ["AZURE_STORAGE_CONNECTION_STRING"] = CONNECTION
    container = "sekai-" + uuid.uuid4().hex
    with ContainerClient.from_connection_string(CONNECTION, container) as client:
        client.create_container()
        try:
            with tempfile.TemporaryDirectory() as folder:
                source = Path(folder) / "source"
                output = Path(folder) / "output"
                check_corrupt_readback(source)
                for size in (0, 17 * 1024**2 + 1):
                    data = os.urandom(size)
                    source.write_bytes(data)
                    name = f"nested/file {size}.bin"
                    remote = f"{container}/{name}"
                    assert subprocess.check_output(SEKAI + ["send", source, remote],
                                                   text=True).strip() == remote
                    committed, _ = client.get_blob_client(name).get_block_list()
                    assert [b.size for b in committed] == ([8 << 20, 8 << 20, (1 << 20) + 1] if size else [])
                    source.write_bytes(b"collision")
                    assert subprocess.run(SEKAI + ["send", source, remote],
                                          capture_output=True).returncode != 0
                    subprocess.run(RCLONE + [":azureblob:" + remote, output], check=True)
                    assert output.read_bytes() == data
                    subprocess.run(RCLONE + [output, ":azureblob:" + remote + ".copy"], check=True)
                    receive = SEKAI + ["receive", remote + ".copy", "--out", source]
                    assert subprocess.run(receive, capture_output=True).returncode != 0
                    assert source.read_bytes() == b"collision"
                    source.unlink()
                    subprocess.run(receive, check=True)
                    assert source.read_bytes() == data
                    output.unlink()
        finally:
            client.delete_container()


if __name__ == "__main__":
    main()
