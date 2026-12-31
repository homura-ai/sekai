"""Client for OnionShare share and receive pages."""

import re
from contextlib import ExitStack
from pathlib import Path


def download(session, site, destination):
    # Reserve the name before requesting a potentially single-use download.
    output = destination.open("xb")
    try:
        with output, session.get(site + "/download", stream=True, allow_redirects=False,
                                 headers={"Accept-Encoding": "identity"}) as response:
            disposition = response.headers.get("Content-Disposition", "").split(";")[0]
            if response.status_code != 200 or disposition.strip().lower() != "attachment":
                raise ValueError(f"expected an OnionShare attachment (HTTP {response.status_code})")
            size = int(response.headers.get("Content-Length", -1))

            for chunk in response.iter_content(128 * 1024):
                output.write(chunk)
            if output.tell() != size:
                raise ValueError("incomplete OnionShare download")
    except BaseException:
        destination.unlink()
        raise


def upload(session, site, paths):
    from requests_toolbelt.multipart.encoder import MultipartEncoder

    with ExitStack() as stack:
        fields = []
        for path in paths:
            if not path.is_file() or not path.name.strip():
                raise ValueError(f"expected a named regular file: {path}")
            file = stack.enter_context(path.open("rb"))
            # A trailing backslash would escape the multipart closing quote.
            name = path.name.replace("\\", "\\\\")
            fields.append(("file[]", (name, file, "application/octet-stream")))
        body = MultipartEncoder(fields)
        with session.post(site + "/upload-ajax", data=body, allow_redirects=False,
                          headers={"Content-Type": body.content_type}) as response:
            if response.status_code != 200:
                raise ValueError(f"upload failed (HTTP {response.status_code})")
            result = response.json()
            if not isinstance(result, dict) or result.get("error_flashes"):
                raise ValueError("OnionShare rejected the upload")
            # On timer expiry OnionShare returns the thank-you page instead.
            if result.get("new_body"):
                return
            messages = result.get("info_flashes")
            if not isinstance(messages, list) or not any(
                isinstance(msg, str) and msg.startswith("Uploaded ")
                and msg.count(", ") + 1 == len(fields) for msg in messages
            ):
                raise ValueError("OnionShare did not confirm every file")


def run(args, parser):
    suffix = r"(?:/download)?" if args.action == "download" else ""
    match = re.fullmatch(r"(http://[a-z2-7]{56}\.onion)" + suffix + "/?", args.url)
    if not match:
        parser.error("expected an http://…onion/ OnionShare link")
    if not 1 <= args.socks_port <= 65535:
        parser.error("invalid Tor SOCKS port")

    try:
        import requests
        with requests.Session() as session:
            # Ignore ambient proxies and netrc. Only Tor resolves the onion name.
            session.trust_env = False
            session.proxies = {"http": f"socks5h://127.0.0.1:{args.socks_port}"}
            if args.action == "download":
                download(session, match[1], Path(args.out))
            else:
                upload(session, match[1], map(Path, args.paths))
    except ImportError:
        parser.exit(1, "Install requests[socks] and requests-toolbelt for OnionShare.\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"OnionShare: {error}\n")
