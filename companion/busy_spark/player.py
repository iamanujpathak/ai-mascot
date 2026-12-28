"""Plays the filmed animations: which picture a mascot shows at a moment, as pixels for a window."""

from __future__ import annotations

import gzip
import json
from collections import OrderedDict
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from .acts import scarf_for
from .chats import Chat

ASSETS = Path(__file__).resolve().parent / "assets" / "frames.json.gz"
SLEEPS_AFTER = 300.0
# Many a command is over in a moment. Its screen stays a little, or nobody would see it.
LINGERS = 2.0
SCREENS = {"command", "reading", "editing", "web"}
BETWEEN = {"thinking", "writing"}
PLANE = 1.2


class Films:
    def __init__(self, path: Path = ASSETS) -> None:
        with gzip.open(path, "rt", encoding="utf-8") as packed:
            self.data: dict[str, Any] = json.load(packed)
        self.width, self.height, self.fps = self.data["width"], self.data["height"], self.data["fps"]

    @cached_property
    def inks(self) -> list[bytes]:
        """Blue, green, red and how solid, as Windows wants a pixel."""
        return [bytes((int(c[5:7], 16), int(c[3:5], 16), int(c[1:3], 16), 255)) for c in self.data["colors"]]


@dataclass(frozen=True)
class Picture:
    """All that a drawing depends on. Two that are equal look the same, and are drawn once."""

    body: int
    scarf: str
    hat: str = ""
    minis: tuple[tuple[int, int], ...] = ()
    plane: tuple[int, int] | None = None


@dataclass
class _Mini:
    id: str
    came: float
    left: float | None = None


@dataclass
class Player:
    """One mascot: what its chat does, and what it does by itself in between."""

    films: Films
    tool: str
    born: float
    hat: str = ""
    _chat: tuple[str, str] | None = None
    _turn: int = -1
    _act: str = "idle"
    _since: float = 0.0
    _quiet_since: float = 0.0
    _greets: tuple[str, float] | None = None
    _clicked: float = -9.0
    _plane: float = -9.0
    _minis: list[_Mini] = field(default_factory=list)
    _holds: int = 1

    def __post_init__(self) -> None:
        self._since = self._quiet_since = self.born
        self._greets = ("wave", self.born)

    @property
    def act(self) -> str:
        return self._act

    @property
    def is_resting(self) -> bool:
        return self._act == "idle" and self._greets is None and not self._minis

    @property
    def holds(self) -> float:
        """For how many seconds the last picture stays as it is, a second at most."""
        return 1 / self.films.fps if self._minis else self._holds / self.films.fps

    def follow(self, chat: Chat | None, now: float) -> None:
        if chat is None:
            if self._chat is not None or self._act != "idle":
                self._chat, self._turn, self._minis = None, -1, []
                self._begin("idle", now)
            return
        is_other = chat.key != self._chat
        if is_other:
            self._chat, self._minis = chat.key, []
        lingers = not is_other and self._act in SCREENS and chat.act in BETWEEN and now - self._since < LINGERS
        if is_other or (chat.turn != self._turn and not lingers):
            self._turn = chat.turn
            # What another chat finished a while ago is no reason to hop now.
            is_old = is_other and chat.act in self.films.data["lasts"] and now - chat.heard_at > 3
            self._begin("idle" if is_old else chat.act, now)
        for mini in self._minis:
            if mini.left is None and mini.id not in chat.agents:
                mini.left = now
        for one in chat.agents:
            if not any(mini.id == one and mini.left is None for mini in self._minis):
                self._minis.append(_Mini(one, now))
                self._plane = now

    def _begin(self, act: str, now: float) -> None:
        self._act, self._since, self._quiet_since = act, now, now
        if act != "idle":
            self._greets = None

    def click(self, now: float) -> None:
        """A click gets a wave, and a second one soon after, hearts."""
        self._greets = ("love" if now - self._clicked < 1.5 else "wave", now)
        self._clicked = self._quiet_since = now

    def picture(self, now: float) -> Picture:
        data = self.films.data
        lasts, fps = data["lasts"], self.films.fps
        if self._greets and now - self._greets[1] >= lasts[self._greets[0]]:
            self._greets = None
        if self._act in lasts and now - self._since >= lasts[self._act]:
            self._begin("idle", now)
        act, since = self._greets or (self._act, self._since)
        if act == "idle" and now - self._quiet_since > SLEEPS_AFTER:
            act, since = "sleep", self._quiet_since + SLEEPS_AFTER
        film = data["films"][self.tool][act]
        # A little more than nothing, or a picture shows twice where the clock falls a hair short.
        at = int((now - since) * fps + 1e-6)
        body = film[at % len(film)]
        self._holds = 1
        while self._holds < fps and film[(at + self._holds) % len(film)] == body:
            self._holds += 1
        self._minis = [m for m in self._minis if m.left is None or now - m.left < 1.0]
        small = data["minis"][self.tool]
        minis = []
        for place, mini in zip(data["miniAt"], self._minis):
            if mini.left is not None:
                reel, at = small["goes"], int((now - mini.left) * fps)
            elif now - mini.came < 0.6:
                reel, at = small["comes"], int((now - mini.came) * fps)
            else:
                reel, at = small["works"], int((now - mini.came - 0.6) * fps) % len(small["works"])
            minis.append((reel[min(at, len(reel) - 1)], place - data["miniAt"][0]))
        plane = None
        if minis and now - self._plane < PLANE:
            part = (now - self._plane) / PLANE
            start, end = data["home"] - 2, data["miniAt"][len(minis) - 1] + 4
            plane = (round(start + (end - start) * part), round(self.films.height - 14 - 40 * part * (1 - part) + part * 4))
        return Picture(body, scarf_for(self._chat[1]) if self._chat else data["scarves"][0], self.hat, tuple(minis), plane)


