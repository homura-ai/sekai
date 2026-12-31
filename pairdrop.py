"""Join an existing temporary room using PairDrop's browser client."""

import os
import re
import shutil
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def run(args, parser):
    url = urlsplit(args.room)
    query = parse_qs(url.query, keep_blank_values=True)
    if (url.scheme not in ("http", "https") or not url.hostname or url.fragment
            or list(query) != ["room_id"] or len(query["room_id"]) != 1
            or not re.fullmatch("[a-zA-Z]{5}", query["room_id"][0])):
        parser.error("Use a PairDrop invitation URL ending in ?room_id=abcde")
    if args.action == "receive" and not os.path.isdir(args.out):
        parser.error("--out must be an existing directory")
    for path in getattr(args, "paths", []):
        if not os.path.isfile(path) or not os.path.getsize(path):
            parser.error(f"Expected a nonempty file: {path}")

    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        parser.exit(1, "Install Playwright and its Chromium browser for PairDrop.\n")

    try:
        with sync_playwright() as driver:
            browser = driver.chromium.launch()
            page = browser.new_page(service_workers="block")
            try:
                join(page, args.room)
                if args.action == "receive":
                    receive(page, args)
                elif args.action == "discover":
                    wait(page, "joined.every(id => members().some(p => p[0] === id))", timeout=30000)
                    for peer_id, name in page.evaluate("members()"):
                        print(peer_id, repr(name))
                else:
                    send(page, args)
            finally:
                if not page.is_closed():
                    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
                page.close()
    except (Error, OSError, EOFError) as error:
        parser.exit(1, f"PairDrop: {error}\n")
    except KeyboardInterrupt:
        parser.exit(130)


def join(page, url):
    # PairDrop also joins a local IP room by default. Keep even automatic
    # acceptance scoped to this invitation and let the CLI handle consent.
    page.add_init_script("""
        addEventListener('join-ip-room', e => e.stopImmediatePropagation());
        addEventListener('display-name', e => window.alias = e.detail.displayName);
        addEventListener('public-room-id-invalid', () => window.failure = 'Room expired or invalid');
        addEventListener('ws-disconnected', () => window.failure = 'Server disconnected');
        addEventListener('peers', e => {
            if (e.detail.roomType === "public-id") window.joined = e.detail.peers.map(p => p.id);
        });
        addEventListener('peer-left', e => {
            if (window.joined) window.joined = joined.filter(id => id !== e.detail.peerId);
        });
        window.members = () => Array.from(document.querySelectorAll('x-peer.type-public-id'),
            el => [el.id, el.querySelector('.name').textContent]);
        addEventListener('peer-disconnected', e => {
            if (e.detail === window.target && !window.inbox && !window.sent) window.failure = 'Peer disconnected';
        });
        addEventListener('files-transfer-request', e => {
            e.stopImmediatePropagation();
            if (window.target || !members().some(p => p[0] === e.detail.peerId)) return;
            window.target = e.detail.peerId;
            window.offer = e.detail.request.header.map(({name, size}) => [name, size]);
        });
        addEventListener('set-progress', ({detail}) => {
            if (detail.peerId === window.target && detail.status === 'wait' && detail.progress === 1)
                window.failure = window.offer ? 'Invalid transfer' : 'Transfer declined';
        });
        addEventListener('files-received', e => {
            e.stopImmediatePropagation();
            if (e.detail.peerId === window.target) window.inbox = e.detail.files;
        });
    """)
    page.goto(url, wait_until="domcontentloaded")
    wait(page, "window.joined && window.alias", timeout=30000)
    if not page.evaluate("joined.length"):
        raise SystemExit("No peers in PairDrop room")


def wait(page, condition, timeout=0):
    page.wait_for_function(f"window.failure || ({condition})", timeout=timeout)
    failure = page.evaluate("window.failure")
    if failure:
        raise SystemExit(f"PairDrop: {failure}")


def send(page, args):
    if args.to not in page.evaluate("joined"):
        raise SystemExit("Unknown PairDrop peer. Run discover and use its ID.")
    page.evaluate("id => window.target = id", args.to)
    wait(page, "members().some(p => p[0] === target)", timeout=30000)
    # The global files-sent event has no peer ID. Observe the selected
    # connection's acknowledgement of the last file in the batch.
    page.evaluate("""() => {
        const peer = pairDrop.peers.peers[target];
        const complete = peer._onFileTransferCompleted.bind(peer);
        peer._onFileTransferCompleted = () => {
            if (!peer._chunker) return;
            complete();
            if (!peer._busy) window.sent = true;
        };
    }""")
    page.locator(f'x-peer[id="{args.to}"] input[type=file]').set_input_files(args.paths)
    wait(page, "window.sent")


def receive(page, args):
    print("Joined as", page.evaluate("alias"), flush=True)
    wait(page, "window.offer")
    offer = page.evaluate("offer")
    paths = []
    for name, size in offer:
        if (not isinstance(name, str) or name in ("", ".", "..") or not size
                or any(c in name for c in ("/", "\\", "\0")) or os.path.splitdrive(name)[0]):
            raise SystemExit(f"Invalid or empty file: {name!r}")
        path = Path(args.out) / name
        if path in paths or os.path.lexists(path):
            raise SystemExit(f"Destination already exists or repeated: {path!r}")
        paths.append(path)
    sender = page.evaluate("pairDrop.peersUI.peers[target].name.displayName")
    accepted = args.yes or input(f"Accept {offer!r} from {sender!r}? [y/N] ").lower() in ("y", "yes")
    page.evaluate("""accepted => Events.fire('respond-to-files-transfer-request',
        {to: target, accepted})""", accepted)
    if not accepted:
        raise SystemExit("Transfer declined")
    wait(page, "window.inbox")
    if page.evaluate("inbox.map(f => [f.name, f.size])") != offer:
        raise SystemExit("Received files differ from the offer")
    for index, path in enumerate(paths):
        with page.expect_download() as event:
            page.evaluate("""i => {
                const a = document.createElement('a');
                a.download = 'incoming';
                a.href = URL.createObjectURL(inbox[i]);
                a.click();
            }""", index)
        with event.value.path().open("rb") as source, path.open("xb") as output:
            shutil.copyfileobj(source, output)
        print("Saved", repr(str(path)))
