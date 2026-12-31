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
    outsider = browser.new_page()
    outsider.goto(sys.argv[1], wait_until="domcontentloaded")
    outsider.wait_for_function("sessionStorage.peer_id")
    listing = subprocess.check_output(cli + ["discover"], timeout=45, text=True)
    assert listing.split()[0] == peer_id, listing
    assert outsider.evaluate("sessionStorage.peer_id") not in listing
    assert "'" in listing, listing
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
        alias = receiver.stdout.readline().split("Joined as ", 1)[-1].strip()
        peer = peer.filter(has_text=alias)
        peer.wait_for()
        assert outsider.locator("x-peer").filter(has_text=alias).count() == 0
        peer.locator("input[type=file]").set_input_files([source, second])
        output, _ = receiver.communicate("yes\n", timeout=45)
        assert repr(str(out / second.name)) in output, output
        assert receiver.returncode == 0
        for file in (source, second):
            assert (out / file.name).read_bytes() == file.read_bytes()
    with transfer("send", "--to", peer_id, str(source)) as sender:
        page.wait_for_function("pairDrop.receiveRequestDialog.correspondingPeerId")
        # A different room member's acknowledgement must not finish this send.
        other = browser.new_page()
        other.goto(room, wait_until="domcontentloaded")
        sender_id = page.evaluate("pairDrop.receiveRequestDialog.correspondingPeerId")
        other.locator(f'x-peer[id="{sender_id}"]').wait_for()
        other.evaluate("""id => pairDrop.peers.peers[id].sendJSON(
            {type: 'file-transfer-complete'})""", sender_id)
        try:
            sender.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        else:
            raise AssertionError("Unrelated peer ended the transfer")
        page.locator("#decline-request").click()
        other.close()
        assert sender.wait(timeout=30) != 0
    existing = out / second.name
    existing.write_bytes(b"keep")
    with transfer("receive", "--yes", "--out", str(out)) as receiver:
        alias = receiver.stdout.readline().split("Joined as ", 1)[-1].strip()
        peer = page.locator("x-peer.type-public-id").filter(has_text=alias)
        peer.locator("input[type=file]").set_input_files(second)
        assert receiver.wait(timeout=30) != 0
        assert existing.read_bytes() == b"keep"
    browser.close()
