# Settings shared by the server and the client.
# Keeping them in one place means we change a value only once.

HOST = "127.0.0.1"      # localhost; use the server's real IP to connect from another device
PORT = 5001
CHUNK_SIZE = 4096       # file is sent in small pieces of 4 KB, not all at once
TIMEOUT = 30            # seconds to wait before giving up on a silent connection

SERVER_FOLDER = "server_files"   # where the server stores uploaded files
DOWNLOAD_FOLDER = "downloads"    # where the client saves downloaded files
