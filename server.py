# File transfer SERVER.
# Waits for clients, and handles each client in its own thread
# so many clients can use it at the same time.

import os
import socket
import threading
import logging

from config import HOST, PORT, TIMEOUT, SERVER_FOLDER
from protocol import send_message, receive_message, send_file, receive_file, get_checksum

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")


def safe_path(filename):
    """Security: keep only the file NAME, so a client cannot send '../../secret.txt'
    and escape from the server folder."""
    name = os.path.basename(filename)
    return os.path.join(SERVER_FOLDER, name)


def handle_list(conn):
    files = []
    for name in os.listdir(SERVER_FOLDER):
        path = os.path.join(SERVER_FOLDER, name)
        if os.path.isfile(path) and not name.endswith(".part"):
            files.append({"name": name, "size": os.path.getsize(path)})
    send_message(conn, {"status": "OK", "files": files})


def handle_upload(conn, request):
    path = safe_path(request["filename"])
    send_message(conn, {"status": "OK"})                       # tell client: ready, send the file

    temp_path = receive_file(conn, path, request["size"])
    if get_checksum(temp_path) != request["checksum"]:         # was the file damaged on the way?
        os.remove(temp_path)
        send_message(conn, {"status": "ERROR", "message": "Checksum mismatch, file rejected"})
        return
    os.replace(temp_path, path)                                # rename .part -> real file
    send_message(conn, {"status": "OK", "message": "File uploaded"})
    logging.info("Uploaded: %s", os.path.basename(path))


def handle_download(conn, request):
    path = safe_path(request["filename"])
    if not os.path.isfile(path):
        send_message(conn, {"status": "ERROR", "message": "File not found on server"})
        return
    send_message(conn, {
        "status": "OK",
        "size": os.path.getsize(path),
        "checksum": get_checksum(path),
    })
    send_file(conn, path)
    logging.info("Sent: %s", os.path.basename(path))


def handle_client(conn, address):
    """Runs in its own thread: read one request, do it, close."""
    logging.info("Connected: %s", address)
    try:
        conn.settimeout(TIMEOUT)                 # don't wait forever for a silent client
        request = receive_message(conn)
        command = request.get("command")

        if command == "LIST":
            handle_list(conn)
        elif command == "UPLOAD":
            handle_upload(conn, request)
        elif command == "DOWNLOAD":
            handle_download(conn, request)
        else:
            send_message(conn, {"status": "ERROR", "message": "Unknown command"})

    except socket.timeout:
        logging.info("Timeout: %s", address)
    except (ConnectionError, ValueError, KeyError) as error:
        logging.info("Problem with %s: %s", address, error)
    finally:
        conn.close()                             # always close, success or failure
        logging.info("Disconnected: %s", address)


def main():
    os.makedirs(SERVER_FOLDER, exist_ok=True)

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)     # IPv4 + TCP
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # allow quick restart
    server.bind((HOST, PORT))
    server.listen()
    logging.info("Server listening on %s:%s", HOST, PORT)

    try:
        while True:
            conn, address = server.accept()                        # waits here for a client
            thread = threading.Thread(target=handle_client, args=(conn, address))
            thread.start()
    except KeyboardInterrupt:
        logging.info("Server stopped")
    finally:
        server.close()


if __name__ == "__main__":
    main()
