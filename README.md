# sekai

sekai is a command-line file transfer app. Install Python 3.7 or newer and
run from this checkout with the CLI for your chosen integration on PATH.

## Akesi

The Akesi integration runs the
standalone [Akesi CLI](https://github.com/homura-ai/akesi/releases) for
transfers with Akesi and stock [croc](https://github.com/schollz/croc) peers.

```sh
./sekai akesi send photo.jpg "trip notes"
./sekai akesi send --croc photo.jpg
./sekai akesi receive --out Downloads
```

Share the displayed code privately with the recipient. Use `--croc` for a
croc-only send. To receive from either client, enter the sender's code at
the prompt and confirm the transfer. The destination defaults to the current
directory. For a private relay, put `--relay host:port` between `akesi` and
`send` or `receive` and configure the peer to use the same relay.

## LocalSend

Put [lsq 0.1.0](https://github.com/AlexDevFlow/lsq/releases/tag/v0.1.0)
on PATH. Start the receiver on one device, then discover it and send from
another device on the same network.

```sh
./sekai localsend receive --out Downloads
```

```sh
./sekai localsend discover
./sekai localsend send --to "Blue Fox" photo.jpg "trip notes"
```

Use the receiver's alias or an IP address with an optional port. Each
command uses a temporary identity. The receiver prompts before accepting
transfers and saves to the current directory by default. Stop it with
Ctrl+C. Use `--yes` only on a trusted network to accept all incoming files.

## Taildrop

Install [Tailscale](https://tailscale.com/taildrop), enable Taildrop on
your tailnet and sign in to both devices with the same user account.
Use a device name or Tailscale IP from discovery.

```sh
./sekai taildrop discover
./sekai taildrop send --to laptop photo.jpg "trip notes.txt"
./sekai taildrop receive --out Downloads
```

On Linux, receive moves pending files from the Taildrop inbox to an existing
directory (default current directory). Add `--wait` to wait if the inbox
is empty. Name conflicts stay in the inbox. To select a specific daemon,
put `--socket PATH` between `taildrop` and the action.

## Quick Share

On Linux, put the `quickshare` binary from
[amitpadhan525/quickshare-cli v2.0.1](https://github.com/amitpadhan525/quickshare-cli/releases/tag/v2.0.1)
on PATH. Connect both devices to the same Wi-Fi network with multicast DNS
enabled. To send from Android, start the receiver, select files on the phone,
then choose **Share → Quick Share → Sekai**. Compare the PINs before accepting.

```sh
./sekai quickshare receive --name Sekai --out Downloads
```

The destination defaults to the current directory. Stop with Ctrl+C.
Sekai ignores saved client settings. Use `--yes` only if you trust all nearby
devices, including Bluetooth senders outside your Wi-Fi network. This option
accepts every incoming transfer automatically.

To send to Android, open Quick Share on the phone and make it visible to
everyone temporarily. Use the discovered name or endpoint ID and accept
on the phone.

```sh
./sekai quickshare discover
./sekai quickshare send --to "Pixel 8" photo.jpg "trip notes.txt"
```

## Magic Wormhole

Install the [original Magic Wormhole CLI](https://github.com/magic-wormhole/magic-wormhole)
with `wormhole` on PATH. Send one file or folder and share the displayed
one-time code privately with the recipient. Leave the sender running.

```sh
./sekai wormhole send "trip notes"
./sekai wormhole receive --out Downloads
```

Enter the code at the prompt or pass it after `receive`. Confirm the
offer, or use `--yes` to accept automatically. The destination must exist
and defaults to the current directory. Wormhole refuses a transfer
if the destination name already exists.

## Sendme

Put [Sendme v0.37.3](https://github.com/n0-computer/sendme/releases/tag/v0.37.3)
on PATH. Share one file or folder and leave the sender running.

```sh
./sekai sendme send "trip notes"
```

Privately share the `blob…` ticket from the printed `sendme receive`
command. Anyone with the ticket can download while the sender is running.
Stop sharing with Ctrl+C. The recipient can use that command directly or
pass the ticket to Sekai.

```sh
./sekai sendme receive --out Downloads "$ticket"
```

Receiving starts immediately in the specified existing directory or the
current directory by default. For direct connections only, put `--no-relay`
between `sendme` and the action on both devices.

## Interoperability tests

With Sendme and GNU `timeout` on PATH, run `bash tests/sendme.sh`. It
compares a folder and a file transferred in opposite directions with the
stock client, with relays disabled.

With `magic-wormhole` and `magic-wormhole-mailbox-server` installed in the
same environment and GNU `timeout` on PATH, run `bash tests/wormhole.sh`.
It runs a local mailbox on port 29400, compares transfers in both directions
with the original CLI and checks that a name collision leaves the file intact.

For a manual check, send a file from Warp to Sekai. Then send a file from
Sekai to each of Wormhole File Transfer and Wormhole William on Android.
Enter each fresh code on the receiver and compare the downloaded files
with the originals.

With the Quick Share binary above on PATH, run `bash tests/quickshare.sh`
on Linux with unprivileged user and network namespaces, util-linux, iproute2
and GNU coreutils. It discovers a standalone Quick Share client and compares
files transferred in both directions across an isolated virtual network.

Run `bash tests/taildrop.sh` on Linux with Tailscale, Go 1.27.1 or newer,
`ip`, GNU `timeout` and unprivileged user and network namespaces. It builds
Tailscale’s test control server and compares files exchanged in both
directions with the stock CLI on an isolated two-device tailnet.

With `lsq` and [ZapSend 0.1.0](https://github.com/Urdemonlord/zapsend/releases/tag/v0.1.0)
on PATH, run `bash tests/localsend.sh` on Linux with unprivileged user and
network namespaces, `ip` and GNU `timeout`. It discovers ZapSend on an
isolated network and compares files transferred in both directions.

With both `akesi` and upstream `croc` on PATH, run `bash tests/akesi.sh` on
Linux. It starts a loopback relay on ports 29109–29113, transfers a folder
in both directions with each peer, and compares the received contents.

See the [integration checklist](TODO.md) for planned support.

## Snapdrop

Use a trusted [Snapdrop](https://github.com/RobinLinus/snapdrop) site on
both devices. Sekai runs the site's JavaScript in a fresh headless Chromium
session. Install Playwright in the Python environment that runs Sekai.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
site=https://snapdrop.example.org/
./sekai snapdrop --server "$site" discover
./sekai snapdrop --server "$site" send --to "Blue Fox" photo.jpg notes.txt
./sekai snapdrop --server "$site" receive --out Downloads
```

Replace the example URL with your site's address. Keep the browser tab open
on the same network. Use the peer ID from discovery if names overlap.
Snapdrop cannot transfer empty files. A completed send means the browser
received the file. Its user still chooses whether to save it.

For incoming files, select the name printed by Sekai in the other browser.
Sekai prompts before saving each file in the existing output directory
(default current directory) and skips existing names. Use `--yes` to save
automatically on a trusted network. Stop listening with Ctrl+C.

To test both directions, run `python3 tests/snapdrop.py "$site"` against a
dedicated Snapdrop deployment. The test uses the stock browser interface.

## ShareDrop Classic

Use a trusted [ShareDrop Classic](https://github.com/ShareDropio/sharedrop)
deployment. The site runs in a fresh headless browser and has access to
any file you select. Install Playwright in the Python environment that
runs Sekai and install its Chromium browser.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
room=https://drop.example.org/rooms/your-room
./sekai sharedrop --room "$room" discover
./sekai sharedrop --room "$room" send --to "Diligent Piglet" photo.jpg
./sekai sharedrop --room "$room" receive --out Downloads
```

Keep the other browser open in the same room. Use the full invitation URL
or the site's root URL for its local room. Discovery waits for a peer and
prints labels and IDs. Use an ID if labels collide. Each command joins
with a new identity. Send one nonempty file at a time. To receive, select
the printed label in the other browser and confirm the offer in Sekai.
Use `--yes` to accept the first offer automatically. The destination
defaults to the current directory. Existing files are never overwritten.

To test both directions with a separate Chromium peer, run
`python3 tests/sharedrop.py "$room"` in a fresh private invitation room.

## Portal

Put [Portal v1.2.3](https://github.com/SpatiumPortae/portal/releases/tag/v1.2.3)
on PATH. Share the printed code privately and leave the sender running.
Either peer can use the stock Portal CLI.

```sh
./sekai portal send photo.jpg "trip notes"
./sekai portal receive --out Downloads 1-void-proton-constellation
```

Replace the example code with the sender's code. Receive saves to the
current directory or an existing `--out` directory. Enter `n` at an
overwrite prompt to keep the existing file.

For a private relay, put `--relay host:port` between `portal` and the
action and use the same relay on both peers. To test both directions,
run `portal serve --port 8080` in one terminal and
`tests/portal.sh 127.0.0.1:8080` in another.

## AirDrop via OpenDrop

Install [OpenDrop](https://github.com/seemoo-lab/opendrop) with OpenSSL and
libarchive available. For the tested CLI, run this in an activated Python
3.11 virtual environment and leave it on PATH.

```sh
python -m pip install 'setuptools<81' 'libarchive-c==2.9' 'zeroconf==0.38.7' 'Pillow==9.5.0' \
  git+https://github.com/seemoo-lab/opendrop.git@11fe7ba7861093b302bc0637e8cb10adf2d29337
```

For Apple peers, use an AWDL-capable Mac or compatible Linux hardware
running [OWL](https://github.com/seemoo-lab/owl). Make the recipient
visible to everyone. Run discovery, press Ctrl+C to save the list, then
send one file using the displayed index, ID or name. Check the upload
message because OpenDrop can exit with status zero after a failed send.

```sh
./sekai airdrop discover
./sekai airdrop send --to 0 "trip notes.txt"
```

**Use an isolated, trusted network.** OpenDrop does not authenticate peers.
Its receiver listens on all interfaces and automatically extracts uploads
into the current directory or an existing directory you choose. Use an
empty directory and stop the receiver with Ctrl+C.

```sh
./sekai airdrop receive --yes --out Downloads
```

For OpenDrop peers on a link with IPv6 multicast, put `--interface NAME`
between `airdrop` and the action on each device. The default is `awdl0`.
On Linux, `bash tests/airdrop.sh` tests discovery and byte-for-byte transfers
in both directions with stock OpenDrop on an isolated virtual link.

## PairDrop

Open a trusted [PairDrop](https://github.com/schlagmichdoch/PairDrop)
site in the other browser, create a temporary room and copy its invitation
URL. Keep that tab open. Sekai runs the site's JavaScript in a fresh
Chromium session with access to the files you select.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
room='https://pairdrop.net/?room_id=abcde'
./sekai pairdrop --room "$room" discover
./sekai pairdrop --room "$room" send --to "$peer_id" photo.jpg notes.txt
./sekai pairdrop --room "$room" receive --out Downloads
```

Replace the example URL with the invitation and set `peer_id` to the ID
printed beside the intended browser's name. Accept the offer in that
browser. A successful send confirms receipt in the browser.

To receive, select the name Sekai prints and confirm the offer in the
terminal. Use `--yes` only if you trust everyone in the room. Sekai accepts
one batch of nonempty files into an existing directory (default current
directory) and refuses existing names. Local-network discovery is disabled.

Run `python3 tests/pairdrop.py http://localhost:29681/` with a dedicated
PairDrop site at that address. The test creates a room and compares files
in both directions with the stock browser client.

## Warpinator

Install the native [Linux Mint Warpinator](https://github.com/linuxmint/warpinator)
client (tested with 2.0.10) and PyGObject with Gio. Use the same group code
on both devices on the local network. Run this on either device to open the
desktop client and leave it running.

```sh
./sekai warpinator receive
```

Accept incoming offers in Warpinator. Its Preferences control whether to
ask for approval and where files are saved. Quit Warpinator to stop receiving.

From another terminal in the same desktop session, list online peers and
use the ID in the first column to send files.

```sh
./sekai warpinator discover
./sekai warpinator send --to PEER_ID photo.jpg "trip notes.txt"
```

Send files with distinct names in each batch. The command returns when it
submits the request. Check progress and completion in Warpinator.

Run `bash tests/warpinator.sh` with GTK 3’s `broadwayd`, D-Bus, iproute2,
util-linux and unprivileged user and network namespaces to compare files
transferred both ways between two isolated clients.

## KDE Connect

On Linux, install [KDE Connect](https://userbase.kde.org/KDEConnect)
(tested with 26.12) and PyGObject with Gio. Pair the devices in KDE Connect
and enable the Share plugin on both. Run Sekai in your desktop session.
Use the device ID from the first column of discovery.

```sh
./sekai kdeconnect discover
./sekai kdeconnect send --to DEVICE_ID photo.jpg "trip notes.txt"
./sekai kdeconnect receive
```

Discovery lists paired, reachable devices. Sending queues files with the
desktop daemon. Keep the files available until the transfer finishes.
KDE Connect automatically accepts files from paired devices into its
configured folder (usually Downloads). The receive command prints the
sender ID and local file URL as each file arrives. Ctrl+C stops reporting.
To stop accepting files, disable the Share plugin for that device.

## LANDrop

Put the matching [OpenLandrop-Cli v1.0.2 release](https://github.com/M0rt1s0114/OpenLandrop-Cli/releases/tag/v1.0.2)
on PATH as `landrop-cli`. Open LANDrop v2 on the other device on the same LAN.

```sh
./sekai landrop discover
./sekai landrop send --to "My phone" photo.jpg "trip notes"
./sekai landrop receive --name Sekai --out Downloads
```

Folder sends reject nested symbolic links. Send to one device by name,
public key or `host:port`. If multicast discovery
is blocked or the name contains a comma, use the address and listening port.
To send from the phone, select files and tap the receiver's icon.

Compare the six-digit codes before accepting. Sekai uses the CLI's saved
identity and trust list. Trusted senders are accepted automatically. Others
require confirmation in a terminal unless you use `--yes`, which accepts
everyone. Receive saves in the current directory by default. Stop with Ctrl+C.

## OnionShare

Install `python3 -m pip install 'requests[socks]' requests-toolbelt` in
your Python environment and start Tor with a local SOCKS listener. Use
the full HTTP onion address from an [OnionShare](https://onionshare.org/)
share or receive page. For a private link, configure the sender’s client
authorization key in the Tor instance that owns the SOCKS port first.

```sh
./sekai onionshare download "$SHARE_URL" --out shared.zip
./sekai onionshare upload "$RECEIVE_URL" photo.jpg "trip notes.txt"
```

Choose a new output filename. A single shared file keeps its original
contents, while folders and multiple files arrive as one ZIP. Downloads
may consume a single-use link. To use a different local Tor port, put
`--socks-port 9150` between `onionshare` and the action (default 9050).

## Send

Install [ffsend 0.2.77](https://github.com/timvisee/ffsend/releases/tag/v0.2.77)
on PATH and use the base URL of your [Send](https://github.com/timvisee/send)
instance.

```sh
./sekai send upload --host https://send.example.org photo.jpg
./sekai send download --out saved.jpg 'https://send.example.org/download/ID/#KEY'
```

Share the entire printed link privately. The part after `#` contains the
decryption key. Either endpoint can use stock ffsend. Choose a new filename
for `--out`. To test both directions, run `tests/send.sh https://send.example.org`.

## qrcp

Install `python3 -m pip install requests requests-toolbelt Pillow zxing-cpp`
in Sekai’s Python environment. On another device on the same trusted Wi-Fi
network, run [qrcp 0.12.0](https://github.com/claudiodangelis/qrcp/releases/tag/v0.12.0).
Save a photo or screenshot of its QR code on the Sekai device, or pass
the printed URL in place of the image.

```sh
# Peer runs qrcp send photo.jpg
./sekai qrcp download send.png --out photo.jpg

# Peer runs qrcp receive
./sekai qrcp upload receive.png photo.jpg "trip notes.txt"
```

Choose a new output filename. Multiple files or directories arrive as a
single ZIP. Only scan codes from a trusted peer. The code determines where
uploads go, and qrcp uses unencrypted HTTP by default.

## FilePizza

Put the [FilePizza v2.0.2 CLI](https://github.com/kern/filepizza/releases/tag/v2.0.2)
on PATH. Ask the sender to keep their browser tab open and use the short or
long download link they share.

```sh
./sekai filepizza receive https://file.pizza/download/abcd1234 --out Downloads
```

The CLI receives all offered files over WebRTC into the current directory
or the directory given with `--out`. It refuses to overwrite existing files.
For a protected transfer, set `FILEPIZZA_PASSWORD` for this command.

## copyparty

Install [copyparty](https://github.com/9001/copyparty) (tested with
`pip install copyparty==1.20.29`) and put its `u2c` client on PATH.
Use a folder URL with read and write access. For password-protected
folders, set `U2C_PW` in the environment.

```sh
./sekai copyparty upload https://files.example.org/inbox/ "trip video.mp4"
```

After an interruption, repeat the command with the unchanged file.
While the server retains the partial upload, u2c sends only missing chunks.
Sekai downloads the completed file once and compares it byte for byte
before printing its verified URL. A failed check leaves the upload on
the server.

## Syncthing

Run [Syncthing](https://syncthing.net/) locally on both devices and pair
them first. Set `SYNCTHING_API_KEY` in the environment to the sender's
GUI API key (Settings → General). Use the receiver's full device ID.

```sh
./sekai syncthing offer --to "$DEVICE_ID" "trip notes"
```

Sekai talks to the local HTTP GUI at 127.0.0.1 on port 8384. For another
port, put `--port PORT` before `offer`. Accept the offer on the receiver,
choose a destination and wait for Syncthing to report **Up to Date**.
The command confirms the local offer only.

The folder stays shared. Local edits and deletions propagate to the receiver.
Sekai reuses an active send-only folder with an absolute path and preserves
its other recipients.
For a folder in another mode, manage sharing in Syncthing directly. To stop
sharing, uncheck the device under Edit Folder → Sharing.

Run `python3 tests/syncthing.py` with Syncthing v2 on PATH to verify an
offer and file updates between two temporary local instances.

## WebTorrent

Install Node.js 22 and the browser client from this checkout.

```sh
npm install --no-save --ignore-scripts playwright@1.66.1 webtorrent@3.0.21 bittorrent-tracker@11.2.3
npx playwright install chromium --only-shell
./sekai webtorrent seed photo.jpg
./sekai webtorrent receive 'magnet:?xt=urn:btih:…&tr=…' --out received.jpg
```

Leave the seeder running until the recipient finishes, then press Ctrl+C.
Share the entire printed magnet and quote it in the shell. Use a nonempty
file and a new output path. Both peers need WebRTC and a common WebSocket
tracker. Use only trusted links, which can direct Chromium to local trackers.
Seeding uses public trackers by default. To choose your own, add
`--tracker wss://tracker.example.org` to `seed`. Anyone with the magnet can
download the file. Receiving also shares pieces and buffers the file in memory.

Run `node --test tests/webtorrent.mjs` for a two-way browser transfer
against upstream WebTorrent with a loopback tracker.

## Piping Server

Use the same [Piping Server](https://github.com/nwtgck/piping-server) URL
on both devices. Either side can start first. To send from sekai, run the
first command on the sender and the second on the receiver.

```sh
./sekai piping send https://relay.example/random-path photo.jpg
curl -f https://relay.example/random-path -o copy.jpg
```

To receive in sekai, choose a new output filename. Existing files are
left untouched.

```sh
./sekai piping receive https://relay.example/another-path --out copy.jpg
curl -fT photo.jpg https://relay.example/another-path
```

Replace the example URLs with a trusted server and a fresh, unpredictable
path for each transfer. Share the URL privately. Anyone with the URL can
join first, and the relay can read the file even over HTTPS.

## Nextcloud

Use the installation URL (including any subdirectory) and a relative file
path inside an existing folder. Use HTTPS except for local testing. For
account transfers, set `NEXTCLOUD_PASSWORD` to an app password and use
the user ID from your WebDAV URL.

```sh
./sekai nextcloud https://cloud.example.org --user alice upload photo.jpg "Trips/photo.jpg"
./sekai nextcloud https://cloud.example.org --user alice download "Trips/photo.jpg" --out copy.jpg
```

For [public shares](https://docs.nextcloud.com/server/latest/developer_manual/client_apis/WebDAV/basic.html#public-shares)
on Nextcloud 29 or later, use the token after `/s/` in the link. Set
`NEXTCLOUD_SHARE_PASSWORD` only for password-protected links. Paths start
at the shared folder. For a single shared file, download `.` instead.

```sh
./sekai nextcloud https://cloud.example.org --share TOKEN upload photo.jpg photo.jpg
./sekai nextcloud https://cloud.example.org --share TOKEN download photo.jpg --out copy.jpg
```

Choose a new filename on either end. Uploads need create permission and
work with file drops. Downloads need read permission.

## Dufs

Use the folder URL of a [Dufs](https://github.com/sigoden/dufs) share.
Listing uses WebDAV PROPFIND and marks directories with a trailing slash.
Give remote paths relative to the share, with spaces and other characters
as they appear in the listing.

```sh
./sekai dufs http://localhost:5000/ list
./sekai dufs http://localhost:5000/ list "trip notes"
./sekai dufs http://localhost:5000/ upload map.png "trip notes/map.png"
./sekai dufs http://localhost:5000/ download "trip notes/map.png" --out copy.png
```

For a protected share, set `DUFS_PASSWORD` and insert `--user alice` before
the action. Use HTTPS for passwords outside localhost. Uploads require
write access and `--allow-upload` on the server. Sekai sends HTTP PUT with
`If-None-Match: *` to request creation only (verified with Dufs 0.49.0).
Downloads use HTTP GET and require a new local filename.

## PsiTransfer

Use a [PsiTransfer](https://github.com/psi-4ward/psitransfer) server that
allows uploads and downloads without a password. No extra CLI is required.

```sh
./sekai psitransfer send --server https://files.example.org photo.jpg "trip notes.txt"
./sekai psitransfer receive https://files.example.org/SHARE_ID --out Downloads
```

Send prints one private link for the whole group using the server’s default
retention. Anyone with the link can download the files in a browser or with
`receive`. Use distinct filenames. Receive saves to an existing directory
(default current directory) and refuses to overwrite files. If a download fails,
files already saved remain in that directory.

## Gokapi

Install [gokapi-cli 1.1.3](https://github.com/Forceu/Gokapi/releases/tag/v2.2.4)
on PATH. Log in once with your Gokapi server URL and an API key with upload
permission. Keep the login file private.

```sh
gokapi-cli login -c "$HOME/gokapi-cli.json"
./sekai gokapi upload --config "$HOME/gokapi-cli.json" --days 3 --downloads 1 photo.jpg
```

Share the printed **File Download URL** privately. The recipient opens it
in a browser. Links expire after one day by default. With `--downloads`,
the link expires as soon as either limit is reached. The example permits
one download within three days.

## tus

Use a [tus 1.0](https://tus.io/protocols/resumable-upload) creation endpoint
that returns a same-origin upload URL. No extra client is required.

```sh
./sekai tus send https://uploads.example.org/files/ video.mp4
./sekai tus resume https://uploads.example.org/files/abc123 video.mp4
```

Save the private URL printed by `send` before the first chunk. After an
interruption, use that URL with `resume` and the same unchanged file.
Sekai checks the upload length, seeks to the server’s offset and confirms
the final offset with HEAD. Those checks cannot detect a different file
of the same length. Start a new upload with `send` if the file changed.

## MicroBin

Install `python3 -m pip install requests requests-toolbelt` to send to a
[MicroBin 2.2.0](https://github.com/szabodanika/microbin/releases/tag/v2.2.0)
server that accepts anonymous uploads.

```sh
./sekai microbin send --server https://bin.example.org --text "Meet at noon"
./sekai microbin send --server https://bin.example.org --text "Trip photos" lake.jpg hill.jpg
./sekai microbin send --server https://bin.example.org notes.txt
./sekai microbin open https://bin.example.org/upload/whale-camel-lion
```

Send prints one **public, unencrypted** paste link using the server’s
default expiry. Use distinct filenames even after spaces and other unsafe
characters become underscores. Open launches the link in your default
browser to read the text and download attachments.

## SFTP

Install [Paramiko](https://www.paramiko.org/) with `python3 -m pip install paramiko`
in the Python environment that runs Sekai. Obtain the server's OpenSSH host
public key from its administrator over a trusted channel. Add it to
`~/.ssh/known_hosts` using the hostname (or `[hostname]:port` for a nonstandard
port). Sekai rejects unknown or mismatched keys. If your file contains
OpenSSH markers such as `@revoked` or `@cert-authority`, use `--known-hosts`
with a dedicated file containing the server’s verified, current public key.

```sh
./sekai sftp files.example.org --user alice upload photo.jpg "trip photos/photo.jpg"
./sekai sftp files.example.org --user alice download "trip photos/photo.jpg" --out copy.jpg
```

Use `--port`, `--known-hosts FILE` or `--identity FILE` before the action to
select a different port, trusted key file or private key. By default Sekai uses
your local username, port 22 and SSH agent or standard private keys. Load
passphrase-protected keys into your agent. SSH config aliases aren't read.

Each transfer creates one new file in an existing directory. Relative remote
paths start in the server's login directory. An interrupted upload may leave
a partial file on the server.

## BitTorrent

Install the [libtorrent 2 Python bindings](https://libtorrent.org/python_binding.html)
(`python3 -m pip install libtorrent`). Use a tracker both peers can reach.

```sh
./sekai bittorrent seed photo.jpg --tracker https://tracker.example/announce --torrent photo.torrent
./sekai bittorrent download photo.torrent --out received.jpg
```

Wait for “Seeding”, then send the new `.torrent` file to the other peer.
Open it in a native client such as aria2 or run the download command there.
Keep the source unchanged until you stop seeding with Ctrl+C. At least one
peer must accept incoming connections. Sekai disables automatic port mapping.

Use trusted, tracker-backed single-file torrents with v1 hashes. Sekai
creates private torrents, uses tracker discovery, and uploads pieces while
downloading. It checks every SHA-1 piece hash before linking the verified
file into place. Both output paths must be new. Downloads require a
filesystem with hard link support.

## Bluetooth OBEX

On Linux, install BlueZ with [obexd](https://bluez.readthedocs.io/en/latest/obex-api/),
dbus-python and PyGObject. Run sekai in your desktop D-Bus session. Pair the
devices in Bluetooth settings and look up the other device’s Bluetooth address
with `bluetoothctl devices Paired`. Both devices must support Object Push.

```sh
./sekai obex send --to 12:34:56:78:9A:BC photo.jpg
./sekai obex receive --from 12:34:56:78:9A:BC --out Downloads/photo.jpg
```

Sending discovers the service automatically. Use `--channel N` if you know the
peer’s RFCOMM channel. Approve the transfer on the receiving device if prompted.

Start `receive` before sending from the other device. It automatically accepts
one push from the specified address, ignores the proposed filename and exits.
Use Ctrl+C to stop waiting. Use a new path in an existing directory. If saving
a completed transfer fails, sekai prints its recovery path in the obexd cache.
Only one OBEX agent can register at a time. If registration fails because an
agent already exists, quit the desktop Bluetooth file receiver first.

Run `python3 tests/obex.py` with a C compiler and `dbus-run-session`. Set
`OBEXD` if the daemon is outside `/usr/libexec/bluetooth/obexd`. The test uses
the BlueZ Object Push client and server on a private bus with a socket pair
standing in for RFCOMM. Pairing and service discovery require Bluetooth hardware.

## SMB

Install Samba’s [smbclient](https://www.samba.org/samba/docs/current/man-html/smbclient.1.html)
on PATH to browse Samba and Windows file servers. Use a private smbclient
authentication file with `username = alice`, `password = ...` and optionally
`domain = EXAMPLE` on separate lines. Restrict it to your account (mode 600).

```sh
./sekai smb files.example.org --auth-file ~/.smbcredentials shares
./sekai smb files.example.org --auth-file ~/.smbcredentials list Photos
./sekai smb files.example.org --auth-file ~/.smbcredentials list Photos "summer trip"
./sekai smb files.example.org --auth-file ~/.smbcredentials upload Photos photo.jpg "summer trip/photo.jpg"
./sekai smb files.example.org --auth-file ~/.smbcredentials download Photos "summer trip/photo.jpg" --out copy.jpg
```

Use `--guest` instead of `--auth-file FILE` for guest shares. Set `--port`
before the action for servers outside port 445. Paths within the share use
slashes or backslashes. Wildcards, double quotes, colons, semicolons and
parent directory components are unsupported. Both destinations must be new.
Uploads need permission to create and rename files in the target directory.
An interrupted upload can leave a temporary `.sekai-*` file there.

## IPFS

Install [Kubo](https://docs.ipfs.tech/install/command-line/) on both devices.
Run `ipfs init` once for each new repository and keep `ipfs daemon` running
on each device. Use the same `IPFS_PATH` as the local daemon.

```sh
./sekai ipfs send photo.jpg
./sekai ipfs receive CID --out copy.jpg
```

Send adds and pins one file. On the second node, replace `CID` with the
printed content identifier and choose a new output filename. Keep the sender
online until the download finishes. If discovery fails, run
`ipfs swarm connect ADDRESS` on the receiver using a reachable address
ending in the peer ID from the sender’s `ipfs id`.

Anyone who has the CID and can reach a provider can read the file. Encrypt
private files before sending. Use `ipfs pin rm CID` to release the sender’s
pin. Other nodes may retain copies.

Run `tests/ipfs.sh` with Kubo on PATH to check both directions against the
stock CLI using two temporary loopback nodes. Tested with Kubo 0.43.2.

## Google Drive

Install Google's Python client with `python -m pip install google-api-python-client`.
Enable the Drive API in your Google Cloud project and configure
[Application Default Credentials](https://cloud.google.com/docs/authentication/provide-credentials-adc)
with the Drive scope (`https://www.googleapis.com/auth/drive`). For user
credentials, grant that scope during authorization. The account needs write
access to the destination folder and read access to files you download.

```sh
./sekai drive send --folder FOLDER_ID photo.jpg
./sekai drive receive FILE_ID --out saved.jpg
```

Use the ID after `/folders/` in the folder URL or `root` for My Drive.
Sending creates a new file even if the name already exists and prints its ID.
Receive takes that ID and writes a new local file. Google Docs, Sheets and
Slides require export and cannot be downloaded as binary files this way.

Run `python tests/drive.py` to exercise both commands with Google's client
against a local Drive v3 HTTP fixture. This test uses no account.

## iCloud Drive

Install Werkzeug with `python3 -m pip install Werkzeug`. On a trusted
network, substitute the Sekai computer’s LAN IPv4 address below. Open the
printed URL in Safari on the Apple device. Anyone with the URL can use
the transfer over unencrypted HTTP until you press Ctrl+C.

```sh
./sekai icloud --bind 192.168.1.10 send photo.jpg
./sekai icloud --bind 192.168.1.10 receive --out report.pdf
```

For `send`, download the file. If [Safari downloads](https://support.apple.com/en-us/102440)
go to local storage, move the file to iCloud Drive in Files or use
Share → Save to Files and choose iCloud Drive. For `receive`, tap Choose
File, browse to iCloud Drive, select the file and tap Send to Sekai.
Sekai saves to a new file in an existing directory. Wait for the save
confirmation or the download to finish before pressing Ctrl+C. Apple
handles sign-in and syncing on the device.

## Box

Install the official Python SDK with `python -m pip install 'boxsdk>=10.22,<11'`.
Each collaborator sets `BOX_ACCESS_TOKEN` to their own Box access token.
Use a folder shared with both accounts. The sender needs upload permission
and the recipient needs download permission.

```sh
./sekai box send --folder 123456 photo.jpg
./sekai box receive 789012 --out saved.jpg
```

Use the number after `/folder/` in the Box folder URL. Send creates a file
under its local name and prints the file ID to give the recipient. Receive
requires a new local filename. A Viewer can download the file but cannot
upload to the folder. Send uses [direct uploads](https://developer.box.com/guides/uploads/direct/).
For files over 50 MB, Box recommends a client with chunked uploads.

Run `python tests/box.py` to test the SDK against a local Box API fixture
with editor and viewer permissions. The test needs no account.

## Matrix

Install [matrix-commander](https://github.com/8go/matrix-commander) and
`matrix-nio[e2e]` in the Python environment running Sekai (tested with
8.0.6 and 0.26.0). Use a dedicated device for an account already in the
room. Log in once and keep its credentials and encryption store together.

```sh
mkdir -m 700 ~/.sekai-matrix
matrix-commander --credentials ~/.sekai-matrix/credentials.json --store ~/.sekai-matrix/store --login password
./sekai matrix --session ~/.sekai-matrix --room '!room:example.org' send notes.pdf
./sekai matrix --session ~/.sekai-matrix --room '!room:example.org' receive '$event' --out notes.pdf
```

Use the room ID and event ID from the message link. Send prints the event
ID. Receive needs a new file path and holds the attachment in memory.
In encrypted rooms the device needs the message key to receive. Verify
recipient devices with matrix-commander before sending, or use
`send --allow-unverified` to share keys with unverified devices too.
Matrix-nio remembers that exception for those devices across rooms and
future commands. Use a fresh session to start with fresh trust decisions.
In plain rooms the homeserver can read the file. Run only one command at
a time with this session since each sync advances the device's position.

## Dropbox

Install the official Python client with `python -m pip install dropbox`.
Set `DROPBOX_ACCESS_TOKEN` in the environment to a Dropbox app access token
with `files.content.write` for uploads and `files.content.read` for downloads.
Use a destination path within the app's access, including the filename.

```sh
first=$(./sekai dropbox send notes.txt /notes.txt)
./sekai dropbox send edited.txt /notes.txt --update "$first"
./sekai dropbox receive "$first" --out original.txt
```

Each upload prints its revision ID. By default, uploads create a new file.
Use `--update` with the current revision to avoid overwriting someone else's
edits. Downloads create a new local file and require the selected revision
to still be available in Dropbox's version history.

Run `python tests/dropbox_transfer_test.py` to exercise the official client
against a local Dropbox API fixture without an account.

## Microsoft OneDrive

Install Python `requests` and set `ONEDRIVE_TOKEN` to a Microsoft Graph
delegated access token with `Files.ReadWrite` permission. Send a nonempty
file to the signed-in user's drive root under its local name. An existing
remote name causes a conflict.

```sh
./sekai onedrive send video.mp4 --session video.session
./sekai onedrive resume video.mp4 --session video.session
./sekai onedrive receive ITEM_ID --out saved.mp4
```

Run `resume` only after an interruption, with the same unchanged source and
the private session file created by `send`. Keep that file in a trusted
directory. It contains a preauthorized URL. Sekai queries the next byte
from [Microsoft Graph](https://learn.microsoft.com/graph/api/driveitem-createuploadsession)
and removes the session file on completion. If the session expires, check
OneDrive for the completed file before starting again with a new session.
Use the printed item ID with `receive`, which requires a new output path.

Run `python tests/onedrive.py` with rclone 1.76.1 on PATH to check interrupted
upload, resume and retrieval with Sekai and rclone against a local fixture.

## MEGA

Install [rclone](https://rclone.org/mega/) and run `rclone config` to create
a remote named `mega` of type `mega` for your account. Choose a folder you
haven't shared. Sekai uses the folder's existing permissions and creates
missing folders without generating public links.

```sh
./sekai mega send photo.jpg --folder private/trip
./sekai mega receive private/trip/photo.jpg --out saved.jpg
```

Send prints the path to use with receive. Use a new filename for each upload
and a new local output path. Downloads are staged beside the output and
require a filesystem that supports hard links.

Run `python tests/mega.py` with rclone on PATH for a two-way transfer test
against a disposable local alias. It doesn't use your account or test MEGA
authentication.

## pCloud

Install [rclone](https://rclone.org/pcloud/) and use `rclone config` to
create a remote named `pcloud` of type `pcloud`. Authorize your account
and select the region where your files are stored.

```sh
./sekai pcloud send photo.jpg --folder "Photos/Summer trip"
./sekai pcloud receive "Photos/Summer trip/photo.jpg" --out saved.jpg
```

Choose a folder relative to the remote root. Send creates missing folders
and prints the path to use with receive. Use a new filename for each upload
and a new local output path on a filesystem that supports hard links.

Run `python tests/pcloud.py` with rclone on PATH to check both directions
against a disposable local alias. This test doesn't access a pCloud account.

## Amazon S3

Install the AWS SDK with `python -m pip install 'boto3[crt]>=1.40'`.
Use your AWS profile or set the standard AWS credentials and region in the
environment. For another service, use its own credentials and put
`--endpoint-url` before the action.

```sh
./sekai s3 send video.mp4 s3://my-bucket/trip/video.mp4
./sekai s3 receive s3://my-bucket/trip/video.mp4 --out copy.mp4
./sekai s3 --endpoint-url http://127.0.0.1:9000 send video.mp4 s3://media/video.mp4
```

Sending replaces the object at that key and prints its URI. Receiving requires
a new local filename. Add `receive --no-sign-request` for public objects.
The SDK uses multipart uploads and ranged downloads from 8 MiB, with 8 MiB
parts for ordinary files.

With AWS CLI v2 on PATH, run `python tests/s3_transfer_test.py --public` to
compare a public NOAA download on Amazon S3 with the CLI. Install
`moto[server]` and omit `--public` for a local two-way test. To exercise writes
on a service, use `--bucket NAME` with an existing disposable, unversioned
bucket and optionally `--endpoint-url URL`. The test uploads and deletes two
17 MiB objects under a random prefix. Use the AWS CLI's classic S3 transfer
client (`s3.preferred_transfer_client = classic`) with rclone serve s3.

## Proton Drive

Use `rclone config` to create a remote named `protondrive` of type
`protondrive`. Follow rclone’s prompts for login and two-factor authentication.
The [backend is in beta](https://rclone.org/protondrive/) and may be
incompatible with some accounts. Check access with `rclone lsd protondrive:`.

```sh
./sekai protondrive send photo.jpg --folder "Trips/First day"
./sekai protondrive receive "Trips/First day/photo.jpg" --out saved.jpg
```

Send prints the remote path. Use a new filename and a new local output
path on a filesystem that supports hard links.

Run `python tests/protondrive.py` with rclone on PATH to check both directions
using a disposable local alias and test the Proton backend without credentials.
To verify authentication, encryption and storage on your account, run
`SEKAI_TEST_PROTON_LIVE=1 python tests/protondrive.py`. This leaves a unique
`sekai-…` folder containing a random test file.

## Azure Blob Storage

Install the Python package `azure-storage-blob` and set
`AZURE_STORAGE_CONNECTION_STRING` for an account with an existing container.
Sending needs both write and read access.

```sh
./sekai azureblob send video.mp4 media/trip/video.mp4
./sekai azureblob receive media/trip/video.mp4 --out copy.mp4
```

Send stages blocks and commits them in order to a new blob. It downloads the
committed version and compares SHA-256 before printing the remote path. Budget
for a full read per upload. If verification fails, the blob may already exist.
Receive also requires a new destination file.

To test locally, start `azurite-blob --skipApiVersionCheck` on its default port.
With rclone on PATH, run `python tests/azureblob_transfer_test.py`. The test uses
a disposable emulator container and checks both transfer directions.

## Google Cloud Storage

Install `python -m pip install 'google-cloud-storage>=3'` and configure
[Application Default Credentials](https://cloud.google.com/docs/authentication/provide-credentials-adc).
Use an existing bucket. Sending to the same name replaces the live object.
Enable [Object Versioning](https://cloud.google.com/storage/docs/object-versioning)
before replacing it if you need to retrieve older generations.

```sh
generation=$(./sekai gcs send photo.jpg gs://my-bucket/trip/photo.jpg)
./sekai gcs receive gs://my-bucket/trip/photo.jpg --generation "$generation" --out copy.jpg
```

Send prints the generation assigned by Cloud Storage. Receive requires
that exact version to exist and saves it to a new file in an existing directory.

To test locally, start `fake-gcs-server -scheme http -backend memory -host 127.0.0.1`
and put rclone on PATH. Run
`STORAGE_EMULATOR_HOST=http://127.0.0.1:4443 python tests/gcs_transfer_test.py`.
The test creates a versioned bucket in the emulator and exchanges files with rclone.

## Backblaze B2

Install `python -m pip install 'b2sdk>=2,<3'` and set `B2_APPLICATION_KEY_ID`
and `B2_APPLICATION_KEY` in your environment. Use an existing bucket and a key
that can list the bucket, write files and read files.

```sh
id=$(./sekai b2 send archive.tar b2://my-bucket/backups/archive.tar)
./sekai b2 receive "$id" --out restored.tar
```

The SDK splits large uploads into parts automatically. Send prints the file ID
for that version. Keep it to retrieve the same bytes after another upload to the
same name, provided the version is still retained. Receive creates a new file
in an existing directory.

Run `python tests/b2_transfer_test.py` for a multipart round trip with a second
Backblaze SDK client and the SDK's in-memory simulator. No account is needed.
