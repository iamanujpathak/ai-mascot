"""Finds the chat boxes that are on the screen, wherever each app puts them: side bar, editor or a window of its own."""

from __future__ import annotations

import ctypes
import threading
import time
from collections.abc import Callable, Iterator
from ctypes import wintypes
from dataclasses import dataclass, replace
from pathlib import PureWindowsPath

from . import uia
from .linker import Box, ChatKey

user32 = ctypes.WinDLL("user32")
kernel32 = ctypes.WinDLL("kernel32")
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.IsWindowVisible.argtypes = user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [ENUM, wintypes.LPARAM]


@dataclass(frozen=True)
class Site:
    """How one app marks its chat box."""

    app: str
    tool: str
    mark: str
    """The id, or a class, of the box a few steps around the place to write in. Only such places can be looked up."""
    place: str = ""
    """What the place to write in is called, unless it is a plain text box."""


# To support another app, say here how its chat box is marked, and give it hooks in scripts/install.py.
# `python -m busy_spark --look` lists what is found.
_COPILOT = Site("vscode", "copilot", mark="interactive-input-part")
_COMPOSER = "antigravity.agentSidePanelInputBox"
SITES: dict[str, Site] = {
    "code.exe": _COPILOT,
    "code - insiders.exe": _COPILOT,
    "antigravity.exe": Site("antigravity", "gemini", _COMPOSER, "Message input"),
    "antigravity ide.exe": Site("antigravity-ide", "gemini", _COMPOSER, "Message input"),
}

# Too small to be a chat box somebody could write in.
LEAST_WIDTH = 160
# Titles stand in the tab bar or in the head of a panel, so nothing further down is one.
HEAD = 170
STEPS_UP = 9
LISTS = {50007, 50008, 50023, 50024, 50029}
# Reading where a known box is costs next to nothing. Looking through a whole window costs that app some 30 ms,
# so that is only done when something changed, and otherwise now and then.
GLANCE_FRONT = 0.2
GLANCE_BEHIND = 1.0
GLANCE_NOBODY = 3.0
SEARCH_FRONT = 5.0
SEARCH_BEHIND = 30.0
# An app only sets its tree up once somebody asked for it, so the first look finds nothing and the next follows soon.
# With no chat box in sight it asks less and less often, until there is news or the window comes to the front.
SEARCH_NONE = 0.8
SEARCH_NONE_MOST = 20.0


def window_rect(handle: int) -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    user32.GetWindowRect(handle, ctypes.byref(rect))
    return rect.left, rect.top, rect.right, rect.bottom


def _exe_of(handle: int, known: dict[int, str]) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    if pid.value not in known:
        name = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        process = kernel32.OpenProcess(0x1000, False, pid.value)
        if process:
            kernel32.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size))
            kernel32.CloseHandle(process)
        known[pid.value] = PureWindowsPath(name.value).name.lower()
    return known[pid.value]


def host_windows(known: dict[int, str]) -> dict[int, Site]:
    """The windows of apps we know that are open and not minimized."""
    found: dict[int, Site] = {}
    name = ctypes.create_unicode_buffer(64)

    @ENUM
    def look(handle: int, _: int) -> bool:
        if user32.IsWindowVisible(handle) and not user32.IsIconic(handle):
            user32.GetClassNameW(handle, name, 64)
            if name.value.startswith("Chrome_WidgetWin"):
                site = SITES.get(_exe_of(handle, known))
                if site is not None:
                    found[handle] = site
        return True

    user32.EnumWindows(look, 0)
    return found


@dataclass
class _Window:
    site: Site
    rect: tuple[int, int, int, int] = (0, 0, 0, 0)
    searched: float = -1e9
    patience: float = SEARCH_NONE
    boxes: list[tuple[uia.Element, Box]] = None  # type: ignore[assignment]


