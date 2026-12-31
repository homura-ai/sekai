"""Transfer files using a qrcp QR image or its decoded URL."""

from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlsplit


def endpoint(code, action):
    if not code.startswith(("http://", "https://")):
        import zxingcpp
        from PIL import Image

        with Image.open(code) as image:
            results = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.QRCode)
        if len(results) != 1:
            raise ValueError("expected exactly one QR code in the image")
        code = results[0].text

    url = urlsplit(code)
    route = "/send/" if action == "download" else "/receive/"
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or not url.path.startswith(route) or not url.path[len(route):]
            or any(c in (".", "..") for c in url.path.split("/"))):
        raise ValueError(f"expected a qrcp {route} link")
    return code


def download(session, url, destination):
    # Reserve the output before consuming a one-shot link.
    output = destination.open("xb")
    try:
        # Only Mozilla-prefixed clients trigger qrcp’s one-shot shutdown.
        headers = {"Accept-Encoding": "identity", "User-Agent": "Mozilla/5.0 (Sekai)"}
        with output, session.get(url, stream=True, allow_redirects=False, headers=headers) as response:
            disposition = response.headers.get("Content-Disposition", "").split(";")[0]
            if response.status_code != 200 or disposition.lower() != "attachment":
                raise ValueError(f"expected a qrcp attachment (HTTP {response.status_code})")
            for chunk in response.iter_content(128 * 1024):
                output.write(chunk)
            if output.tell() != int(response.headers.get("Content-Length", -1)):
                raise ValueError("incomplete qrcp download")
    except BaseException:
        destination.unlink()
        raise


def upload(session, url, paths):
    from requests_toolbelt.multipart.encoder import MultipartEncoder

    with ExitStack() as stack:
        fields = []
        for path in paths:
            if not path.is_file():
                raise ValueError(f"expected a regular file: {path}")
            file = stack.enter_context(path.open("rb"))
            name = path.name.replace("\\", "\\\\")
            fields.append(("files", (name, file, "application/octet-stream")))
        body = MultipartEncoder(fields)
        with session.post(url, data=body, allow_redirects=False,
                          headers={"Content-Type": body.content_type}) as response:
            # qrcp also returns 200 for some disk errors.
            if (response.status_code != 200 or b"Successfully transferred to:<br/> <b>"
                    not in response.content or b"<b></b>" in response.content):
                raise ValueError(f"qrcp did not confirm the upload (HTTP {response.status_code})")


def run(args, parser):
    try:
        import requests
        url = endpoint(args.code, args.action)
        with requests.Session() as session:
            session.trust_env = False
            if args.action == "download":
                download(session, url, Path(args.out))
            else:
                upload(session, url, map(Path, args.paths))
    except ImportError:
        parser.exit(1, "Install requests, requests-toolbelt, Pillow and zxing-cpp for qrcp.\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"qrcp: {error}\n")
