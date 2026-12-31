"""Run with python3 tests/obex.py."""

import os
from pathlib import Path
import socket
import subprocess
import tempfile
import sys

import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

SEKAI = Path(__file__).resolve().parents[1] / "sekai"
OBEXD = os.environ.get("OBEXD", "/usr/libexec/bluetooth/obexd")
PEER = "01:02:03:04:05:06"


class Profiles(dbus.service.Object):
    @dbus.service.method("org.bluez.ProfileManager1", "osa{sv}", "", sender_keyword="sender")
    def RegisterProfile(self, path, uuid, options, sender=None):
        if uuid.lower().startswith("00001105"):
            self.profile = dbus.Interface(bus.get_object(sender, path, introspect=False),
                                          "org.bluez.Profile1")
            loop.quit()


def check(root, case):
    reject = case == "reject"
    src = root / "test file.bin"
    dst = root / "received.bin"
    src.write_bytes(os.urandom(1 if case == "collision" else 262145))
    receive = [SEKAI, "obex", "receive", "--from", "11:22:33:44:55:66" if reject else PEER, "--out", dst]
    send = [SEKAI, "obex", "send", "--to", "02:02:03:04:05:06", "--channel", "9", src]
    shim = root / "socket.so"
    subprocess.run(["cc", "-shared", "-fPIC", Path(__file__).with_name("obex_socket.c"),
                    "-ldl", "-o", shim], check=True)
    with tempfile.TemporaryDirectory(dir=root) as cache:
        client, server = socket.socketpair()
        env = dict(os.environ, DBUS_SYSTEM_BUS_ADDRESS=os.environ["DBUS_SESSION_BUS_ADDRESS"],
                   LD_PRELOAD=str(shim), CLIENT_FD=str(client.fileno()),
                   CLIENT_INO=str(os.fstat(client.fileno()).st_ino),
                   SERVER_INO=str(os.fstat(server.fileno()).st_ino))
        daemon = subprocess.Popen([OBEXD, "-n", "-r", cache], env=env,
                                  pass_fds=(client.fileno(),))
        try:
            GLib.timeout_add_seconds(5, loop.quit)
            loop.run()
            profiles.profile.NewConnection(dbus.ObjectPath("/dev/test"), dbus.types.UnixFd(server),
                                           dbus.Dictionary(signature="sv"))
            receiver = subprocess.Popen(receive, stdout=subprocess.PIPE, text=True)
            try:
                assert "Waiting" in receiver.stdout.readline()
                if case == "collision":
                    dst.write_bytes(b"existing")
                result = subprocess.run(send, timeout=10)
                if reject:
                    assert result.returncode == 1
                    assert receiver.poll() is None and not dst.exists()
                    assert not list(Path(cache).iterdir())
                    return
                result.check_returncode()
                if case == "collision":
                    assert receiver.wait(timeout=5) == 1
                    assert dst.read_bytes() == b"existing"
                    saved, = Path(cache).glob("*/payload")
                    assert saved.read_bytes() == src.read_bytes()
                    return
                assert receiver.wait(timeout=5) == 0
                assert dst.read_bytes() == src.read_bytes()
                assert not list(Path(cache).iterdir())
                assert subprocess.run(receive, capture_output=True).returncode == 2
                assert dst.read_bytes() == src.read_bytes()
            finally:
                receiver.kill()
                receiver.wait()
        finally:
            daemon.terminate()
            daemon.wait(timeout=5)
            client.close()
            server.close()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        for case in ("accept", "reject", "collision"):
            subprocess.run(["dbus-run-session", "--", sys.executable, __file__, case],
                           check=True, timeout=20)
    else:
        DBusGMainLoop(set_as_default=True)
        loop = GLib.MainLoop()
        bus = dbus.SessionBus()
        name = dbus.service.BusName("org.bluez", bus, do_not_queue=True)
        profiles = Profiles(bus, "/org/bluez")
        with tempfile.TemporaryDirectory() as temp:
            check(Path(temp), sys.argv[1])
