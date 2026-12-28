"""Copilot's newer engine in VS Code runs hooks for only some of its steps, and for no end. But it keeps a log of each chat:
`~/.copilot/session-state/<chat>/events.jsonl`. Of each line there only the *type* is looked at, and which tool it is.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .acts import act_for_tool
from .chats import Chats

# After its last step a response is over, unless the next one begins. That comes within milliseconds.
OVER_AFTER = 1.2
# Where a chat is picked up in the middle, its last question is somewhere in here.
LOOKS_BACK = 1_000_000
LETS_GO_AFTER = 1800.0


def log_of(chat: str) -> Path:
    home = os.environ.get("COPILOT_HOME")
    return (Path(home) if home else Path.home() / ".copilot") / "session-state" / chat / "events.jsonl"


def news_of(event: dict[str, Any]) -> dict[str, Any] | None:
    """One line of the log as news, or None if a mascot has no use for it."""
    what = event.get("type")
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    # What an agent does is not what the chat does.
    if event.get("agentId") and what not in ("subagent.started", "subagent.completed", "subagent.failed"):
        return None
    if what == "user.message":
        return {"is": "asked"}
    if what == "assistant.turn_start":
        return {"is": "thinks"}
    if what == "assistant.message":
        return {"is": "writes"} if data.get("content") else None
    if what == "tool.execution_start":
        act = act_for_tool(str(data.get("toolName") or ""))
        return {"is": "tool", "id": str(data.get("toolCallId")), "act": "thinking" if act == "agent" else act}
    if what == "tool.execution_complete":
        return {"is": "toolOver", "id": str(data.get("toolCallId"))}
    if what == "permission.requested":
        return {"is": "tool", "id": f"ask {data.get('requestId')}", "act": "waiting"}
    if what == "permission.completed":
        return {"is": "toolOver", "id": f"ask {data.get('requestId')}"}
    if what == "subagent.started":
        return {"is": "agent", "id": str(data.get("toolCallId"))}
    if what in ("subagent.completed", "subagent.failed"):
        return {"is": "agentOver", "id": str(data.get("toolCallId"))}
    if what == "session.compaction_start":
        return {"is": "compacts"}
    if what == "session.compaction_complete":
        return {"is": "thinks"}
    if what == "hook.start" and data.get("hookType") == "agentStop":
        return {"is": "ended", "how": "done"}
    if what == "abort":
        return {"is": "ended", "how": "idle"}
    if what == "session.error":
        kind = str(data.get("errorType") or "").lower()
        return {"is": "ended", "how": "spent" if "quota" in kind or "rate" in kind else "error"}
    return None


@dataclass
class _Log:
    path: Path
    at: int
    rest: bytes = b""
    ends_at: float | None = None
    is_over: bool = False
    heard: float = 0.0


class Follower:
    """Reads on in the logs of the chats that a hook told of."""

    def __init__(self, chats: Chats) -> None:
        self.chats = chats
        self._logs: dict[tuple[str, str], _Log] = {}

    def read_on(self, now: float | None = None) -> None:
        at = time.time() if now is None else now
        for key, chat in self.chats.all(at).items():
            if chat.app == "vscode" and key not in self._logs and at - chat.heard_at < LETS_GO_AFTER:
                # Its id comes from outside, and names a folder here: nothing that leads anywhere else.
                if not all(c.isalnum() or c == "-" for c in chat.id):
                    continue
                path = log_of(chat.id)
                if path.is_file():
                    self._logs[key] = self._join(path, at)
                    self.chats.follow(key)
        for key, log in list(self._logs.items()):
            try:
                events = list(self._new(log))
            except OSError:
                events = []
            for event in events:
                log.heard = at
                self._tell(key, log, event, at)
            if log.ends_at is not None and at >= log.ends_at:
                self._end(key, log, {"is": "ended", "how": "done"}, at)
            if at - log.heard > LETS_GO_AFTER:
                del self._logs[key]
                self.chats.follow(key, False)

    def _tell(self, key: tuple[str, str], log: _Log, event: dict[str, Any], now: float) -> None:
        if event.get("type") == "assistant.turn_end" and not event.get("agentId"):
            log.ends_at = now + OVER_AFTER
            return
        news = news_of(event)
        if news is None:
            return
        if news["is"] == "ended":
            self._end(key, log, news, now)
            return
        if news["is"] == "asked":
            log.is_over = False
        # Nothing begins again by itself once it was stopped.
        if log.is_over:
            return
        log.ends_at = None
        self._hear(key, news, now)

    def _end(self, key: tuple[str, str], log: _Log, news: dict[str, Any], now: float) -> None:
        log.ends_at = None
        if not log.is_over:
            log.is_over = True
            self._hear(key, news, now)

    def _hear(self, key: tuple[str, str], news: dict[str, Any], now: float) -> None:
        self.chats.hear({**news, "tool": "copilot", "app": key[0], "chat": key[1], "from": "log"}, now)

    @staticmethod
    def _join(path: Path, now: float) -> _Log:
        """Starts at the last question, so that what has happened since is not missed."""
        size = path.stat().st_size
        start = max(0, size - LOOKS_BACK)
        with path.open("rb") as file:
            file.seek(start)
            text = file.read()
        found = text.rfind(b'{"type":"user.message"')
        return _Log(path, start + found if found >= 0 else size, heard=now)

    @staticmethod
    def _new(log: _Log) -> Iterator[dict[str, Any]]:
        size = log.path.stat().st_size
        if size == log.at:
            return
        if size < log.at:
            log.at, log.rest = 0, b""
        with log.path.open("rb") as file:
            file.seek(log.at)
            text = file.read()
        log.at += len(text)
        *lines, log.rest = (log.rest + text).split(b"\n")
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                yield event
