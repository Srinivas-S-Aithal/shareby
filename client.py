# File transfer CLIENT.
# Usage:
#   python client.py list
#   python client.py upload <path_to_file>
#   python client.py download <file_name>

import os
import socket
import argparse

from config import HOST, PORT, TIMEOUT, DOWNLOAD_FOLDER
from protocol import send_message, receive_message, send_file, receive_file, get_checksum


last_percent = -1   # remembers the last percentage we printed


def show_progress(done, total):
    """Print progress, but only when the percentage actually changes."""
    global last_percent
    percent = int(done * 100 / total) if total else 100
    if percent != last_percent:
        last_percent = percent
        print(f"\r  Progress: {percent}%", end="", flush=True)
    if done >= total:
        last_percent = -1
        print()


def connect(host, port):
    """Open a TCP connection to the server."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(TIMEOUT)
    sock.connect((host, port))
    return sock


def list_files(sock):
    send_message(sock, {"command": "LIST"})
    reply = receive_message(sock)
    if not reply["files"]:
        print("No files on the server.")
    for item in reply["files"]:
        print(f"  {item['name']}  ({item['size']} bytes)")


def upload(sock, path):
    if not os.path.isfile(path):
        print("File not found:", path)
        return

    send_message(sock, {
        "command": "UPLOAD",
        "filename": os.path.basename(path),
        "size": os.path.getsize(path),
        "checksum": get_checksum(path),
    })
    reply = receive_message(sock)              # wait for the server to say "ready"
    if reply["status"] != "OK":
        print("Server refused:", reply["message"])
        return

    send_file(sock, path, show_progress)
    result = receive_message(sock)             # final result (checksum verified or not)
    print(result["message"])


def download(sock, filename):
    send_message(sock, {"command": "DOWNLOAD", "filename": filename})
    reply = receive_message(sock)
    if reply["status"] != "OK":
        print("Server error:", reply["message"])
        return

    os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)
    save_path = os.path.join(DOWNLOAD_FOLDER, os.path.basename(filename))
    temp_path = receive_file(sock, save_path, reply["size"], show_progress)

    if get_checksum(temp_path) != reply["checksum"]:
        os.remove(temp_path)
        print("Download failed: file was corrupted")
        return
    os.replace(temp_path, save_path)
    print("Saved to", save_path)


def main():
    parser = argparse.ArgumentParser(description="Simple file transfer client")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("action", choices=["list", "upload", "download"])
    parser.add_argument("name", nargs="?", help="file path (upload) or file name (download)")
    args = parser.parse_args()

    if args.action != "list" and not args.name:
        parser.error(f"'{args.action}' needs a file name")

    try:
        sock = connect(args.host, args.port)
    except ConnectionRefusedError:
        print("Could not connect. Is the server running?")
        return
    except socket.timeout:
        print("Connection timed out.")
        return

    try:
        if args.action == "list":
            list_files(sock)
        elif args.action == "upload":
            upload(sock, args.name)
        else:
            download(sock, args.name)
    except socket.timeout:
        print("Server stopped responding (timeout).")
    except ConnectionError as error:
        print("Connection problem:", error)
    finally:
        sock.close()


if __name__ == "__main__":
    main()
