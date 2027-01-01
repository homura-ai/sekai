"""Exchange multipart versions with a second B2 SDK client on RawSimulator."""

from contextlib import redirect_stdout, redirect_stderr
from functools import partial
from io import StringIO
import os
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch

from b2sdk.v2 import B2Api, B2HttpApiConfig, InMemoryAccountInfo, RawSimulator

SEKAI = Path(__file__).resolve().parents[1] / "sekai"


def sekai(*args):
    with patch.object(sys, "argv", [str(SEKAI), "b2", *args]), redirect_stdout(StringIO()) as out:
        runpy.run_path(str(SEKAI), run_name="__main__")
        return out.getvalue().strip()


def exercise():
    server = RawSimulator()
    server.MIN_PART_SIZE = 5 * 1024**2
    key_id, key = server.create_account()
    config = B2HttpApiConfig(_raw_api_class=lambda http: server)
    client = B2Api(InMemoryAccountInfo(), api_config=config)
    client.authorize_account("production", key_id, key)
    bucket = client.create_bucket("sekai-test", "allPrivate")
    name = "folder/a file.bin"
    with tempfile.TemporaryDirectory() as folder, \
            patch.dict(os.environ, B2_APPLICATION_KEY_ID=key_id, B2_APPLICATION_KEY=key), \
            patch("b2sdk.v2.B2Api", partial(B2Api, api_config=config)), \
            patch.object(server, "upload_part", wraps=server.upload_part) as parts:
        source = Path(folder) / "input"
        output = Path(folder) / "output"
        source.write_bytes(os.urandom(12 * 1024**2))
        first = sekai("send", str(source), "b2://sekai-test/" + name)
        assert parts.call_count > 1
        assert bucket.get_file_info_by_name(name).id_ == first
        client.download_file_by_id(first).save_to(output)
        assert output.read_bytes() == source.read_bytes()
        output.unlink()
        second = bucket.upload_bytes(b"new version", name).id_
        assert first != second
        sekai("receive", first, "--out", str(output))
        with redirect_stderr(StringIO()):
            try:
                sekai("receive", second, "--out", str(output))
            except SystemExit as exc:
                assert exc.code == 2
            else:
                raise AssertionError("overwrote an existing file")
        assert output.read_bytes() == source.read_bytes()
        output.unlink()
        sekai("receive", second, "--out", str(output))
        assert output.read_bytes() == b"new version"


if __name__ == "__main__":
    sys.path.insert(0, str(SEKAI.parent))
    exercise()
