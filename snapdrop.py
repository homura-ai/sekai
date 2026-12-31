"""Drive a Snapdrop site's WebRTC client in an isolated browser."""

import os
import shutil
from urllib.parse import urlsplit


def run(args, parser):
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        parser.exit(1, "Install Playwright and its Chromium browser for Snapdrop.\n")

    url = urlsplit(args.server)
    if url.scheme not in ("http", "https") or not url.hostname or url.query or url.fragment:
        parser.error("--server must be an HTTP(S) site URL without query or fragment")
    if args.action == "receive" and not os.path.isdir(args.out):
        parser.error("--out must be an existing directory")
    if args.action == "send":
        for path in args.paths:
            if not os.path.isfile(path):
                parser.error(f"Expected a file: {path}")
            if os.path.getsize(path) == 0:
                parser.error(f"Snapdrop cannot transfer empty files: {path}")

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(service_workers="block")
            connect(page, args.server.rstrip("/") + "/")
            try:
                if args.action == "receive":
                    receive(page, args)
                else:
                    peers = page.evaluate("members")
                    if args.action == "discover":
                        for peer in peers:
                            print(peer["id"], peer["name"]["displayName"])
                    else:
                        send(page, peers, args)
            finally:
                page.close(run_before_unload=True)
    except (Error, OSError, EOFError) as error:
        parser.exit(1, f"Snapdrop: {error}\n")
    except KeyboardInterrupt:
        parser.exit(130)


def connect(page, url):
    # Load the site's own transport without the UI's automatic downloads.
    page.route("**/scripts/ui.js", lambda route: route.abort())
    page.goto(url, wait_until="domcontentloaded")
    page.evaluate("""() => {
        window.inbox = [];
        document.body.innerHTML = '<input type=file multiple>';
        Events.on('peers', e => window.members = e.detail.filter(p => p.rtcSupported));
        Events.on('display-name', e => window.alias = e.detail.message.displayName);
        Events.on('file-received', e => inbox.push(e.detail));
        window.server = new ServerConnection();
        window.manager = new PeersManager(server);
    }""")
    page.wait_for_function("window.members && window.alias")


def send(page, peers, args):
    matches = [p for p in peers if args.to in (p["id"], p["name"]["displayName"])]
    if len(matches) != 1:
        raise SystemExit("Expected one matching Snapdrop peer. Run discover and use its ID.")
    peer_id = matches[0]["id"]
    page.wait_for_function("id => manager.peers[id]?._isConnected()", arg=peer_id)
    page.set_input_files("input", args.paths)
    page.evaluate("""id => {
        window.targetPeer = manager.peers[id];
        targetPeer.sendFiles(document.querySelector('input').files);
    }""", peer_id)
    # Snapdrop clears _busy after the last transfer-complete acknowledgement.
    page.wait_for_function("!targetPeer._busy || !targetPeer._isConnected()", timeout=0)
    if page.evaluate("targetPeer._busy"):
        raise SystemExit("Snapdrop peer disconnected before acknowledging the transfer.")


def receive(page, args):
    alias = None
    while True:
        page.wait_for_function("last => alias !== last || inbox.length", arg=alias, timeout=0)
        current = page.evaluate("alias")
        if current != alias:
            alias = current
            print("Listening as", alias, flush=True)
            continue
        name, size = page.evaluate("[inbox[0].name, inbox[0].blob.size]")
        if (not isinstance(name, str) or name in ("", ".", "..")
                or any(c in name for c in ("/", "\\", "\0")) or os.path.splitdrive(name)[0]):
            print(f"Skipping invalid filename {name!r}", flush=True)
        elif args.yes or input(f"Save {name!r} ({size} bytes)? [y/N] ").lower() in ("y", "yes"):
            save(page, os.path.join(args.out, name))
        page.evaluate("() => { inbox.shift(); }")


def save(page, path):
    with page.expect_download() as download:
        page.evaluate("""() => {
            const link = document.createElement('a');
            link.href = URL.createObjectURL(inbox[0].blob);
            link.download = 'incoming';
            link.click();
            URL.revokeObjectURL(link.href);
        }""")
    file = download.value
    try:
        with open(file.path(), "rb") as source:
            try:
                dest = open(path, "xb")
            except FileExistsError:
                print(f"Skipping existing file {path!r}", flush=True)
                return
            try:
                with dest:
                    shutil.copyfileobj(source, dest)
            except BaseException:
                os.unlink(path)
                raise
        print(f"Saved {path!r}", flush=True)
    finally:
        file.delete()
