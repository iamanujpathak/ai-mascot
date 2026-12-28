"""Hears the hooks. A line of JSON on a local port that only somebody who can read this user's home knows of."""

from __future__ import annotations

import hmac
import json
import os
import secrets
import socketserver
import threading
import time
from pathlib import Path

from . import __version__
from .chats import Chats
from .follow import Follower

NOTE_LASTS = 30.0


def home() -> Path:
    named = os.environ.get("BUSY_SPARK_HOME")
    return Path(named) if named else Path.home() / ".busy-spark"


class Hub:
    def __init__(self, chats: Chats, where: Path | None = None) -> None:
        self.chats = chats
        self.follower = Follower(chats)
        self.where = where or home()
        self.token = secrets.token_hex(16)
        hub = self

        class Line(socketserver.StreamRequestHandler):
            timeout = 2

            def handle(self) -> None:
                try:
                    news = json.loads(self.rfile.readline(4096))
                    if isinstance(news, dict) and hmac.compare_digest(str(news.pop("token", "")), hub.token):
                        hub.chats.hear(news)
                        self.wfile.write(b"ok")
                except (OSError, ValueError):
                    pass

        class Server(socketserver.ThreadingTCPServer):
            daemon_threads = True

        self._server = Server(("127.0.0.1", 0), Line)
        self.port = self._server.server_address[1]
        self._stop = threading.Event()

    def start(self) -> None:
        self.where.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._server.serve_forever, daemon=True, name="hub").start()
        threading.Thread(target=self._read_notes, daemon=True, name="notes").start()
        beside = self.where / "companion.json.tmp"
        beside.write_text(json.dumps({"pid": os.getpid(), "port": self.port, "token": self.token, "version": __version__}), encoding="utf-8")
        os.replace(beside, self.where / "companion.json")

    def stop(self) -> None:
        self._stop.set()
        self._server.shutdown()
        self._server.server_close()
        try:
            if json.loads((self.where / "companion.json").read_text(encoding="utf-8")).get("pid") == os.getpid():
                (self.where / "companion.json").unlink()
        except (OSError, ValueError):
            pass

    def _read_notes(self) -> None:
        while not self._stop.wait(0.25):
            self.read_notes()
            self.follower.read_on()

    def read_notes(self) -> int:
        """Takes in what hooks left that found nobody here. Old news is none."""
        count = 0
        for note in sorted((self.where / "spool").glob("*.json")):
            try:
                is_fresh = time.time() - note.stat().st_mtime < NOTE_LASTS
                news = json.loads(note.read_text(encoding="utf-8"))
                if is_fresh and isinstance(news, dict) and self.chats.hear(news) is not None:
                    count += 1
            except (OSError, ValueError):
                pass
            note.unlink(missing_ok=True)
        return count
