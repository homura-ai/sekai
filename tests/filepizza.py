"""Run with the URL of a private FilePizza v2.0.2 instance."""
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

sekai = Path(__file__).resolve().parents[1] / "sekai"
with TemporaryDirectory() as tmp, sync_playwright() as driver:
    browser = driver.chromium.launch()
    page = browser.new_page()
    page.goto(sys.argv[1])
    page.locator("#drop-zone-button").wait_for()
    source = Path(tmp, "pizza test.bin")
    source.write_bytes(os.urandom(2100003))
    page.locator('input[type="file"]').set_input_files(source)
    page.locator("#start-button").click()
    link = page.locator("#copyable-input-long-url").input_value()
    out = Path(tmp, "received files")
    command = [sekai, "filepizza", "receive", link, "--out", out]
    subprocess.run(command, check=True, timeout=60)
    saved = out / source.name
    assert saved.read_bytes() == source.read_bytes()
    page.get_by_text("DONE", exact=True).wait_for()

    saved.write_bytes(b"keep me")
    retry = subprocess.run(command, stderr=subprocess.PIPE, timeout=60)
    assert retry.returncode != 0 and b"already exists" in retry.stderr, retry.stderr
    assert saved.read_bytes() == b"keep me"
    browser.close()
