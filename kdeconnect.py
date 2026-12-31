"""Use the desktop KDE Connect daemon on the session bus."""

import os
from pathlib import Path

SERVICE = "org.kde.kdeconnect"
ROOT = "/modules/kdeconnect"
SHARE = SERVICE + ".device.share"


def run(args, parser):
    try:
        from gi.repository import Gio, GLib
    except ImportError:
        parser.error("Install PyGObject with Gio to use KDE Connect")

    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)

        def call(path, interface, method, signature, *values):
            return bus.call_sync(
                SERVICE, path, interface, method, GLib.Variant(signature, values),
                None, Gio.DBusCallFlags.NONE, -1, None,
            ).unpack()

        devices, = call(ROOT, SERVICE + ".daemon", "deviceNames", "(bb)", True, True)
        if args.action == "discover":
            for device, name in devices.items():
                print(device, name)
            return

        if args.action == "send":
            if args.to not in devices:
                parser.error("Choose a paired, reachable device ID from discover")
            urls = []
            for path in args.paths:
                if not os.path.isfile(path) or not os.access(path, os.R_OK):
                    parser.error(f"Not a readable file: {path}")
                urls.append(Path(path).absolute().as_uri())
            call(f"{ROOT}/devices/{args.to}/share", SHARE, "shareUrls", "(as)", urls)
            return

        def received(connection, sender, path, interface, signal, params):
            url, = params.unpack()
            if url.startswith("file:///"):
                print(path.split("/")[-2], url, flush=True)

        bus.signal_subscribe(
            SERVICE, SHARE, "shareReceived", None, None,
            Gio.DBusSignalFlags.NONE, received,
        )
        print("Listening for files saved by KDE Connect. Press Ctrl+C to stop reporting.", flush=True)
        GLib.MainLoop().run()
    except KeyboardInterrupt:
        return
    except GLib.Error as error:
        parser.exit(1, f"Check KDE Connect and its Share plugin: {error.message}\n")
