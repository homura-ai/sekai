"""Discover and send through Linux Mint's running Warpinator client."""

import os
from pathlib import Path

SERVICE = "org.x.Warpinator"


def run(args, parser):
    try:
        from gi.repository import Gio, GLib
    except ImportError:
        parser.error("Install PyGObject with Gio to use Warpinator")

    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)

        def call(method, params=None):
            return bus.call_sync(
                SERVICE, "/org/x/Warpinator", SERVICE, method, params,
                None, Gio.DBusCallFlags.NO_AUTO_START, -1, None,
            ).unpack()

        peers, = call("ListRemotes")
        if args.action == "discover":
            for peer in peers:
                print(peer["uuid"], peer["display-name"], peer["username"] + "@" + peer["hostname"])
            return

        if not any(peer["uuid"] == args.to for peer in peers):
            parser.error("Choose an online Warpinator peer ID from discover")
        uris = []
        names = set()
        for path in args.paths:
            if not os.path.isfile(path) or not os.access(path, os.R_OK):
                parser.error(f"Not a readable file: {path}")
            source = Path(path).resolve()
            if source.name in names:
                parser.error(f"Duplicate destination filename: {source.name}")
            names.add(source.name)
            uris.append(source.as_uri())
        call("SendFiles", GLib.Variant("(sas)", (args.to, uris)))
        print("Send requested. Check Warpinator for transfer progress.")
    except GLib.Error as error:
        parser.exit(1, f"Open Warpinator in this desktop session: {error.message}\n")
