"""The windows the mascots are drawn in: see-through, never in the taskbar, and never taking the keys from anybody.

One stands right above the app's own window and not above everything, so whatever covers the chat covers it too.
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable
from ctypes import POINTER, byref, wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
WINEVENT = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG, wintypes.DWORD, wintypes.DWORD)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("proc", WNDPROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("icon", wintypes.HICON), ("cursor", wintypes.HANDLE), ("brush", wintypes.HBRUSH), ("menu", wintypes.LPCWSTR), ("name", wintypes.LPCWSTR)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG), ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("compression", wintypes.DWORD), ("image", wintypes.DWORD), ("x", wintypes.LONG), ("y", wintypes.LONG), ("used", wintypes.DWORD), ("important", wintypes.DWORD), ("colors", wintypes.DWORD * 3)]


class BLEND(ctypes.Structure):
    _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_ubyte)]


class TRACK(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("flags", wintypes.DWORD), ("window", wintypes.HWND), ("time", wintypes.DWORD)]


def _declare(library: ctypes.WinDLL, name: str, result: object, *args: object) -> None:
    function = getattr(library, name)
    function.restype, function.argtypes = result, list(args)


_H, _I, _U = wintypes.HANDLE, ctypes.c_int, wintypes.UINT
_declare(kernel32, "GetModuleHandleW", wintypes.HMODULE, wintypes.LPCWSTR)
_declare(user32, "DefWindowProcW", LRESULT, _H, _U, wintypes.WPARAM, wintypes.LPARAM)
_declare(user32, "RegisterClassW", wintypes.ATOM, POINTER(WNDCLASS))
_declare(user32, "CreateWindowExW", _H, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, _I, _I, _I, _I, _H, _H, _H, ctypes.c_void_p)
_declare(user32, "DestroyWindow", wintypes.BOOL, _H)
_declare(user32, "ShowWindow", wintypes.BOOL, _H, _I)
_declare(user32, "SetWindowPos", wintypes.BOOL, _H, _H, _I, _I, _I, _I, _U)
_declare(user32, "GetWindow", _H, _H, _U)
_declare(user32, "GetDC", _H, _H)
_declare(user32, "ReleaseDC", _I, _H, _H)
_declare(user32, "UpdateLayeredWindow", wintypes.BOOL, _H, _H, POINTER(wintypes.POINT), POINTER(wintypes.SIZE), _H, POINTER(wintypes.POINT), wintypes.DWORD, POINTER(BLEND), wintypes.DWORD)
_declare(user32, "LoadCursorW", _H, _H, ctypes.c_void_p)
_declare(user32, "SetCapture", _H, _H)
_declare(user32, "GetDpiForWindow", _U, _H)
_declare(user32, "CreatePopupMenu", _H)
_declare(user32, "AppendMenuW", wintypes.BOOL, _H, _U, ctypes.c_size_t, wintypes.LPCWSTR)
_declare(user32, "TrackPopupMenu", _I, _H, _U, _I, _I, _I, _H, ctypes.c_void_p)
_declare(user32, "DestroyMenu", wintypes.BOOL, _H)
_declare(user32, "SetForegroundWindow", wintypes.BOOL, _H)
_declare(user32, "GetForegroundWindow", _H)
_declare(user32, "SetWinEventHook", _H, wintypes.DWORD, wintypes.DWORD, _H, WINEVENT, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD)
_declare(user32, "UnhookWinEvent", wintypes.BOOL, _H)
_declare(user32, "GetWindowThreadProcessId", wintypes.DWORD, _H, POINTER(wintypes.DWORD))
_declare(user32, "MsgWaitForMultipleObjectsEx", wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD)
_declare(user32, "FillRect", _I, _H, POINTER(wintypes.RECT), _H)
_declare(user32, "DrawTextW", _I, _H, wintypes.LPCWSTR, _I, POINTER(wintypes.RECT), _U)
_declare(gdi32, "CreateCompatibleDC", _H, _H)
_declare(gdi32, "DeleteDC", wintypes.BOOL, _H)
_declare(gdi32, "CreateDIBSection", _H, _H, POINTER(BITMAPINFO), _U, POINTER(ctypes.c_void_p), _H, wintypes.DWORD)
_declare(gdi32, "SelectObject", _H, _H, _H)
_declare(gdi32, "DeleteObject", wintypes.BOOL, _H)
_declare(gdi32, "CreateSolidBrush", _H, wintypes.COLORREF)
_declare(gdi32, "CreateFontW", _H, *([_I] * 5), *([wintypes.DWORD] * 8), wintypes.LPCWSTR)
_declare(gdi32, "SetTextColor", wintypes.COLORREF, _H, wintypes.COLORREF)
_declare(gdi32, "SetBkMode", _I, _H, _I)

SWP_KEEP = 0x0001 | 0x0002 | 0x0010  # size, place, no activating
CLASS = "BusySparkMascot"


class Surface:
    """Pixels of a certain size that Windows can put on the screen."""

    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        info = BITMAPINFO(size=40, width=width, height=-height, planes=1, bits=32)
        self.bits = ctypes.c_void_p()
        self.dc = gdi32.CreateCompatibleDC(None)
        self.bitmap = gdi32.CreateDIBSection(self.dc, byref(info), 0, byref(self.bits), None, 0)
        self._before = gdi32.SelectObject(self.dc, self.bitmap)

    def fill(self, pixels: bytes) -> None:
        ctypes.memmove(self.bits, pixels, len(pixels))

    def close(self) -> None:
        gdi32.SelectObject(self.dc, self._before)
        gdi32.DeleteObject(self.bitmap)
        gdi32.DeleteDC(self.dc)


class Sprite:
    """One see-through window. `on(what, x, y)` hears the mouse, in pixels of the window."""

    _all: dict[int, Sprite] = {}
    _is_registered = False

    def __init__(self, width: int, height: int, on: Callable[[str, int, int], None] | None = None) -> None:
        if not Sprite._is_registered:
            cursor = user32.LoadCursorW(None, ctypes.c_void_p(32649))
            made = WNDCLASS(proc=_PROC, instance=kernel32.GetModuleHandleW(None), cursor=cursor, name=CLASS)
            if not user32.RegisterClassW(byref(made)):
                raise ctypes.WinError(ctypes.get_last_error())
            Sprite._is_registered = True
        # Layered, a tool window, never active; and where it hears nothing, clicks go through it.
        style = 0x00080000 | 0x00000080 | 0x08000000 | (0 if on else 0x20)
        self.handle = user32.CreateWindowExW(style, CLASS, "Busy Spark", 0x80000000, 0, 0, width, height, None, None, kernel32.GetModuleHandleW(None), None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        self.surface = Surface(width, height)
        self.on = on
        self.at: tuple[int, int] | None = None
        self.is_shown = self.is_tracked = False
        Sprite._all[self.handle] = self

    def show(self, x: int, y: int, over: int, pixels: bytes | None = None) -> None:
        """Puts it there, right above the window it belongs to, with a new picture if there is one."""
        if pixels is not None:
            self.surface.fill(pixels)
        if pixels is not None or self.at != (x, y):
            size, origin, place = wintypes.SIZE(self.surface.width, self.surface.height), wintypes.POINT(0, 0), wintypes.POINT(x, y)
            user32.UpdateLayeredWindow(self.handle, None, byref(place), byref(size), self.surface.dc, byref(origin), 0, byref(BLEND(0, 0, 255, 1)), 2)
            self.at = (x, y)
        if not self.is_shown:
            user32.ShowWindow(self.handle, 4)
            self.is_shown = True
        self.stack(over)

    def stack(self, over: int) -> None:
        below = user32.GetWindow(self.handle, 2)
        while below in Sprite._all:
            below = user32.GetWindow(below, 2)
        if below != over:
            above = user32.GetWindow(over, 3)
            if above != self.handle:
                user32.SetWindowPos(self.handle, above, 0, 0, 0, 0, SWP_KEEP)

    def hide(self) -> None:
        if self.is_shown:
            user32.ShowWindow(self.handle, 0)
            self.is_shown = False

    def close(self) -> None:
        Sprite._all.pop(self.handle, None)
        user32.DestroyWindow(self.handle)
        self.surface.close()


_MOUSE = {0x0201: "down", 0x0202: "up", 0x0200: "move", 0x0205: "menu", 0x02A3: "leave"}


@WNDPROC
def _PROC(handle: int, message: int, w: int, l: int) -> int:
    if message == 0x0021:  # a click must not take the keys from the chat
        return 3
    sprite = Sprite._all.get(handle)
    what = _MOUSE.get(message)
    if sprite is not None and sprite.on is not None and what is not None:
        if what == "leave":
            sprite.is_tracked = False
        elif not sprite.is_tracked:
            sprite.is_tracked = True
            user32.TrackMouseEvent(byref(TRACK(ctypes.sizeof(TRACK), 2, handle, 0)))
        if what == "down":
            user32.SetCapture(handle)
        elif what == "up":
            user32.ReleaseCapture()
        sprite.on(what, ctypes.c_short(l & 0xFFFF).value, ctypes.c_short((l >> 16) & 0xFFFF).value)
        return 0
    return user32.DefWindowProcW(handle, message, w, l)


def label(text: str, tint: str, dpi: int) -> tuple[int, int, bytes]:
    """A small name tag: its size and pixels."""
    size = lambda n: round(n * dpi / 96)  # noqa: E731
    color = lambda c: int(c[5:7] + c[3:5] + c[1:3], 16)  # noqa: E731
    font = gdi32.CreateFontW(-size(12), 0, 0, 0, 600, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
    probe = Surface(1, 1)
    gdi32.SelectObject(probe.dc, font)
    rect = wintypes.RECT(0, 0, 0, 0)
    user32.DrawTextW(probe.dc, text, -1, byref(rect), 0x400 | 0x20 | 0x800)
    probe.close()
    width, height = rect.right + size(18), rect.bottom + size(8)
    surface = Surface(width, height)
    back, edge = gdi32.CreateSolidBrush(color("#1b1d21")), gdi32.CreateSolidBrush(color(tint))
    user32.FillRect(surface.dc, byref(wintypes.RECT(0, 0, width, height)), back)
    user32.FillRect(surface.dc, byref(wintypes.RECT(0, 0, size(3), height)), edge)
    before = gdi32.SelectObject(surface.dc, font)
    gdi32.SetTextColor(surface.dc, color("#f1ede4"))
    gdi32.SetBkMode(surface.dc, 1)
    user32.DrawTextW(surface.dc, text, -1, byref(wintypes.RECT(size(10), 0, width, height)), 0x20 | 0x4 | 0x800)
    gdi32.GdiFlush()
    pixels = bytearray(ctypes.string_at(surface.bits, width * height * 4))
    # Windows' text leaves holes in how solid it is.
    pixels[3::4] = b"\xff" * (width * height)
    gdi32.SelectObject(surface.dc, before)
    surface.close()
    for thing in (font, back, edge):
        gdi32.DeleteObject(thing)
    return width, height, bytes(pixels)


def ask_menu(handle: int, rows: list[tuple[str, str] | None]) -> str:
    """Shows a menu at the pointer: rows of (id, words), None for a line. Answers the id picked, or ""."""
    menu = user32.CreatePopupMenu()
    for i, row in enumerate(rows, 1):
        user32.AppendMenuW(menu, 0x800 if row is None else 0, i, None if row is None else row[1])
    point = wintypes.POINT()
    user32.GetCursorPos(byref(point))
    front = user32.GetForegroundWindow()
    user32.SetForegroundWindow(handle)
    picked = user32.TrackPopupMenu(menu, 0x100 | 0x2 | 0x20, point.x, point.y, 0, handle, None)
    user32.DestroyMenu(menu)
    if front:
        user32.SetForegroundWindow(front)
    row = rows[picked - 1] if picked else None
    return row[0] if row else ""


class Watch:
    """Hears from Windows itself when an app's window moves or comes to the front, so nobody has to keep looking."""

    def __init__(self, moved: Callable[[int], None]) -> None:
        self._hooks: dict[int, list[int]] = {}
        self._heard = WINEVENT(lambda _h, event, window, thing, _c, _t, _m: moved(window) if window and thing == 0 else None)

    def follow(self, windows: set[int]) -> None:
        for gone in self._hooks.keys() - windows:
            for hook in self._hooks.pop(gone):
                user32.UnhookWinEvent(hook)
        for window in windows - self._hooks.keys():
            pid = wintypes.DWORD()
            thread = user32.GetWindowThreadProcessId(window, byref(pid))
            self._hooks[window] = [user32.SetWinEventHook(event, event, None, self._heard, pid.value, thread, 0) for event in (0x0003, 0x800B)]


def waker() -> Callable[[], None]:
    """Something any thread may call to end this one's `pump`."""
    thread = kernel32.GetCurrentThreadId()
    return lambda: user32.PostThreadMessageW(thread, 0, 0, 0) and None


def pump(wait_ms: int) -> None:
    """Sleeps until something comes in or the time is up, and hands on what came."""
    user32.MsgWaitForMultipleObjectsEx(0, None, wait_ms, 0x1CFF, 0x4)
    message = wintypes.MSG()
    while user32.PeekMessageW(byref(message), None, 0, 0, 1):
        user32.TranslateMessage(byref(message))
        user32.DispatchMessageW(byref(message))
