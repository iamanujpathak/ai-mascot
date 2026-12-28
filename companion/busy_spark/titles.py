"""The title of a chat, from the list each app keeps of them. Opened to read only, and only for chats a hook told of."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

LOOKS_AGAIN_AFTER = 4.0
RECENT = 3600.0
ASKED_WITHIN = 12.0
# What a chat is called before it has a name.
NAMELESS = {"", "new chat", "untitled", "chat", "new conversation"}


def _read(path: Path, query: str, args: tuple = ()) -> list[tuple]:
    try:
        store = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=0.2)
        try:
            return store.execute(query, args).fetchall()
        finally:
            store.close()
    except sqlite3.Error:
        return []


def _entry(entries: dict, chat: str, asked_at: float) -> dict | None:
    if chat in entries:
        return entries[chat]
    # Copilot's newer engine has ids of its own, and nothing says which is which. But both note when the question came: VS Code
    # a few seconds earlier. If that fits two, it is neither.
    fits = [entry for key, entry in entries.items() if key.startswith("agent-host") and -1 <= asked_at - entry.get("timing", {}).get("lastRequestStarted", 0) / 1000 <= ASKED_WITHIN]
    return fits[0] if len(fits) == 1 else None


class Titles:
    def __init__(self, user: Path | None = None, roaming: Path | None = None) -> None:
        self.user = user or Path.home()
        self.roaming = roaming or Path(os.environ.get("APPDATA") or self.user / "AppData" / "Roaming")
        self._known: dict[tuple[str, str], tuple[str, float]] = {}

    def of(self, app: str, chat: str, asked_at: float = 0.0) -> str:
        """Its title, or "" as long as it has none. `asked_at` is when it was last asked something."""
        title, looked = self._known.get((app, chat), ("", 0.0))
        now = time.monotonic()
        if looked and now - looked < LOOKS_AGAIN_AFTER * (5 if title else 1):
            return title
        found = next((t for t in self._look(app, chat, asked_at) if t.strip().lower() not in NAMELESS), "").strip()
        self._known[(app, chat)] = (found or title, now)
        return found or title

    def _look(self, app: str, chat: str, asked_at: float) -> Iterator[str]:
        if app.startswith("antigravity"):
            for name in (app, "antigravity"):
                store = self.user / ".gemini" / name / "conversation_summaries.db"
                if store.exists():
                    for (title,) in _read(store, "SELECT title FROM conversation_summaries WHERE conversation_id = ?", (chat,)):
                        yield str(title)
        elif app == "vscode":
            for flavour in ("Code", "Code - Insiders"):
                home = self.roaming / flavour / "User"
                stores = [home / "globalStorage" / "state.vscdb", *(home / "workspaceStorage").glob("*/state.vscdb")]
                for store in stores:
                    try:
                        if time.time() - store.stat().st_mtime > RECENT:
                            continue
                    except OSError:
                        continue
                    for (value,) in _read(store, "SELECT value FROM ItemTable WHERE key = 'chat.ChatSessionStore.index'"):
                        try:
                            entry = _entry(json.loads(value).get("entries", {}), chat, asked_at)
                        except (ValueError, AttributeError, TypeError):
                            continue
                        if entry is not None:
                            yield str(entry.get("title") or "")
