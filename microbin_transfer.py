"""Create public MicroBin pastes and open their links."""

from contextlib import ExitStack
from pathlib import Path
import re
from urllib.parse import urlsplit
import webbrowser


def send(server, text, paths):
    import requests
    from requests_toolbelt.multipart.encoder import MultipartEncoder

    fields = [("content", text or "")]
    names = set()
    with ExitStack() as stack:
        for path in map(Path, paths):
            if not path.is_file():
                raise ValueError(f"expected a regular file: {path}")
            # MicroBin maps these characters to underscores before saving.
            name = re.sub(r'[\x00-\x20\x7f-\x9f<>:"\\|?*]', "_", path.name)
            if name in names:
                raise ValueError(f"duplicate attachment name: {name}")
            names.add(name)
            fields.append(("file", (name, stack.enter_context(path.open("rb")),
                                    "application/octet-stream")))

        body = MultipartEncoder(fields)
        reply = requests.post(server + "/upload", data=body, allow_redirects=False,
                              headers={"Content-Type": body.content_type})
        location = urlsplit(reply.headers.get("Location", ""))
        match = re.fullmatch(r".*/upload/([A-Za-z0-9_-]+)", location.path)
        if reply.status_code != 302 or not match:
            raise ValueError(f"expected a MicroBin paste redirect (HTTP {reply.status_code})")
        slug = match[1]
        link = server + "/upload/" + slug
        if names:
            # Servers with file uploads disabled still create the text paste.
            page = requests.get(link, allow_redirects=False)
            if page.status_code != 200 or f"/file/{slug}" not in page.text:
                raise ValueError(f"could not confirm attachments on paste {link}")
        return link


def run(args, parser):
    try:
        opening = args.action == "open"
        url = urlsplit(args.link if opening else args.server)
        if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
                or url.query or url.fragment):
            raise ValueError("expected an HTTP(S) MicroBin URL")
        if opening:
            if not re.fullmatch(r".*/(?:upload|p)/[A-Za-z0-9_-]+", url.path):
                raise ValueError("expected a MicroBin paste link")
            if not webbrowser.open(args.link):
                raise ValueError("could not open a web browser")
        else:
            if not args.text and not args.paths:
                parser.error("supply --text or at least one attachment")
            print(send(args.server.rstrip("/"), args.text, args.paths))
    except ImportError:
        parser.exit(1, "microbin: install requests and requests-toolbelt to send\n")
    except (OSError, ValueError, webbrowser.Error) as error:
        parser.exit(1, f"microbin: {error}\n")
