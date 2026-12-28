"""Puts it all together: a mascot on every chat box, each acting out the chat in that box."""

from __future__ import annotations

import ctypes
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import stage
from .chats import Chat, Chats
from .finder import Finder, window_rect
from .hub import Hub, home
from .linker import Box, ChatKey, Linker
from .player import Films, Painter, Picture, Player
from .titles import Titles

# With none of the apps open there is nobody to be here for. The next hook, or VS Code's extension, calls again.
LEAVES_AFTER = 45.0
# Nor after so long without a word from any chat.
QUIET_FOR = 1800.0
FROM_RIGHT = 14
TAG_AFTER = 0.35


def only_one() -> Any:
    """Something to hold on to while this runs, or None if another one does."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    # An older one that was just asked to go takes a moment.
    for _ in range(30):
        handle = kernel32.CreateMutexW(None, False, "Local\\BusySparkCompanion")
        if ctypes.get_last_error() != 183:
            return handle or True
        kernel32.CloseHandle(handle)
        if (home() / "companion.json").exists():
            return None
        time.sleep(0.1)
    return None


@dataclass
class Settings:
    """What was picked from the menu, in a small file of its own."""

    path: Path
    hats: dict[str, str] = field(default_factory=dict)
    places: dict[str, int] = field(default_factory=dict)

    @staticmethod
    def load(path: Path) -> Settings:
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
            return Settings(path, {str(k): str(v) for k, v in kept.get("hats", {}).items()}, {str(k): int(v) for k, v in kept.get("places", {}).items()})
        except (OSError, ValueError, AttributeError, TypeError):
            return Settings(path)

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"hats": self.hats, "places": self.places}), encoding="utf-8")
        except OSError:
            pass


@dataclass
class _Actor:
    box: Box
    player: Player
    painter: Painter
    sprite: stage.Sprite
    offset: tuple[int, int] = (0, 0)
    """Where the box is in its window, so that it can follow at once when that moves."""
    shown: Picture | None = None
    pressed: tuple[int, int] | None = None
    is_dragged: bool = False
    hovered: float | None = None
    is_still: bool = False


class Show:
    def __init__(self, stays: bool = False) -> None:
        self.stays = stays
        self.films = Films()
        self.chats = Chats()
        self.hub = Hub(self.chats)
        self.settings = Settings.load(home() / "settings.json")
        self.titles = Titles()
        self.finder = Finder(self._known_titles)
        self.linker = Linker()
        self.links: dict[str, ChatKey] = {}
        self.actors: dict[str, _Actor] = {}
        self.painters: dict[int, Painter] = {}
        self.watch = stage.Watch(self._moved)
        self.tag: stage.Sprite | None = None
        self.tag_of: tuple[str, str] | None = None
        self.is_over = False
        self.waits = 0.0
        wake = stage.waker()
        self.finder.on_change = wake
        self.heard = time.monotonic()

        def news() -> None:
            self.heard = time.monotonic()
            self.finder.call()
            wake()

        self.chats.on_news = news

    def _known_titles(self) -> dict[ChatKey, str]:
        """For the finder's thread. Only the newest few: nobody has more of them open."""
        newest = sorted(self.chats.all().values(), key=lambda chat: -chat.heard_at)[:8]
        return {chat.key: title for chat in newest if (title := self.titles.of(*chat.key, chat.asked_at))}

    def run(self) -> None:
        self.hub.start()
        (home() / "off").unlink(missing_ok=True)
        self.finder.start()
        alone_since = time.monotonic()
        looked = 0.0
        try:
            while not self.is_over:
                now = time.time()
                self.tick(now)
                # Until something changes, or somebody has news: then all of this sleeps.
                stage.pump(round(self.waits * 1000))
                if time.monotonic() - looked < 1:
                    continue
                looked = time.monotonic()
                if self.finder.hosts:
                    alone_since = looked
                elif not self.stays and looked - alone_since > LEAVES_AFTER:
                    break
                if not self.stays and looked - self.heard > QUIET_FOR:
                    break
                # Taken away by `--stop`.
                if not (self.hub.where / "companion.json").exists():
                    break
        finally:
            self.finder.stop()
            self.hub.stop()
            for actor in self.actors.values():
                actor.sprite.close()
            if self.tag:
                self.tag.close()

    def tick(self, now: float) -> None:
        boxes = self.finder.boxes()
        chats = self.chats.all(now)
        self.links = self.linker.link(boxes, chats, now)
        for gone in self.actors.keys() - {box.key for box in boxes}:
            self.actors.pop(gone).sprite.close()
        self.watch.follow({box.window for box in boxes})
        front = stage.user32.GetForegroundWindow()
        self.waits = 1.0
        for box in boxes:
            actor = self.actors.get(box.key)
            scale = max(1, round(2 * stage.user32.GetDpiForWindow(box.window) / 96))
            if actor is not None and actor.painter.scale != scale:
                actor.sprite.close()
                actor = None
            if actor is None:
                actor = self.actors[box.key] = self._enter(box, scale, now)
            window = window_rect(box.window)
            actor.box, actor.offset = box, (box.right - window[0], box.top - window[1])
            chat = chats.get(self.links.get(box.key, ("", "")))
            actor.player.follow(chat, now)
            # In a window nobody is in, one with nothing to do holds still.
            if box.window != front and actor.shown is not None and actor.player.is_resting and actor.is_still:
                self._draw(actor, actor.shown, window)
                continue
            picture = actor.player.picture(now)
            actor.is_still = actor.player.is_resting
            self._draw(actor, picture, window)
            self.waits = min(self.waits, actor.player.holds)
        self._show_tag(now, chats)

    def _enter(self, box: Box, scale: int, now: float) -> _Actor:
        painter = self.painters.setdefault(scale, Painter(self.films, scale))
        player = Player(self.films, box.tool, now, self.settings.hats.get(box.tool, ""))
        key = box.key
        return _Actor(box, player, painter, stage.Sprite(painter.width, painter.height, lambda what, x, y: self._mouse(key, what, x, y)))

    def _place(self, actor: _Actor, window: tuple[int, int, int, int]) -> tuple[int, int]:
        """On the top edge of the box, near its right end, or wherever it was dragged to."""
        box, painter = actor.box, actor.painter
        right = window[0] + actor.offset[0]
        width = box.right - box.left
        in_ = self.settings.places.get(box.app, round(FROM_RIGHT * painter.scale / 2))
        in_ = max(0, min(width - painter.width, max(in_, box.keeps)))
        return right - in_ - painter.width, window[1] + actor.offset[1] - painter.height

    def _draw(self, actor: _Actor, picture: Picture, window: tuple[int, int, int, int]) -> None:
        x, y = self._place(actor, window)
        pixels = actor.painter.pixels(picture) if picture != actor.shown else None
        actor.sprite.show(x, y, actor.box.window, pixels)
        actor.shown = picture

    def _moved(self, handle: int) -> None:
        """Told by Windows the moment an app's window moves or is brought up."""
        for actor in self.actors.values():
            if actor.box.window == handle and actor.sprite.is_shown and actor.sprite.at:
                x, y = self._place(actor, window_rect(handle))
                actor.sprite.show(x, y, handle)

    # ---- The mouse ----

    def _mouse(self, key: str, what: str, x: int, y: int) -> None:
        actor = self.actors.get(key)
        if actor is None or actor.sprite.at is None:
            return
        now = time.time()
        if what == "down":
            actor.pressed, actor.is_dragged = (x, y), False
        elif what == "move":
            actor.hovered = actor.hovered or now
            if actor.pressed and (actor.is_dragged or abs(x - actor.pressed[0]) > 4):
                actor.is_dragged = True
                right = actor.sprite.at[0] + x - actor.pressed[0] + actor.painter.width
                self.settings.places[actor.box.app] = max(0, window_rect(actor.box.window)[0] + actor.offset[0] - right)
                self._draw(actor, actor.shown or actor.player.picture(now), window_rect(actor.box.window))
        elif what == "up":
            if actor.is_dragged:
                self.settings.save()
            elif actor.pressed:
                actor.player.click(now)
            actor.pressed, actor.is_dragged = None, False
        elif what == "leave":
            actor.hovered = None
        elif what == "menu":
            actor.pressed = actor.hovered = None
            self._menu(actor)

    def _menu(self, actor: _Actor) -> None:
        tool = actor.box.tool
        worn = self.settings.hats.get(tool, "")
        mark = lambda is_on: "● " if is_on else "    "  # noqa: E731
        hats: list[tuple[str, str] | None] = [(f"hat {name}", mark(name == worn) + hat["label"]) for name, hat in self.films.data["hats"].items()]
        picked = stage.ask_menu(actor.sprite.handle, [("hat ", f"{mark(not worn)}No hat"), *hats, None, ("home", "    Back to its place"), ("off", "    Send the mascots away")])
        if picked.startswith("hat "):
            self.settings.hats[tool] = picked[4:]
            for other in self.actors.values():
                if other.box.tool == tool:
                    other.player.hat = picked[4:]
        elif picked == "home":
            self.settings.places.pop(actor.box.app, None)
        elif picked == "off":
            (home() / "off").touch()
            self.is_over = True
        self.settings.save()

    def _show_tag(self, now: float, chats: dict[ChatKey, Chat]) -> None:
        """Whose mascot this is, while the pointer rests on it."""
        actor = next((a for a in self.actors.values() if a.hovered and now - a.hovered > TAG_AFTER and not a.is_dragged), None)
        if any(a.hovered for a in self.actors.values()):
            self.waits = min(self.waits, 0.1)
        if actor is None or actor.sprite.at is None:
            if self.tag:
                self.tag.close()
                self.tag = self.tag_of = None
            return
        cast = self.films.data["cast"][actor.box.tool]
        chat = chats.get(self.links.get(actor.box.key, ("", "")))
        title = self.titles.of(*chat.key, chat.asked_at) if chat else ""
        words = f"{cast['label']} · {title[:48] or ('This chat' if chat else 'Waiting for a chat')}"
        if self.tag is None or self.tag_of != (actor.box.key, words):
            if self.tag:
                self.tag.close()
            width, height, pixels = stage.label(words, cast["tint"], stage.user32.GetDpiForWindow(actor.box.window))
            self.tag, self.tag_of = stage.Sprite(width, height), (actor.box.key, words)
            x = max(actor.box.left, actor.sprite.at[0] + actor.painter.width - width)
            self.tag.show(x, actor.sprite.at[1] - height, actor.box.window, pixels)
