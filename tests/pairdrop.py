"""Run against a dedicated PairDrop site with temporary rooms enabled."""
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


@contextmanager
def transfer(*args):
    with subprocess.Popen(cli + list(args), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.kill()


with TemporaryDirectory() as tmp, sync_playwright() as driver:
    browser = driver.chromium.launch()
    page = browser.new_page()
    page.goto(sys.argv[1], wait_until="domcontentloaded")
    page.wait_for_function("sessionStorage.peer_id")
    peer_id = page.evaluate("sessionStorage.peer_id")
    page.locator("#join-public-room").click()
    page.wait_for_function("pairDrop.publicRoomDialog.roomId")
    room = page.evaluate("pairDrop.publicRoomDialog._getShareRoomUrl()")
    cli = [str(Path(__file__).resolve().parents[1] / "sekai"), "pairdrop", "--room", room]
    listing = subprocess.check_output(cli + ["discover"], timeout=45, text=True)
    assert peer_id in listing, listing
    source = Path(tmp, "test file.bin")
    source.write_bytes(os.urandom(2100003))
    with transfer("send", "--to", peer_id, str(source)) as sender:
        with page.expect_download() as event:
            page.locator("#accept-request").click()
        assert event.value.path().read_bytes() == source.read_bytes()
        page.locator("#receive-file-dialog [close]").click()
        assert sender.wait(timeout=30) == 0
    out = Path(tmp, "inbox")
    out.mkdir()
    second = Path(tmp, "notes.txt")
    second.write_text("PairDrop")
    with transfer("receive", "--out", str(out)) as receiver:
        peer = page.locator("x-peer.type-public-id")
        alias = receiver.stdout.readline().removeprefix("Joined as ").strip()
        peer = peer.filter(has_text=alias)
        peer.locator("input[type=file]").set_input_files([source, second])
        receiver.communicate("yes\n", timeout=45)
        assert receiver.returncode == 0
        for file in (source, second):
            assert (out / file.name).read_bytes() == file.read_bytes()
    with transfer("send", "--to", peer_id, str(source)) as sender:
        page.locator("#decline-request").click()
        assert sender.wait(timeout=30) != 0
    browser.close()
