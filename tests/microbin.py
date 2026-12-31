"""Run python3 tests/microbin.py URL against a disposable MicroBin 2.2.0."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen


def get(url):
    with urlopen(url) as response:
        return response.read()


server = sys.argv[1].rstrip("/")
cli = ["./sekai", "microbin"]
send = cli + ["send", "--server", server + "/"]
text = "こんにちは\n<notes> & more"
with TemporaryDirectory() as directory:
    first = Path(directory) / "test file.bin"
    first.write_bytes(bytes(range(256)) * 1024)
    second = Path(directory) / "other.txt"
    second.write_bytes(b"second attachment")
    for args in [["--text", text], [first], ["--text", text, first, second]]:
        link = subprocess.check_output(send + args, text=True).strip()
        assert link.startswith(server + "/upload/")
        slug = link.rsplit("/", 1)[1]
        opened = subprocess.check_output(cli + ["open", link], text=True,
                                         env=dict(os.environ, BROWSER="echo %s"))
        assert opened.strip() == link
        assert slug.encode() in get(link)
        if text in args:
            assert get(server + "/raw/" + slug) == text.encode()
        if first in args:
            assert get(server + "/file/" + slug) == first.read_bytes()
        if second in args:
            assert get(server + "/file/" + slug + "?fname=other.txt") == second.read_bytes()

    collision = Path(directory) / "test_file.bin"
    collision.touch()
    for command in [send, send + [first, collision], send + [directory],
                    cli + ["open", "file:///upload/local"]]:
        result = subprocess.run(command, capture_output=True)
        assert result.returncode and not result.stdout and b"Traceback" not in result.stderr, result
