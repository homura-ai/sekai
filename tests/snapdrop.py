"""Run against a dedicated, idle RobinLinus/snapdrop site."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright


url = sys.argv[1]
cli = [str(Path(__file__).resolve().parents[1] / "sekai"), "snapdrop", "--server", url]
with tempfile.TemporaryDirectory() as work, sync_playwright() as playwright:
    source = Path(work) / "test file.bin"
    source.touch()
    empty = subprocess.run([*cli, "send", "--to", "peer", source],
                           capture_output=True, text=True, timeout=10)
    assert empty.returncode and "empty files" in empty.stderr
    source.write_bytes(os.urandom(1200000))
    out = Path(work) / "out"
    out.mkdir()
    page = playwright.chromium.launch().new_page()
    page.goto(url)
    page.wait_for_function("document.querySelector('#displayName').title")
    name = page.locator("#displayName").inner_text().split("known as ")[1]
    peers = subprocess.check_output([*cli, "discover"], text=True, timeout=40)
    assert name in peers, peers
    page.evaluate("window.addEventListener('file-received', e => window.received = e.detail)")
    subprocess.run([*cli, "send", "--to", name, source], check=True, timeout=45)
    page.wait_for_function("window.received")
    assert page.evaluate("received.name") == source.name
    with page.expect_download() as download:
        page.locator("#download").click()
    assert download.value.path().read_bytes() == source.read_bytes()

    opened = set()
    page.on("console", lambda msg: opened.add(msg.text) if "channel opened" in msg.text else None)
    receiver = subprocess.Popen([*cli, "receive", "--out", out, "--yes"],
                                stdout=subprocess.PIPE, text=True)
    try:
        alias = receiver.stdout.readline().strip().removeprefix("Listening as ")
        assert alias
        peer = page.locator("x-peer").filter(has_text=alias)
        peer.wait_for()
        channel = "RTC: channel opened with " + peer.get_attribute("id")
        if channel not in opened:
            page.wait_for_event("console", predicate=lambda msg: msg.text == channel)
        peer.locator("input").set_input_files(source)
        assert receiver.stdout.readline().startswith("Saved ")
        assert (out / source.name).read_bytes() == source.read_bytes()
        source.write_bytes(b"replacement")
        peer.locator("input").set_input_files(source)
        assert receiver.stdout.readline().startswith("Skipping existing")
        assert (out / source.name).stat().st_size == 1200000
    finally:
        receiver.send_signal(signal.SIGINT)
        receiver.wait(timeout=10)
