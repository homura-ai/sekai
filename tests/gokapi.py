"""Run python3 tests/gokapi.py CONFIG against a disposable local Gokapi 2.2.4
with encryption off, using a logged-in gokapi-cli 1.1.3 configuration.
"""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


def get(url):
    with urlopen(url) as response:
        return response.read()


with TemporaryDirectory() as directory:
    path = Path(directory) / "test file.bin"
    payload = bytes(range(256)) * 1024
    path.write_bytes(payload)
    command = ["./sekai", "gokapi", "upload", str(path), "--config", sys.argv[1]]
    for option, value in [("--days", "0"), ("--days", "100001"), ("--downloads", "0")]:
        result = subprocess.run(command + [option, value], capture_output=True)
        assert result.returncode == 2 and option.encode() in result.stderr, result

    output = subprocess.check_output(command + ["--downloads", "1"], text=True)
    link = output.split("File Download URL: ")[1].strip()
    base, file_id = re.fullmatch(r"(.+)/d(?:/|\?id=)([a-zA-Z0-9_-]+)(?:/.*)?", link).groups()
    download = base + "/downloadFile?id=" + file_id
    error = re.compile(rb'URL=\./(?:\.\./)*error"')
    assert not error.search(get(link))
    assert get(download) == payload
    for target in (download, link):
        assert error.search(get(target))
