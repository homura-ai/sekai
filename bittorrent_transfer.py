"""Single-file BitTorrent v1 transfers using libtorrent."""

import hashlib
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


def create(lt, args):
    source = Path(args.path).absolute()
    if not source.is_file() or not source.stat().st_size:
        raise ValueError("seed a nonempty regular file")
    tracker = urlsplit(args.tracker)
    if tracker.scheme not in ("http", "https", "udp") or not tracker.hostname:
        raise ValueError("expected an HTTP, HTTPS or UDP tracker URL")
    files = lt.file_storage()
    files.add_file(source.name, source.stat().st_size)
    torrent = lt.create_torrent(files, 0, lt.create_torrent.v1_only)
    torrent.set_priv(True)
    torrent.add_tracker(args.tracker)
    lt.set_piece_hashes(torrent, str(source.parent))
    data = lt.bencode(torrent.generate())
    info = lt.torrent_info(data)
    if info.files().file_path(0) != source.name:
        raise ValueError("unsupported source filename")
    with open(args.torrent, "xb") as output:
        output.write(data)
    return info, source.parent


def transfer(lt, info, directory, seed):
    session = lt.session({"enable_dht": False, "enable_lsd": False,
                          "enable_upnp": False, "enable_natpmp": False})
    params = lt.add_torrent_params()
    params.ti = info
    params.save_path = str(directory)
    flags = lt.torrent_flags
    params.flags &= ~(flags.auto_managed | flags.paused)
    params.flags |= flags.disable_pex | flags.override_web_seeds
    if seed:
        params.flags |= flags.upload_mode
    handle = session.add_torrent(params)
    announced = False
    while True:
        status = handle.status()
        if status.errc.value():
            raise RuntimeError(status.errc.message())
        if status.is_seeding:
            if not seed:
                return
            if not announced:
                print("Seeding until Ctrl+C", flush=True)
                announced = True
        elif seed and status.state == lt.torrent_status.downloading:
            raise ValueError("source failed piece verification")
        time.sleep(0.2)


def verify(info, path):
    with path.open("rb") as stream:
        for index in range(info.num_pieces()):
            data = stream.read(info.piece_size(index))
            if hashlib.sha1(data).digest() != info.hash_for_piece(index):
                raise ValueError(f"piece {index} failed verification")
        if stream.read(1):
            raise ValueError("unexpected trailing data")


def run(args, parser):
    try:
        import libtorrent as lt
    except ImportError:
        parser.error("install the libtorrent 2 Python bindings")
    try:
        if args.action == "seed":
            info, directory = create(lt, args)
            transfer(lt, info, directory, True)
        else:
            out = Path(args.out).absolute()
            if os.path.lexists(out):
                raise ValueError(f"destination exists: {out}")
            info = lt.torrent_info(str(Path(args.torrent).absolute()))
            if (not info.info_hashes().has_v1() or info.num_files() != 1
                    or info.files().file_flags(0) & (lt.file_storage.flag_symlink |
                                                    lt.file_storage.flag_pad_file)):
                raise ValueError("expected a single regular file with v1 piece hashes")
            if not info.trackers():
                raise ValueError("torrent needs a tracker")
            info.rename_file(0, "payload")
            with TemporaryDirectory(dir=str(out.parent)) as tmp:
                transfer(lt, info, tmp, False)
                payload = Path(tmp) / "payload"
                verify(info, payload)
                os.link(payload, out)
            print(f"Verified {info.num_pieces()} pieces and saved {out}")
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    except KeyboardInterrupt:
        raise SystemExit(130)
    return 0
