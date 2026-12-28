"""`pythonw -m busy_spark` runs the companion. With `--look` it says which chat boxes it finds, and with `--stop` it goes."""

from __future__ import annotations

import argparse
import ctypes
import sys
import time
import traceback

from .hub import home


def stop() -> None:
    """Asks a running one to go. It looks for this file, so nothing has to be ended by force."""
    (home() / "companion.json").unlink(missing_ok=True)


def look() -> None:
    from . import finder, uia

    automation, eyes = uia.Automation(), finder.Finder(dict)
    eyes.look(automation, {}, {})
    # An app only sets its tree up once somebody asked for it.
    time.sleep(1.5)
    for box in eyes.look(automation, {}, {}):
        print(f"{box.app}: {box.right - box.left}x{box.bottom - box.top} at {box.left},{box.top}{' (has the keys)' if box.has_keys else ''}")
    print(f"{eyes.hosts} window(s) of apps that may have one. {eyes.trouble}")


def main() -> int:
    parser = argparse.ArgumentParser(prog="busy_spark", description=__doc__)
    parser.add_argument("--look", action="store_true", help="say which chat boxes are found, and end")
    parser.add_argument("--stop", action="store_true", help="end the one that runs")
    parser.add_argument("--stay", action="store_true", help="do not end when no app is open")
    args = parser.parse_args()
    if sys.platform != "win32":
        print("The companion is for Windows only so far. The Claude Code mod needs none.")
        return 1
    # Real pixels, on every screen.
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    if args.stop:
        stop()
        return 0
    if args.look:
        look()
        return 0
    from .show import Show, only_one

    keep = only_one()
    if keep is None:
        return 0
    try:
        Show(stays=args.stay).run()
    except Exception:  # noqa: BLE001 - there is no window to say it in
        home().mkdir(parents=True, exist_ok=True)
        (home() / "trouble.log").write_text(traceback.format_exc(), encoding="utf-8")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
