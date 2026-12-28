"""What every chat is doing. Each one has a mind of its own, and nothing that happens in one touches another."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

# A hook may be lost, or a response stopped without a word: nobody works for ever.
QUIET_AFTER = 180.0
TOOL_AFTER = 1800.0
FORGOTTEN_AFTER = 12 * 3600.0


@dataclass(frozen=True)
class Chat:
    tool: str
    app: str
    id: str
    act: str = "idle"
    turn: int = 0
    is_busy: bool = False
    stream: str = "thinking"
    tools: tuple[tuple[str, str], ...] = ()
    agents: tuple[str, ...] = ()
    after: str = "idle"
    is_compacting: bool = False
    heard_at: float = 0.0
    asked_at: float = 0.0

    @property
    def key(self) -> tuple[str, str]:
        return (self.app, self.id)


def _act_of(chat: Chat) -> str:
    if chat.is_compacting:
        return "compacting"
    if not chat.is_busy:
        return chat.after
    return chat.tools[-1][1] if chat.tools else chat.stream


def takes_in(chat: Chat, news: dict[str, Any], now: float) -> Chat:
    """What a chat makes of a piece of news."""
    what, one = news.get("is"), str(news.get("id") or "")
    new = replace(chat, heard_at=now)
    if what != "compacts":
        new = replace(new, is_compacting=False)
    if what == "asked":
        new = replace(new, is_busy=True, stream="thinking", tools=(), after="idle", asked_at=now)
    elif what in ("thinks", "writes"):
        new = replace(new, is_busy=True, stream="thinking" if what == "thinks" else "writing")
    elif what == "tool":
        others = tuple(t for t in new.tools if t[0] != one)
        new = replace(new, is_busy=True, tools=(*others, (one, str(news.get("act") or "thinking"))))
    elif what == "toolOver":
        new = replace(new, tools=tuple(t for t in new.tools if t[0] != one), stream="thinking")
    elif what == "agent":
        new = replace(new, is_busy=True, agents=(*(a for a in new.agents if a != one), one)[-9:])
    elif what == "agentOver":
        new = replace(new, agents=tuple(a for a in new.agents if a != one))
    elif what == "compacts":
        new = replace(new, is_compacting=True)
    elif what == "ended":
        new = replace(new, is_busy=False, tools=(), agents=(), after=str(news.get("how") or "done"))
    act = _act_of(new)
    # Two responses in a row both end in joy, and it is to hop again for the second.
    is_again = what == "ended" and act != "idle"
    return replace(new, act=act, turn=new.turn + 1) if act != chat.act or is_again else new


def grows_quiet(chat: Chat, now: float) -> Chat:
    waits = TOOL_AFTER if chat.tools or chat.agents else QUIET_AFTER
    if not (chat.is_busy or chat.is_compacting) or now - chat.heard_at < waits:
        return chat
    return replace(chat, is_busy=False, is_compacting=False, tools=(), agents=(), after="idle", act="idle", turn=chat.turn + 1)


@dataclass
class Chats:
    _all: dict[tuple[str, str], Chat] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    on_news: Callable[[], None] = lambda: None
    _followed: set[tuple[str, str]] = field(default_factory=set)

    def follow(self, key: tuple[str, str], is_on: bool = True) -> None:
        """Says that this chat's own log is read, which knows more than its hooks. They would only tell it twice."""
        with self._lock:
            (self._followed.add if is_on else self._followed.discard)(key)

    def hear(self, news: dict[str, Any], now: float | None = None) -> Chat | None:
        tool, app, chat_id = (str(news.get(k) or "")[:128] for k in ("tool", "app", "chat"))
        if tool not in ("gemini", "copilot") or not app or not chat_id:
            return None
        at = time.time() if now is None else now
        with self._lock:
            chat = self._all.get((app, chat_id)) or Chat(tool, app, chat_id)
            if chat.key in self._followed and news.get("from") != "log":
                return chat
            chat = self._all[chat.key] = takes_in(chat, news, at)
        self.on_news()
        return chat

    def all(self, now: float | None = None) -> dict[tuple[str, str], Chat]:
        at = time.time() if now is None else now
        with self._lock:
            self._all = {k: grows_quiet(c, at) for k, c in self._all.items() if at - c.heard_at < FORGOTTEN_AFTER}
            return dict(self._all)
