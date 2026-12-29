# sekai

sekai is a command-line file transfer app. Its Akesi integration runs the
standalone [Akesi CLI](https://github.com/homura-ai/akesi/releases) for
transfers with Akesi and stock [croc](https://github.com/schollz/croc) peers.

Install Python 3.7 or newer and put `akesi` on your PATH. Run from this checkout.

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

## Interoperability test

With both `akesi` and upstream `croc` on PATH, run `bash tests/akesi.sh` on
Linux. It starts a loopback relay on ports 29109–29113, transfers a folder
in both directions with each peer, and compares the received contents.

See the [integration checklist](TODO.md) for planned support.
