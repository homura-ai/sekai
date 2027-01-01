# sekai TODO

## Akesi and croc

- [x] Integrate Akesi and verify sending and receiving with both Akesi and stock croc clients.

## Transfer interoperability

- [x] [LocalSend](https://github.com/localsend/protocol) — Discover nearby devices and exchange files over the local network.
- [x] [Magic Wormhole](https://github.com/magic-wormhole/magic-wormhole) — Send and receive by code. Test the original CLI, Warp, Wormhole File Transfer, and Wormhole William on Android.
- [x] [Quick Share](https://github.com/grishka/NearDrop) — Exchange files with nearby Android devices through the system share menu.
- [x] [Taildrop](https://tailscale.com/taildrop) — Transfer files between a user's own Tailscale devices.
- [x] [Sendme](https://github.com/n0-computer/sendme) — Generate and accept Iroh transfer tickets.
- [x] [Snapdrop](https://github.com/RobinLinus/snapdrop) — Discover and exchange files with Snapdrop browser peers.
- [x] [ShareDrop](https://github.com/ShareDropio/sharedrop) — Join ShareDrop rooms and exchange files with browser peers.
- [x] [AirDrop via OpenDrop](https://github.com/seemoo-lab/opendrop) — Experiment with discovery and transfers on compatible hardware.
- [x] [Portal](https://github.com/SpatiumPortae/portal) — Generate and accept transfer codes compatible with the Portal CLI.
- [x] [PairDrop](https://github.com/schlagmichdoch/PairDrop) — Join a temporary room and exchange files with browser peers.
- [x] [LANDrop](https://github.com/LANDrop/LANDrop) — Discover LAN peers and test transfers in both directions with desktop and mobile clients.
- [x] [KDE Connect](https://userbase.kde.org/KDEConnect) — Send files to paired devices and accept incoming shares.
- [x] [OnionShare](https://github.com/onionshare/onionshare) — Download from share links and upload to receive pages over Tor.
- [x] [qrcp](https://github.com/claudiodangelis/qrcp) — Scan a qrcp QR code to download or upload files over Wi-Fi.
- [x] [FilePizza](https://github.com/kern/filepizza) — Open a transfer link and receive a file directly from a browser sender.
- [x] [Send](https://github.com/timvisee/send) — Exchange encrypted links with [ffsend](https://github.com/timvisee/ffsend) through a self-hosted Send instance.
- [x] [WebTorrent](https://github.com/webtorrent/webtorrent) — Seed a file and receive it from a magnet link using browser peers.
- [x] [Syncthing](https://github.com/syncthing/syncthing) — Offer a selected folder to a paired device and verify synchronization.
- [x] [copyparty](https://github.com/9001/copyparty) — Resume interrupted uploads and verify the completed file.
- [x] [Nextcloud](https://docs.nextcloud.com/server/latest/developer_manual/client_apis/WebDAV/basic.html) — Upload and download files through WebDAV, including public shares with the appropriate permissions.
- [x] [Warpinator](https://github.com/linuxmint/warpinator) — Discover nearby peers and transfer files both ways with the Linux Mint client.
- [x] [Piping Server](https://github.com/nwtgck/piping-server) — Stream a file between sekai and an HTTP client using a shared path.
- [x] [PsiTransfer](https://github.com/psi-4ward/psitransfer) — Upload a group of files and retrieve it through the generated link.
- [x] [Gokapi](https://github.com/Forceu/Gokapi) — Create expiring download links and verify expiration.
- [x] [Dufs](https://github.com/sigoden/dufs) — Browse a share and transfer files over HTTP and WebDAV.
- [x] [MicroBin](https://github.com/szabodanika/microbin) — Share text and file attachments and open the resulting links.
- [x] [tus](https://tus.io/protocols/resumable-upload) — Resume an interrupted upload at the server's reported offset and verify the result.

## File transfer protocols and networks

- [x] [SFTP](https://man.openbsd.org/sftp) — Verify the host key and exchange files with an OpenSSH server.
- [x] [SMB](https://www.samba.org/samba/docs/current/man-html/smbclient.1.html) — Browse shares and test uploads and downloads with Samba and Windows.
- [x] [Bluetooth OBEX](https://bluez.readthedocs.io/en/latest/obex-api/) — Send and accept Object Push transfers between nearby devices.
- [x] [BitTorrent](https://www.bittorrent.org/beps/bep_0003.html) — Seed and download a torrent with a native desktop peer and verify piece hashes.
- [x] [IPFS](https://docs.ipfs.tech/reference/kubo/rpc/) — Add a file with Kubo and retrieve it by content identifier from a second node.
- [x] [Matrix](https://spec.matrix.org/latest/client-server-api/) — Exchange file attachments with a Matrix client in both encrypted and unencrypted rooms.

## Cloud storage

- [x] [Google Drive](https://rclone.org/drive/) — Upload to a selected folder and download by file ID.
- [x] [Microsoft OneDrive](https://rclone.org/onedrive/) — Resume a large upload and retrieve the completed file.
- [x] [Dropbox](https://rclone.org/dropbox/) — Upload a file and retrieve a selected revision.
- [x] [Box](https://rclone.org/box/) — Exchange files in a shared folder and test read-only access.
- [x] [iCloud Drive](https://support.apple.com/guide/icloud/icloud-drive-on-icloudcom-overview-mm19ef899373/icloud) — Exchange files through an Apple device's system file picker.
- [x] [MEGA](https://rclone.org/mega/) — Upload and retrieve files in a private folder.
- [x] [Proton Drive](https://rclone.org/protondrive/) — Evaluate client compatibility and verify a file round trip.
  Verified with stock rclone and a local alias. Live Proton Drive account access is unverified.
- [x] [pCloud](https://rclone.org/pcloud/) — Transfer files to and from a selected folder.
- [x] [Amazon S3](https://rclone.org/s3/) — Test multipart transfers against S3 and a compatible endpoint.
- [ ] [Google Cloud Storage](https://rclone.org/googlecloudstorage/) — Upload and retrieve a specific object generation.
- [x] [Azure Blob Storage](https://rclone.org/azureblob/) — Upload blocks and verify the assembled blob.
- [ ] [Backblaze B2](https://rclone.org/b2/) — Transfer a large file and retrieve it by version.
