"""What Copilot and Antigravity run at every step: `python hook.py --tool copilot --event Stop`, its details on stdin.

It must never hold an agent up or change what it does. So it says `{}` whatever happens, waits for nobody
longer than a blink, and passes on only the kind of thing that happened (see busy_spark/acts.py).
"""

from __future__ import annotations

import json
import os
import socket
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATIENCE = 0.25


def homes() -> list[Path]:
    """Where the companion leaves word of itself. Inside WSL that is in the Windows user's home."""
    named = os.environ.get("BUSY_SPARK_HOME")
    if named:
        return [Path(named)]
    found = [Path.home() / ".busy-spark"]
    if os.environ.get("WSL_DISTRO_NAME"):
        found = [p for p in Path("/mnt/c/Users").glob("*/.busy-spark") if p.is_dir()] + found
    return found


def _version() -> str:
    from busy_spark import __version__

    return __version__


def _number(version: object) -> tuple[int, ...]:
    return tuple(int(part) for part in str(version or "0").split(".") if part.isdigit())


def tell(home: Path, news: dict) -> bool:
    try:
        there = json.loads((home / "companion.json").read_text(encoding="utf-8"))
        if _number(there.get("version")) < _number(_version()):
            # One from before an update. It goes when this file is gone, and the new one comes.
            (home / "companion.json").unlink()
            return False
        with socket.create_connection(("127.0.0.1", int(there["port"])), timeout=PATIENCE) as line:
            line.sendall(json.dumps({**news, "token": there["token"]}).encode() + b"\n")
            line.settimeout(PATIENCE)
            return line.recv(2) == b"ok"
    except (OSError, ValueError, KeyError):
        return False


def leave_note(home: Path, news: dict) -> None:
    """For a companion that is only just starting, or that cannot be reached from in here."""
    spool = home / "spool"
    spool.mkdir(parents=True, exist_ok=True)
    name = f"{time.time_ns()}-{os.getpid()}"
    (spool / f"{name}.tmp").write_text(json.dumps(news), encoding="utf-8")
    os.replace(spool / f"{name}.tmp", spool / f"{name}.json")


def wake(home: Path) -> None:
    if os.name != "nt" or os.environ.get("BUSY_SPARK_NO_WAKE"):
        return
    import subprocess

    python = Path(sys.executable).with_name("pythonw.exe")
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_BREAKAWAY_FROM_JOB
    args = [str(python if python.exists() else sys.executable), "-B", "-m", "busy_spark"]
    # Not run in its own folder: that belongs to the app it came with, which could not replace it then.
    quiet = {"cwd": home, "env": {**os.environ, "PYTHONPATH": str(HERE)}, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    try:
        subprocess.Popen(args, creationflags=flags, **quiet)
    except OSError:
        # Some hosts let nothing out of their job.
        subprocess.Popen(args, creationflags=flags & ~subprocess.CREATE_BREAKAWAY_FROM_JOB, **quiet)


def main(args: list[str]) -> None:
    sys.path.insert(0, str(HERE))
    from busy_spark.acts import news_from

    given = dict(zip(args[::2], args[1::2]))
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") or "{}")
    news = news_from(given.get("--tool", ""), given.get("--event", ""), payload, given.get("--app", "")) if isinstance(payload, dict) else None
    if news is None:
        return
    places = homes()
    if any(tell(home, news) for home in places):
        return
    leave_note(places[0], news)
    # Sent away by hand, it stays away until it is called.
    if not (places[0] / "off").exists():
        wake(places[0])


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception:  # noqa: BLE001 - an agent must never notice
        pass
    print("{}")