class Finder(threading.Thread):
    """Looks for boxes on a thread of its own, as an app that hangs would hold it up."""

    def __init__(self, titles: Callable[[], dict[ChatKey, str]]) -> None:
        super().__init__(daemon=True, name="finder")
        self._titles = titles
        self._stop_asked = threading.Event()
        self._lock = threading.Lock()
        self._boxes: list[Box] = []
        self.trouble = ""
        self.hosts = 0
        """How many windows there are that could have a chat box."""
        self._wait = 0.0
        self._front: int | None = None
        self._is_called = False
        self.on_change: Callable[[], None] = lambda: None

    def boxes(self) -> list[Box]:
        with self._lock:
            return list(self._boxes)

    def call(self) -> None:
        """Somebody uses a chat right now, so there must be a box."""
        if not self.boxes():
            self._is_called = True

    def stop(self) -> None:
        self._stop_asked.set()

    def run(self) -> None:
        automation = uia.Automation()
        windows: dict[int, _Window] = {}
        known: dict[int, str] = {}
        while not self._stop_asked.wait(self._wait):
            try:
                boxes = self.look(automation, windows, known)
            except OSError as trouble:
                self.trouble, self._wait = str(trouble), GLANCE_BEHIND
                continue
            with self._lock:
                is_new, self._boxes = boxes != self._boxes, boxes
            if is_new:
                self.on_change()

    def look(self, automation: uia.Automation, windows: dict[int, _Window], known: dict[int, str]) -> list[Box]:
        here = host_windows(known)
        for gone in windows.keys() - here.keys():
            del windows[gone]
        front = user32.GetForegroundWindow()
        self.hosts = len(here)
        self._wait = GLANCE_FRONT if front in here else GLANCE_BEHIND if here else GLANCE_NOBODY
        now = time.monotonic()
        boxes: list[Box] = []
        for handle, site in here.items():
            window = windows.setdefault(handle, _Window(site, boxes=[]))
            rect = window_rect(handle)
            waits = SEARCH_FRONT if handle == front else SEARCH_BEHIND
            is_resized = (rect[2] - rect[0], rect[3] - rect[1]) != (window.rect[2] - window.rect[0], window.rect[3] - window.rect[1])
            if not window.boxes:
                waits = window.patience
            # Coming to the front is a good moment: whatever it shows may be new.
            is_called = self._is_called or (handle == front and front != self._front)
            is_due = now - window.searched > waits or is_resized or (is_called and now - window.searched > 1)
            window.rect = rect
            if not is_due:
                try:
                    window.boxes = [(element, self._moved(element, box)) for element, box in window.boxes]
                    if any(box.right - box.left < LEAST_WIDTH for _, box in window.boxes):
                        is_due = True
                except OSError:
                    is_due = True
            if is_due:
                window.searched = now
                try:
                    window.boxes = self._search(automation, handle, site, rect)
                except OSError as trouble:
                    self.trouble, window.boxes = str(trouble), []
                window.patience = SEARCH_NONE if window.boxes or is_called else min(SEARCH_NONE_MOST, window.patience * 1.5)
            boxes += [box for _, box in window.boxes]
        self._front, self._is_called = front, False
        return self._with_keys(automation, boxes, front)

    @staticmethod
    def _moved(element: uia.Element, box: Box) -> Box:
        left, top, right, bottom = element.rect()
        return replace(box, left=left, top=top, right=right, bottom=bottom, has_keys=False)

    def _search(self, automation: uia.Automation, handle: int, site: Site, rect: tuple[int, int, int, int]) -> list[tuple[uia.Element, Box]]:
        root = automation.window(handle)
        found = []
        for element in self._candidates(automation, root, site):
            left, top, right, bottom = element.rect()
            is_seen = right - left >= LEAST_WIDTH and bottom > top and left >= rect[0] - 8 and right <= rect[2] + 8 and bottom <= rect[3] + 8
            if is_seen and not element.is_offscreen():
                keeps = self._others(automation, element, right) if site.app == "vscode" else 0
                found.append((element, Box(f"{handle}:{element.runtime_id()}", site.app, site.tool, handle, left, top, right, bottom, keeps=keeps)))
        if not found:
            return found
        over = self._titles_over(automation, root, site, rect, [box for _, box in found])
        return [(element, replace(box, titles=frozenset(over.get(box.key, ())))) for element, box in found]

    @staticmethod
    def _candidates(automation: uia.Automation, root: uia.Element, site: Site) -> Iterator[uia.Element]:
        for place in root.find_all(automation.where(uia.NAME, site.place) if site.place else automation.kind(uia.EDIT)):
            around = place
            for _ in range(STEPS_UP):
                around = automation.parent(around)
                if not around:
                    break
                if around.id() == site.mark or site.mark in around.class_name():
                    yield around
                    break

    @staticmethod
    def _others(automation: uia.Automation, element: uia.Element, right: int) -> int:
        """VS Code has a pet of its own that may be on this box. Nobody stands on anybody."""
        keeps = 0
        for button in element.find_all(automation.kind(uia.BUTTON)):
            left, _, end, _ = button.rect()
            if end > left and "chat-pet-button" in button.class_name():
                keeps = max(keeps, right - left)
        return keeps

    def _titles_over(self, automation: uia.Automation, root: uia.Element, site: Site, rect: tuple[int, int, int, int], boxes: list[Box]) -> dict[str, set[ChatKey]]:
        over: dict[str, set[ChatKey]] = {}
        for chat, title in self._titles().items():
            if chat[0] != site.app or len(title) < 4:
                continue
            # A tab may cut a long one short.
            for element in root.find_all(automation.where(uia.NAME, title[:24], uia.CONTAINS)):
                left, top, right, bottom = element.rect()
                if top > rect[1] + HEAD or right <= left or element.control_type() in LISTS:
                    continue
                for box in boxes:
                    if bottom <= box.top and left < box.right and right > box.left:
                        over.setdefault(box.key, set()).add(chat)
        return over

    @staticmethod
    def _with_keys(automation: uia.Automation, boxes: list[Box], front: int | None) -> list[Box]:
        mine = [box for box in boxes if box.window == front]
        if not mine:
            return boxes
        try:
            left, top, right, bottom = automation.focused().rect()
        except OSError:
            return boxes
        x, y = (left + right) // 2, (top + bottom) // 2
        return [replace(box, has_keys=box.window == front and box.left <= x <= box.right and box.top <= y <= box.bottom) for box in boxes]
