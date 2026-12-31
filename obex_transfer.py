"""Bluetooth Object Push using the BlueZ session bus service."""

import errno
import os
from pathlib import Path
import re
import shutil
import tempfile


SERVICE = "org.bluez.obex"
BASE = "/org/bluez/obex"
AGENT = "/sekai/agent"
TRANSFER = SERVICE + ".Transfer1"
PROPERTIES = "org.freedesktop.DBus.Properties"


def save(source, destination):
    # Publish without replacing a file created while we were waiting.
    try:
        os.link(source, destination)
    except OSError as error:
        if error.errno not in (errno.EXDEV, errno.EPERM, errno.EOPNOTSUPP):
            raise
        with source.open("rb") as src, destination.open("xb") as dst:
            shutil.copyfileobj(src, dst)


def run(args, parser):
    sending = args.action == "send"
    address = (args.to if sending else args.peer).upper()
    if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address):
        parser.error("expected a Bluetooth address like 12:34:56:78:9A:BC")
    if sending:
        path = Path(args.path).absolute()
        if not path.is_file():
            parser.error("expected a regular file")
        if args.channel is not None and not 1 <= args.channel <= 30:
            parser.error("expected an RFCOMM channel from 1 to 30")
    else:
        path = Path(args.out).absolute()
        if not path.parent.is_dir() or os.path.lexists(path):
            parser.error("--out must be a new file in an existing directory")

    try:
        import dbus.service
        from dbus.mainloop.glib import DBusGMainLoop
        from gi.repository import GLib
    except ImportError:
        parser.exit(1, "Install dbus-python and PyGObject for Bluetooth Object Push.\n")

    DBusGMainLoop(set_as_default=True)
    loop = GLib.MainLoop()
    transfer = status = None

    def changed(interface, values, invalidated, object_path):
        nonlocal status
        if interface == TRANSFER and object_path == transfer and "Status" in values:
            status = values["Status"]
            if status in ("complete", "error"):
                loop.quit()

    def removed(object_path, interfaces):
        if object_path == transfer and TRANSFER in interfaces:
            loop.quit()

    def interface(obj, name):
        return dbus.Interface(bus.get_object(owner, obj, introspect=False), name)

    class Agent(dbus.service.Object):
        file = error = None

        @dbus.service.method(SERVICE + ".Agent1", "o", "s", sender_keyword="sender")
        def AuthorizePush(self, obj, sender=None):
            nonlocal transfer
            try:
                if sender != owner or transfer is not None:
                    raise ValueError("unexpected push")
                session = interface(obj, PROPERTIES).Get(TRANSFER, "Session")
                info = interface(session, PROPERTIES).GetAll(SERVICE + ".Session1")
                if info["Destination"].upper() != address:
                    raise ValueError("unexpected sender")
                # obexd confines writes to its own root. Ignore the remote filename.
                self.file = Path(tempfile.mkdtemp(dir=str(info["Root"]))) / "payload"
                transfer = obj
                return str(self.file)
            except (OSError, KeyError, dbus.DBusException) as error:
                self.error = error
                loop.quit()
                raise dbus.DBusException(str(error), name=SERVICE + ".Error.Rejected")
            except ValueError as error:
                raise dbus.DBusException(str(error), name=SERVICE + ".Error.Rejected")

        @dbus.service.method(SERVICE + ".Agent1", "", "", sender_keyword="sender")
        def Cancel(self, sender=None):
            if sender == owner:
                loop.quit()

        @dbus.service.method(SERVICE + ".Agent1", "", "", sender_keyword="sender")
        def Release(self, sender=None):
            self.Cancel(sender)

    try:
        bus = dbus.SessionBus()
        owner = bus.get_object(SERVICE, BASE, introspect=False).bus_name
        bus.watch_name_owner(owner, lambda name: None if name else loop.quit())
        bus.add_signal_receiver(changed, "PropertiesChanged", PROPERTIES, owner,
                                path_keyword="object_path")
        bus.add_signal_receiver(removed, "InterfacesRemoved",
                                "org.freedesktop.DBus.ObjectManager", owner)
        if sending:
            client = interface(BASE, SERVICE + ".Client1")
            options = dbus.Dictionary({"Target": "opp"}, signature="sv")
            if args.channel:
                options["Channel"] = dbus.Byte(args.channel)
            session = client.CreateSession(address, options)
            try:
                push = interface(session, SERVICE + ".ObjectPush1")
                transfer, props = push.SendFile(str(path))
                status = props.get("Status")
                if status not in ("complete", "error"):
                    loop.run()
            finally:
                client.RemoveSession(session)
        else:
            agent = Agent(bus, AGENT)
            manager = interface(BASE, SERVICE + ".AgentManager1")
            manager.RegisterAgent(dbus.ObjectPath(AGENT))
            try:
                print(f"Waiting for one file from {address}", flush=True)
                loop.run()
                if agent.error:
                    parser.exit(1, f"Cannot accept Bluetooth push: {agent.error}\n")
                if status == "complete":
                    try:
                        save(agent.file, path)
                    except OSError as error:
                        saved = agent.file
                        agent.file = None
                        parser.exit(1, f"Cannot save to {path}: {error}. File kept at {saved}\n")
            finally:
                try:
                    manager.UnregisterAgent(dbus.ObjectPath(AGENT))
                finally:
                    if agent.file:
                        shutil.rmtree(agent.file.parent)
        if status != "complete":
            parser.exit(1, "Bluetooth Object Push did not complete.\n")
        print(f"{'Sent' if sending else 'Received'} {path}")
    except (OSError, dbus.DBusException) as error:
        parser.exit(1, f"Bluetooth Object Push failed (check BlueZ obexd): {error}\n")
    except KeyboardInterrupt:
        parser.exit(130, "Bluetooth Object Push interrupted.\n")
