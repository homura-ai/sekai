"""Run with python tests/icloud.py and Werkzeug installed."""

from pathlib import Path
from subprocess import PIPE, Popen
import sys
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import urlopen

from werkzeug.test import encode_multipart
from werkzeug.datastructures import FileStorage


def check(command, action):
    with Popen([sys.executable, str(Path(__file__).resolve().parents[1] / "sekai"),
                "icloud", "--bind", "127.0.0.1", *command], stdout=PIPE, text=True) as server:
        try:
            url = server.stdout.readline().strip()
            assert url.startswith("http://127.0.0.1:")
            action(url)
        finally:
            server.terminate()


def reject(url, code, **kwargs):
    try:
        urlopen(url, **kwargs)
    except HTTPError as error:
        assert error.code == code
    else:
        raise AssertionError("request unexpectedly succeeded")


with TemporaryDirectory() as folder:
    source = Path(folder) / "notes & photos.bin"
    destination = Path(folder) / "saved.bin"
    source.write_bytes(bytes(range(256)) * 4096)

    def download(url):
        reject(url + "../other", 404)
        assert b"notes &amp; photos" in urlopen(url).read()
        with urlopen(url + "file") as response:
            assert response.headers.get_content_disposition() == "attachment"
            assert response.read() == source.read_bytes()

    def upload(url):
        from urllib.request import Request
        assert b'type="file"' in urlopen(url).read()
        reject(url + "file", 404)
        with source.open("rb") as stream:
            boundary, data = encode_multipart({"file": FileStorage(stream, "../../wrong")})
        request = Request(url, data, {"Content-Type": "multipart/form-data; boundary=" + boundary})
        assert urlopen(request).status == 200
        assert destination.read_bytes() == source.read_bytes()
        reject(request, 409)

    check(["send", str(source)], download)
    check(["receive", "--out", str(destination)], upload)
    target = Path(folder) / "target"
    target.mkdir()
    (target / "child").mkdir()
    (Path(folder) / "link").symlink_to(target / "child", target_is_directory=True)
    source = target / source.name
    source.write_bytes(b"selected file")
    check(["send", str(Path(folder) / "link" / ".." / source.name)], download)
