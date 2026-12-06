# File transfer GUI CLIENT (Tkinter).
# Same server and same protocol as client.py, just with buttons instead of commands.
# Run:  python gui_client.py
#
# Important idea: network work runs in a BACKGROUND THREAD so the window never freezes.
# The thread does not touch the widgets directly. It puts messages in a queue,
# and the window reads that queue every 100 ms and updates itself.

import os
import queue
import socket
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from config import HOST, PORT, DOWNLOAD_FOLDER
from client import connect
from protocol import send_message, receive_message, send_file, receive_file, get_checksum


class FileTransferApp:
    def __init__(self, root):
        self.root = root
        self.root.title("File Transfer")
        self.messages = queue.Queue()          # background thread -> window
        self.busy = False
        self.file_names = []
        self.address = (HOST, PORT)

        self.build_window()
        self.check_messages()                  # start the 100 ms loop
        self.start_task(self.task_list)        # show the file list at startup

    # ---------- window layout ----------
    def build_window(self):
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Host:").pack(side="left")
        self.host_box = ttk.Entry(top, width=15)
        self.host_box.insert(0, HOST)
        self.host_box.pack(side="left", padx=4)
        ttk.Label(top, text="Port:").pack(side="left")
        self.port_box = ttk.Entry(top, width=6)
        self.port_box.insert(0, str(PORT))
        self.port_box.pack(side="left", padx=4)

        ttk.Label(self.root, text="Files on server:", padding=(8, 0)).pack(anchor="w")
        self.listbox = tk.Listbox(self.root, height=10, width=50)
        self.listbox.pack(fill="both", expand=True, padx=8, pady=4)

        buttons = ttk.Frame(self.root, padding=8)
        buttons.pack(fill="x")
        self.refresh_button = ttk.Button(buttons, text="Refresh", command=self.on_refresh)
        self.upload_button = ttk.Button(buttons, text="Upload...", command=self.on_upload)
        self.download_button = ttk.Button(buttons, text="Download selected", command=self.on_download)
        for button in (self.refresh_button, self.upload_button, self.download_button):
            button.pack(side="left", padx=4)

        self.progress = ttk.Progressbar(self.root, maximum=100)
        self.progress.pack(fill="x", padx=8, pady=4)
        self.status = ttk.Label(self.root, text="Ready", padding=8)
        self.status.pack(anchor="w")

    # ---------- button handlers (run in the window thread) ----------
    def on_refresh(self):
        self.start_task(self.task_list)

    def on_upload(self):
        path = filedialog.askopenfilename(title="Choose a file to upload")
        if path:
            self.start_task(self.task_upload, path)

    def on_download(self):
        selection = self.listbox.curselection()
        if not selection:
            messagebox.showinfo("Download", "Select a file in the list first.")
            return
        self.start_task(self.task_download, self.file_names[selection[0]])

    def start_task(self, function, *args):
        """Run one network task in a background thread (only one at a time)."""
        if self.busy:
            return
        try:
            self.address = (self.host_box.get(), int(self.port_box.get()))   # read widgets HERE
        except ValueError:
            self.status.config(text="Port must be a number")
            return
        self.busy = True
        self.set_buttons("disabled")
        self.progress["value"] = 0
        threading.Thread(target=self.run_task, args=(function, args), daemon=True).start()

    def set_buttons(self, state):
        for button in (self.refresh_button, self.upload_button, self.download_button):
            button.config(state=state)

    # ---------- background thread code (never touches widgets: Tkinter is not thread-safe) ----------
    def run_task(self, function, args):
        try:
            sock = connect(*self.address)
            try:
                function(sock, *args)
            finally:
                sock.close()
        except ConnectionRefusedError:
            self.messages.put(("status", "Could not connect. Is the server running?"))
        except socket.timeout:
            self.messages.put(("status", "Timed out waiting for the server."))
        except (ConnectionError, OSError, ValueError) as error:
            self.messages.put(("status", f"Error: {error}"))
        self.messages.put(("done", None))

    def report_progress(self, done, total):
        percent = int(done * 100 / total) if total else 100
        self.messages.put(("progress", percent))

    def task_list(self, sock):
        send_message(sock, {"command": "LIST"})
        reply = receive_message(sock)
        self.messages.put(("files", reply["files"]))
        self.messages.put(("status", f"{len(reply['files'])} file(s) on server"))

    def task_upload(self, sock, path):
        self.messages.put(("status", f"Uploading {os.path.basename(path)}..."))
        send_message(sock, {
            "command": "UPLOAD",
            "filename": os.path.basename(path),
            "size": os.path.getsize(path),
            "checksum": get_checksum(path),
        })
        reply = receive_message(sock)
        if reply["status"] != "OK":
            self.messages.put(("status", "Server refused: " + reply["message"]))
            return
        send_file(sock, path, self.report_progress)
        result = receive_message(sock)
        self.messages.put(("status", result["message"]))
        self.refresh_list_after_upload()

    def refresh_list_after_upload(self):
        # new connection to fetch the updated list
        try:
            sock = connect(*self.address)
            try:
                self.task_list(sock)
            finally:
                sock.close()
        except OSError:
            pass

    def task_download(self, sock, filename):
        self.messages.put(("status", f"Downloading {filename}..."))
        send_message(sock, {"command": "DOWNLOAD", "filename": filename})
        reply = receive_message(sock)
        if reply["status"] != "OK":
            self.messages.put(("status", "Server error: " + reply["message"]))
            return

        os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)
        save_path = os.path.join(DOWNLOAD_FOLDER, os.path.basename(filename))
        temp_path = receive_file(sock, save_path, reply["size"], self.report_progress)

        if get_checksum(temp_path) != reply["checksum"]:
            os.remove(temp_path)
            self.messages.put(("status", "Download failed: file was corrupted"))
            return
        os.replace(temp_path, save_path)
        self.messages.put(("status", f"Saved to {save_path}"))

    # ---------- window thread: read the queue every 100 ms ----------
    def check_messages(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "status":
                self.status.config(text=value)
            elif kind == "progress":
                self.progress["value"] = value
            elif kind == "files":
                self.file_names = [item["name"] for item in value]
                self.listbox.delete(0, "end")
                for item in value:
                    self.listbox.insert("end", f"{item['name']}   ({item['size']} bytes)")
            elif kind == "done":
                self.busy = False
                self.set_buttons("normal")
        self.root.after(100, self.check_messages)


def main():
    root = tk.Tk()
    FileTransferApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
