# Networking File Transfer

A small Python client-server application for transferring files over TCP. The
client can list files on the server, upload files, and download files. A
Tkinter GUI is also included.

## Requirements

- Python 3
- No third-party packages

## Run

Open two terminals in this directory.

Start the server:

```bash
python server.py
```

Use the command-line client:

```bash
python client.py list
python client.py upload sample.txt
python client.py download sample.txt
```

Downloaded files are saved in `downloads/`; uploaded files are stored in
`server_files/`. The server creates its storage directory when it starts.

Launch the graphical client with:

```bash
python gui_client.py
```

By default, the server listens on `127.0.0.1:5001`, so it accepts connections
from the same computer. To connect from another device on a trusted local
network, configure the server to bind to `0.0.0.0` in `config.py`, then pass the
server's address to the command-line client:

```bash
python client.py --host <server-ip> list
```

Ensure the server's port is allowed through the host firewall.

## How it works

- Each request and response begins with a newline-terminated JSON header.
- File contents are sent in chunks, with the expected size in the header.
- SHA-256 checksums are used to detect incomplete or corrupted transfers.
- Received files are written to a temporary `.part` file before being moved
  into place.
- The server handles clients in separate threads.

## Security

This is a learning project, not a production-ready file-sharing service. It
does not provide authentication or encrypt network traffic. Use it only on a
trusted network; do not expose it directly to the public internet.
