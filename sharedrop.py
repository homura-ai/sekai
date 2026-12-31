"""Drive the ShareDrop Classic client in a fresh Chromium context."""

import shutil
from pathlib import Path
from urllib.parse import urlsplit


def run(args):
    room = urlsplit(args.room)
    if room.scheme not in ("http", "https") or not room.hostname:
        raise SystemExit("Provide a trusted ShareDrop Classic HTTP(S) room URL.")
    if args.action == "send":
        if not Path(args.path).is_file() or not Path(args.path).stat().st_size:
            raise SystemExit("ShareDrop Classic requires a nonempty file.")
    if args.action == "receive" and not Path(args.out).is_dir():
        raise SystemExit("--out must be an existing directory")
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        raise SystemExit("Install playwright and run python -m playwright install chromium.")

    try:
        with sync_playwright() as driver:
            browser = driver.chromium.launch()
            page = browser.new_page()
            page.add_init_script("localStorage.setItem('show-instructions-for-app', 'yup')")
            page.goto(args.room, wait_until="domcontentloaded")
            label = page.locator(".you .user-ip span").inner_text()
            print(f"Joined as {label}", flush=True)
            if args.action == "receive":
                receive(page, args)
            else:
                widgets = page.locator(".others .peer")
                widgets.first.wait_for()
                peers = [(peer, peer.query_selector(".user-ip span").inner_text(),
                          peer.query_selector("img.gravatar").get_attribute("title"))
                         for peer in widgets.element_handles()]
                if args.action == "discover":
                    for _, name, peer_id in peers:
                        print(name, peer_id)
                else:
                    send(page, peers, args)
            browser.close()
    except (Error, OSError, EOFError) as error:
        raise SystemExit(f"ShareDrop: {error}") from None


def send(page, peers, args):
    matches = [peer for peer, name, peer_id in peers if args.to in (name, peer_id)]
    if len(matches) != 1:
        raise SystemExit("No unique match. Use a peer ID from discover.")
    peer = matches[0]
    # Classic signals file_sent when it queues the last chunk. Keep Chromium
    # alive until the recipient closes this connection after saving the file.
    peer.evaluate("""element => {
        const id = element.querySelector('img.gravatar').title;
        $.subscribe('outgoing_peer_connection.p2p', (_, {connection}) => {
            if (connection.peer !== id) return;
            let sent = false;
            $.subscribe('file_sent.p2p', (_, data) => {
                if (data.connection === connection) sent = true;
            });
            $.subscribe('response.p2p', (_, data) => {
                if (data.connection === connection && !data.response)
                    window.sekaiResult = 'Transfer declined';
            });
            connection.on('error', () => window.sekaiResult = 'Connection failed');
            connection.on('close', () => {
                window.sekaiResult ||= sent ? 'sent' : 'Disconnected';
            });
        });
    }""")
    peer.wait_for_selector("input[type=file]", state="attached").set_input_files(args.path)
    peer.wait_for_selector("button:text-is('Send')").click()
    result = page.wait_for_function("window.sekaiResult", timeout=0).json_value()
    if result != "sent":
        raise SystemExit(result)
    print("Sent", args.path)


def receive(page, args):
    offer = page.locator(".peer:has(button:text-is('Save'))").first
    offer.wait_for(timeout=0)
    peer = offer.element_handle()
    save = peer.query_selector("button:text-is('Save')")
    message = peer.query_selector(".popover-body p").inner_text()
    if not args.yes and input(f"{message!r} Accept? [y/N] ").lower() not in ("y", "yes"):
        peer.query_selector("button:text-is('Decline')").click()
        raise SystemExit("Transfer declined")
    peer.evaluate("""element => {
        const id = element.querySelector('img.gravatar').title;
        $.subscribe('file_received.p2p disconnected.p2p incoming_dc_connection_error.p2p',
            (event, {connection}) => {
                if (connection.peer !== id) return;
                // Classic closes the connection inside its file_received
                // handler, before later subscribers see the receipt.
                if (event.type === 'file_received') window.sekaiResult = 'received';
                else queueMicrotask(() => window.sekaiResult ||= 'Disconnected');
            });
    }""")
    with page.expect_download(timeout=0) as event:
        save.click()
        if page.wait_for_function("window.sekaiResult", timeout=0).json_value() != "received":
            raise SystemExit("ShareDrop disconnected before the file arrived")
    download = event.value
    name = download.suggested_filename
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise SystemExit("Invalid download name")
    destination = Path(args.out) / name
    with download.path().open("rb") as source, destination.open("xb") as output:
        shutil.copyfileobj(source, output)
    print("Saved", destination)
