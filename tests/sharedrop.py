"""Run with a fresh, private ShareDrop Classic /rooms/... URL."""
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

room = sys.argv[1]
cli = [str(Path(__file__).resolve().parents[1] / "sekai"), "sharedrop", "--room", room]


def transfer(*args):
    return subprocess.Popen(cli + list(args), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


with TemporaryDirectory() as tmp, sync_playwright() as driver:
    browser = driver.chromium.launch()
    page = browser.new_page()
    page.goto(room, wait_until="domcontentloaded")
    label = page.locator(".you .user-ip span").inner_text()
    listing = subprocess.check_output(cli + ["discover"], timeout=45, text=True)
    assert label in listing, listing
    peer = page.locator(".others .peer")
    source = Path(tmp, "test file.bin")
    source.write_bytes(os.urandom(2100003))
    with transfer("send", "--to", label, str(source)) as sender:
        try:
            with page.expect_download() as event:
                peer.get_by_text("Save", exact=True).click()
            assert event.value.path().read_bytes() == source.read_bytes()
            assert sender.wait(timeout=30) == 0
        finally:
            if sender.poll() is None:
                sender.kill()
    out = Path(tmp, "inbox")
    out.mkdir()
    with transfer("receive", "--out", str(out)) as receiver:
        try:
            name = receiver.stdout.readline().split("Joined as ", 1)[-1].strip()
            peer = peer.filter(has=page.get_by_text(name, exact=True))
            peer.locator("input[type=file]").set_input_files(source)
            peer.get_by_text("Send", exact=True).click()
            receiver.communicate("yes\n", timeout=45)
            assert receiver.returncode == 0
            assert (out / source.name).read_bytes() == source.read_bytes()
        finally:
            if receiver.poll() is None:
                receiver.kill()
    with transfer("send", "--to", label, str(source)) as sender:
        try:
            page.get_by_text("Decline", exact=True).click()
            assert sender.wait(timeout=30) != 0
        finally:
            if sender.poll() is None:
                sender.kill()
    # Stop the browser sender immediately after acceptance, before it can
    # deliver all blocks. Sekai should exit without creating a partial file.
    page.evaluate("""() => {
        $.subscribe('response.p2p', (_, {connection, response}) => {
            if (response) connection.close();
        });
    }""")
    with transfer("receive", "--yes", "--out", str(out)) as receiver:
        try:
            name = receiver.stdout.readline().split("Joined as ", 1)[-1].strip()
            peer = page.locator(".peer").filter(has=page.get_by_text(name, exact=True))
            source.rename(Path(tmp, "interrupted.bin"))
            peer.locator("input[type=file]").set_input_files(Path(tmp, "interrupted.bin"))
            peer.get_by_text("Send", exact=True).click()
            assert receiver.wait(timeout=30) != 0
            assert not (out / "interrupted.bin").exists()
        finally:
            if receiver.poll() is None:
                receiver.kill()
    browser.close()
