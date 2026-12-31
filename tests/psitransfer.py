"""Run against a local, password-free PsiTransfer 2.4.8 with reusable links.

python3 tests/psitransfer.py http://127.0.0.1:3000
"""

from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from urllib.request import urlopen
from zipfile import ZipFile


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from psitransfer_transfer import receive as download

server = sys.argv[1].rstrip("/")
cli = ["./sekai", "psitransfer"]
with TemporaryDirectory() as directory:
    root = Path(directory)
    output = root / "downloads"
    output.mkdir()
    files = {"two words.txt": b"hello", "👩‍💻.bin": bytes(range(256)) * 20000, "empty": b""}
    for name, data in files.items():
        (root / name).write_bytes(data)
    paths = [str(root / name) for name in files]
    link = subprocess.check_output(cli + ["send", "--server", server] + paths, text=True).strip()
    assert link.startswith(server + "/")
    with urlopen(link + ".json") as response:
        group = json.load(response)
    # Independently retrieve the same ZIP as the web client's Download All.
    archive = server + "/files/" + link.split("/")[-1] + "++" + group["archiveToken"] + ".zip"
    with urlopen(archive) as response, ZipFile(BytesIO(response.read())) as bundle:
        assert {name: bundle.read(name) for name in bundle.namelist()} == files

    receive = cli + ["receive", link, "--out", str(output)]
    existing = output / "empty"
    existing.write_bytes(b"keep")
    assert subprocess.run(receive, capture_output=True).returncode != 0
    assert list(output.iterdir()) == [existing] and existing.read_bytes() == b"keep"
    existing.unlink()
    subprocess.run(receive, check=True)
    assert {p.name: p.read_bytes() for p in output.iterdir()} == files

    # Simulate the second GET failing after a one-time download was consumed.
    client = Mock()
    items = [{"key": key, "size": 4, "metadata": {"name": key, "retention": "one-time"}}
             for key in ("first", "second")]
    manifest = BytesIO(json.dumps({"items": items}).encode())
    first = BytesIO(b"data")
    manifest.status = first.status = 200
    client.getresponse.side_effect = [manifest, first, ConnectionResetError()]
    try:
        download(client, "/share", output)
    except ConnectionResetError:
        pass
    else:
        raise AssertionError("expected the second download to fail")
    assert (output / "first").read_bytes() == b"data"
    assert not (output / "second").exists()
