"""As much of Windows' UI Automation as it takes to find a box on the screen, with nothing to install.

These are COM calls by their place in each interface's table, as `UIAutomationClient.h` has them.
"""

from __future__ import annotations

import ctypes
from collections.abc import Iterator
from ctypes import POINTER, byref, c_int, c_long, c_ushort, c_void_p, wintypes

ole32 = ctypes.OleDLL("ole32")
oleaut32 = ctypes.WinDLL("oleaut32")
oleaut32.SysAllocString.restype = c_void_p
oleaut32.SysAllocString.argtypes = [wintypes.LPCWSTR]
oleaut32.SysFreeString.argtypes = [c_void_p]
oleaut32.SafeArrayAccessData.argtypes = [c_void_p, POINTER(c_void_p)]
oleaut32.SafeArrayGetUBound.argtypes = [c_void_p, ctypes.c_uint, POINTER(c_long)]
oleaut32.SafeArrayUnaccessData.argtypes = [c_void_p]
oleaut32.SafeArrayDestroy.argtypes = [c_void_p]


class GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class VARIANT(ctypes.Structure):
    _fields_ = [("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort), ("value", c_void_p), ("rest", c_void_p)]


CLIENT = "{FF48DBA4-60EF-4201-AA87-54103EEF594E}"
IUIAUTOMATION = "{30CBE57D-D9D0-452A-AB13-7AC5AC4825EE}"
VT_I4, VT_BSTR = 3, 8
DESCENDANTS = 4
# Properties
CONTROL_TYPE, NAME = 30003, 30005
# Kinds of things
BUTTON, EDIT = 50000, 50004
# How a condition compares. Only a name can be looked up by a part of it.
EXACTLY, ANY_CASE, CONTAINS = 0, 1, 2


def _guid(text: str) -> GUID:
    guid = GUID()
    ole32.CLSIDFromString(ctypes.c_wchar_p(text), byref(guid))
    return guid


class Com:
    """An interface pointer, given back when nobody holds it any more."""

    __slots__ = ("ptr",)

    def __init__(self, ptr: int | None) -> None:
        self.ptr = ptr

    def __bool__(self) -> bool:
        return bool(self.ptr)

    def call(self, index: int, types: tuple, *args: object) -> None:
        """Raises OSError if it comes to nothing, such as when what it is about is gone."""
        table = ctypes.cast(self.ptr, POINTER(POINTER(c_void_p)))[0]
        ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *types)(table[index])(self.ptr, *args)

    def get(self, index: int, types: tuple = (), *args: object) -> Com:
        out = c_void_p()
        self.call(index, (*types, POINTER(c_void_p)), *args, byref(out))
        return Com(out.value)

    def __del__(self) -> None:
        if self.ptr:
            table = ctypes.cast(self.ptr, POINTER(POINTER(c_void_p)))[0]
            ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(table[2])(self.ptr)
            self.ptr = None


class Element(Com):
    __slots__ = ()

    def rect(self) -> tuple[int, int, int, int]:
        out = wintypes.RECT()
        self.call(43, (POINTER(wintypes.RECT),), byref(out))
        return out.left, out.top, out.right, out.bottom

    def is_offscreen(self) -> bool:
        out = wintypes.BOOL()
        self.call(38, (POINTER(wintypes.BOOL),), byref(out))
        return bool(out.value)

    def control_type(self) -> int:
        out = c_int()
        self.call(21, (POINTER(c_int),), byref(out))
        return out.value

    def text(self, index: int) -> str:
        out = c_void_p()
        self.call(index, (POINTER(c_void_p),), byref(out))
        try:
            return ctypes.wstring_at(out.value) if out.value else ""
        finally:
            oleaut32.SysFreeString(out)

    def name(self) -> str:
        return self.text(23)

    def class_name(self) -> str:
        return self.text(30)

    def id(self) -> str:
        return self.text(29)

    def runtime_id(self) -> str:
        """The same for as long as the thing is there."""
        array = c_void_p()
        self.call(4, (POINTER(c_void_p),), byref(array))
        if not array.value:
            return ""
        try:
            data, last = c_void_p(), c_long()
            oleaut32.SafeArrayGetUBound(array, 1, byref(last))
            oleaut32.SafeArrayAccessData(array, byref(data))
            numbers = ctypes.cast(data, POINTER(c_int))[: last.value + 1]
            oleaut32.SafeArrayUnaccessData(array)
            return ".".join(map(str, numbers))
        finally:
            oleaut32.SafeArrayDestroy(array)

    def find_all(self, condition: Com) -> Iterator[Element]:
        found = self.get(6, (c_int, c_void_p), DESCENDANTS, condition.ptr)
        if not found:
            return
        count = c_int()
        found.call(3, (POINTER(c_int),), byref(count))
        for i in range(count.value):
            yield Element._of(found.get(4, (c_int,), i))

    @staticmethod
    def _of(com: Com) -> Element:
        element = Element(com.ptr)
        com.ptr = None
        return element


class Automation(Com):
    """For the thread that makes it, and no other."""

    __slots__ = ()

    def __init__(self) -> None:
        ole32.CoInitializeEx(None, 0)
        out = c_void_p()
        ole32.CoCreateInstance(byref(_guid(CLIENT)), None, 1, byref(_guid(IUIAUTOMATION)), byref(out))
        super().__init__(out.value)

    def window(self, handle: int) -> Element:
        return Element._of(self.get(6, (c_void_p,), handle))

    def focused(self) -> Element:
        return Element._of(self.get(8))

    def parent(self, element: Element) -> Element:
        walker = self.get(16)
        return Element._of(walker.get(3, (c_void_p,), element.ptr))

    def kind(self, control_type: int) -> Com:
        return self.get(23, (c_int, VARIANT), CONTROL_TYPE, VARIANT(vt=VT_I4, value=control_type))

    def where(self, prop: int, text: str, how: int = EXACTLY) -> Com:
        bstr = oleaut32.SysAllocString(text)
        try:
            return self.get(24, (c_int, VARIANT, c_int), prop, VARIANT(vt=VT_BSTR, value=bstr), how)
        finally:
            oleaut32.SysFreeString(bstr)
