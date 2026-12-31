"""WebDAV transfers for Nextcloud and Dufs."""

import base64
import http.client
import os
import shutil
from contextlib import closing
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree


def authorize(headers, username, password):
    auth = (username + ":" + password).encode()
    headers["Authorization"] = "Basic " + base64.b64encode(auth).decode("ascii")


def remote_path(target, remote):
    if any(part in ("", ".", "..") for part in remote.split("/")):
        raise ValueError("expected a relative remote path")
    return target + "/" + quote(remote)


def nextcloud(args, server):
    headers = {"X-Requested-With": "XMLHttpRequest"}
    identity = args.user if args.user is not None else args.share
    if not identity or identity in (".", "..") or "/" in identity or ":" in identity:
        raise ValueError("invalid user ID or share token")
    if args.user is not None:
        endpoint = "remote"
        username = args.user
        password = os.environ.get("NEXTCLOUD_PASSWORD")
        if not password:
            raise ValueError("set NEXTCLOUD_PASSWORD to your app password")
    else:
        endpoint = "public"
        username = "anonymous"
        password = os.environ.get("NEXTCLOUD_SHARE_PASSWORD")
    if password:
        authorize(headers, username, password)
    target = server.path.rstrip("/") + "/" + endpoint + ".php/dav/files/" + quote(identity)
    if not (args.share and args.action == "download" and args.remote == "."):
        target = remote_path(target, args.remote)
    return target, headers


def dufs(args, server):
    headers = {}
    if args.user is not None:
        if not args.user or ":" in args.user:
            raise ValueError("invalid Dufs username")
        password = os.environ.get("DUFS_PASSWORD")
        if not password:
            raise ValueError("set DUFS_PASSWORD to your Dufs password")
        authorize(headers, args.user, password)
    target = server.path.rstrip("/")
    remote = args.remote.rstrip("/") if args.action == "list" else args.remote
    if remote or args.action != "list":
        target = remote_path(target, remote)
    return target, headers


def browse(conn, target, headers):
    conn.request("PROPFIND", target, headers={**headers, "Depth": "1"})
    with conn.getresponse() as response:
        if response.status != 207:
            raise ValueError("list returned HTTP %d" % response.status)
        entries = ElementTree.parse(response).findall("{DAV:}response")
    for entry in entries:
        href = entry.findtext("{DAV:}href")
        if not href:
            raise ValueError("missing WebDAV href")
        folder = entry.find(".//{DAV:}collection") is not None
        if unquote(href).rstrip("/") == unquote(target).rstrip("/"):
            if not folder:
                raise ValueError("expected a directory")
            continue
        name = entry.findtext(".//{DAV:}displayname")
        if name:
            print((name if name.isprintable() else repr(name)) + ("/" if folder else ""))


def transfer(args):
    server = urlsplit(args.server)
    if (server.scheme not in ("https", "http") or not server.hostname
            or server.username is not None or server.query or server.fragment):
        raise ValueError("expected a server URL without credentials, query or fragment")
    if (server.scheme == "http" and server.hostname not in ("localhost", "127.0.0.1", "::1")
            and (args.backend == "nextcloud" or args.user is not None)):
        raise ValueError("use HTTPS outside localhost")

    if args.backend == "nextcloud":
        target, headers = nextcloud(args, server)
    else:
        target, headers = dufs(args, server)

    connection = http.client.HTTPSConnection if server.scheme == "https" else http.client.HTTPConnection
    with closing(connection(server.netloc)) as conn:
        if args.action == "list":
            return browse(conn, target + "/", headers)
        path = Path(args.path)
        if args.action == "upload":
            if not path.is_file():
                raise ValueError("expected a local file")
            with path.open("rb") as source:
                headers["Content-Length"] = str(os.fstat(source.fileno()).st_size)
                headers["If-None-Match"] = "*"
                conn.request("PUT", target, source, headers)
            with conn.getresponse() as response:
                if response.status not in (200, 201, 204):
                    raise ValueError("upload returned HTTP %d" % response.status)
        else:
            conn.request("GET", target, headers=headers)
            with conn.getresponse() as response:
                if response.status != 200:
                    raise ValueError("download returned HTTP %d" % response.status)
                if args.backend == "dufs" and not response.getheader("Content-Disposition"):
                    raise ValueError("expected a Dufs file")
                output = path.open("xb")
                try:
                    with output:
                        shutil.copyfileobj(response, output)
                        if response.length:
                            raise ValueError("incomplete download")
                except BaseException:
                    path.unlink()
                    raise


def run(args, parser):
    try:
        transfer(args)
    except (OSError, ValueError, ElementTree.ParseError, http.client.HTTPException) as exc:
        parser.error(str(exc))