class Painter:
    """Turns pictures into pixels, each only once while it is still in use."""

    KEEPS = 96

    def __init__(self, films: Films, scale: int) -> None:
        self.films, self.scale = films, scale
        self.width, self.height = films.width * scale, films.height * scale
        self._done: OrderedDict[Picture, bytes] = OrderedDict()

    def pixels(self, picture: Picture) -> bytes:
        done = self._done.get(picture)
        if done is None:
            done = self._done[picture] = self._paint(picture)
            if len(self._done) > self.KEEPS:
                self._done.popitem(last=False)
        else:
            self._done.move_to_end(picture)
        return done

    def _paint(self, picture: Picture) -> bytes:
        data = self.films.data
        out = bytearray(self.width * self.height * 4)
        scarf = bytes((int(picture.scarf[5:7], 16), int(picture.scarf[3:5], 16), int(picture.scarf[1:3], 16), 255))
        for one, across in picture.minis:
            self._lay(out, data["pictures"][one][1:], across, 0, scarf)
        if picture.plane:
            x, y = picture.plane
            for dx, dy, w in ((0, 0, 5), (2, -1, 3), (2, 1, 2)):
                self._box(out, x + dx, y + dy, w, 1, b"\xff\xff\xff\xff")
        body = data["pictures"][picture.body]
        self._lay(out, body[1:], 0, 0, scarf)
        hat = data["hats"].get(picture.hat)
        if hat and body[0]:
            self._lay(out, hat["rects"], body[0][0], body[0][1], scarf)
        return bytes(out)

    def _lay(self, out: bytearray, rects: list[int], across: int, down: int, scarf: bytes) -> None:
        inks = self.films.inks
        for i in range(0, len(rects), 5):
            x, y, w, h, ink = rects[i : i + 5]
            self._box(out, x + across, y + down, w, h, inks[ink] if ink else scarf)

    def _box(self, out: bytearray, x: int, y: int, w: int, h: int, ink: bytes) -> None:
        s, films = self.scale, self.films
        left, right = max(0, x), min(films.width, x + w)
        if left >= right:
            return
        line = ink * ((right - left) * s)
        for row in range(max(0, y) * s, min(films.height, y + h) * s):
            at = (row * self.width + left * s) * 4
            out[at : at + len(line)] = line
