# Helper functions used by BOTH server.py and client.py.
# Protocol idea:  every message = one line of JSON (the "header"),
# and if a file follows, the raw file bytes come right after the header.

import os
import json
import hashlib
from config import CHUNK_SIZE


def send_message(sock, data):
    """Send a dictionary as one JSON line."""
    line = json.dumps(data) + "\n"
    sock.sendall(line.encode())


def receive_message(sock):
    """Read bytes until a newline, then convert the JSON line back to a dictionary.
    We read 1 byte at a time so we never accidentally read into the file data that follows."""
    line = b""
    while not line.endswith(b"\n"):
        byte = sock.recv(1)
        if not byte:                      # empty bytes = other side closed the connection
            raise ConnectionError("Connection closed unexpectedly")
        line += byte
    return json.loads(line.decode())


def get_checksum(path):
    """SHA-256 fingerprint of a file. Same file content = same checksum."""
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            sha.update(chunk)
    return sha.hexdigest()


def send_file(sock, path, show_progress=None):
    """Send the file in chunks. show_progress(sent, total) is optional."""
    total = os.path.getsize(path)
    sent = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            sock.sendall(chunk)
            sent += len(chunk)
            if show_progress:
                show_progress(sent, total)


def receive_file(sock, save_path, size, show_progress=None):
    """Receive exactly `size` bytes and save them.
    We write to a temporary '.part' file first, and rename it only when
    everything arrived, so a broken transfer never leaves a half-file behind."""
    temp_path = save_path + ".part"
    received = 0
    try:
        with open(temp_path, "wb") as f:
            while received < size:
                # never ask for more bytes than are still missing
                chunk = sock.recv(min(CHUNK_SIZE, size - received))
                if not chunk:
                    raise ConnectionError("Connection lost during file transfer")
                f.write(chunk)
                received += len(chunk)
                if show_progress:
                    show_progress(received, size)
    except Exception:
        _delete_if_exists(temp_path)      # clean up the partial file, then pass the error on
        raise
    return temp_path


def _delete_if_exists(path):
    if os.path.exists(path):
        os.remove(path)
