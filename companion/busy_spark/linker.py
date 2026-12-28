"""Which chat box shows which chat.

No app says so, and guessing would have one chat's mascot act out another's work. So there are only two
ways for a box to get a chat, both of them things a person can see:

1. its title stands over the box, or
2. you pressed Enter in that box, and right then a chat of that app heard a question.

A box that has neither keeps a mascot that just stands there. It never borrows another chat's.
"""

from __future__ import annotations

from dataclasses import dataclass

from .chats import Chat

ChatKey = tuple[str, str]
# How long after a box had the keys a question may still have come from it.
ASKED_WITHIN = 12.0
# How long a title must be gone before the box is taken to show something else.
GONE_FOR = 1.5


@dataclass(frozen=True)
class Box:
    """A chat box on the screen, in physical pixels."""

    key: str
    app: str
    tool: str
    window: int
    left: int
    top: int
    right: int
    bottom: int
    has_keys: bool = False
    titles: frozenset[ChatKey] = frozenset()
    """The chats whose titles stand over this box."""
    keeps: int = 0
    """How much of its right end is taken by somebody else, such as VS Code's own pet."""


@dataclass
class _Link:
    chat: ChatKey
    was_titled: bool = False
    seen_at: float = 0.0


class Linker:
    def __init__(self) -> None:
        self._links: dict[str, _Link] = {}
        self._had_keys: dict[str, float] = {}
        self._answered: dict[ChatKey, float] = {}

    def link(self, boxes: list[Box], chats: dict[ChatKey, Chat], now: float) -> dict[str, ChatKey]:
        for box in boxes:
            if box.has_keys:
                self._had_keys[box.key] = now
            if len(box.titles) == 1:
                (chat,) = box.titles
                self._links[box.key] = _Link(chat, True, now)
                continue
            link = self._links.get(box.key)
            if link is not None and link.was_titled and now - link.seen_at > GONE_FOR:
                del self._links[box.key]
        for chat in sorted(chats.values(), key=lambda c: c.asked_at):
            if chat.asked_at > self._answered.get(chat.key, 0.0):
                # The first question wakes the companion, so its box may not be known yet.
                if not any(box.app == chat.app for box in boxes) and now - chat.asked_at < ASKED_WITHIN:
                    continue
                self._answered[chat.key] = chat.asked_at
                self._place(chat, boxes, now)
        self._links = {key: link for key, link in self._links.items() if link.chat in chats}
        here = {box.key for box in boxes}
        return {key: link.chat for key, link in self._links.items() if key in here}

    def _place(self, chat: Chat, boxes: list[Box], now: float) -> None:
        """Finds the box a question was just asked in."""
        own = [box for box in boxes if box.app == chat.app]
        if any(self._links.get(box.key) is not None and self._links[box.key].chat == chat.key for box in own):
            return
        recent = [box for box in own if now - self._had_keys.get(box.key, -1e9) <= ASKED_WITHIN]
        if recent:
            box = max(recent, key=lambda b: self._had_keys[b.key])
        elif len(own) == 1:
            box = own[0]
        else:
            return
        link = self._links.get(box.key)
        # A title over it says that this box shows another chat.
        if link is not None and link.was_titled and now - link.seen_at <= GONE_FOR:
            return
        self._links[box.key] = _Link(chat.key)
