"""Puts Busy Spark where you want it, and takes it out again. Nothing is touched that you did not name.

    python scripts/install.py --claude --vscode --antigravity     (or --all; add --dry-run to only see what it would do)
    python scripts/install.py --all --uninstall
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()
COMPANION = ROOT / "companion"
EXTENSION = ROOT / "vscode-extension"
ANTIGRAVITY = HOME / ".gemini" / "config" / "plugins" / "busy-spark"
OLDEST_CLAUDE = (2, 1, 334)
AGY_EVENTS = {"PreInvocation": False, "PreToolUse": True, "PostToolUse": True, "Stop": False}


def companion_files() -> list[tuple[Path, str]]:
    """What the companion is made of, and where each file goes."""
    files = [COMPANION / "hook.py", *sorted((COMPANION / "busy_spark").glob("*.py")), COMPANION / "busy_spark" / "assets" / "frames.json.gz"]
    return [(file, f"companion/{file.relative_to(COMPANION).as_posix()}") for file in files]


def run(command: list[str], dry_run: bool, env: dict[str, str] | None = None) -> bool:
    print("  $", subprocess.list2cmdline(command))
    return True if dry_run else subprocess.run(command, check=False, env=env).returncode == 0


# ---- Claude Code: the app, the terminal, and its panel in VS Code ----


def claude_program() -> Path | None:
    """One that knows mods. An older `claude` may come first in the PATH, while the app or VS Code brought a newer one."""
    roaming = Path(os.environ.get("APPDATA") or HOME / "AppData" / "Roaming")
    named = shutil.which("claude")
    found = [Path(named)] if named else []
    found += sorted((roaming / "Claude" / "claude-code").glob("*/claude.exe"), reverse=True)
    found += sorted((HOME / ".vscode" / "extensions").glob("anthropic.claude-code-*/resources/native-binary/claude*"), reverse=True)
    for program in found:
        try:
            said = subprocess.run([str(program), "--version"], capture_output=True, text=True, timeout=20, check=False).stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        version = re.match(r"(\d+)\.(\d+)\.(\d+)", said)
        if version and tuple(map(int, version.groups())) >= OLDEST_CLAUDE:
            return program
    return None


def claude_homes() -> list[Path]:
    """Where Claude Code keeps its plugins. The desktop app may have such a folder for each account."""
    main = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude")
    accounts = [path for path in (HOME / ".claude" / "accounts").glob("*") if path.is_dir()]
    return list(dict.fromkeys(path.resolve() for path in [HOME / ".claude", main, *accounts]))


def claude(dry_run: bool, uninstall: bool) -> bool:
    program = claude_program()
    if program is None:
        print("  No Claude Code 2.1.334 or newer was found. Update it, then run this again.")
        return False
    steps = [["uninstall", "busy-spark@ai-mascot"]] if uninstall else [["marketplace", "add", str(ROOT)], ["install", "busy-spark@ai-mascot"]]
    is_fine = True
    for home in claude_homes():
        print(f"  for {home}")
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(home)}
        is_fine = all(run([str(program), "plugin", *step], dry_run, env) for step in steps) and is_fine
    return is_fine


# ---- Copilot in VS Code ----


def build_vsix(out: Path) -> Path:
    package = json.loads((EXTENSION / "package.json").read_text(encoding="utf-8"))
    files = [(EXTENSION / name, name) for name in ("package.json", "extension.js", "copilot/plugin.json", "copilot/hooks.json", "copilot/spark.cmd")]
    # VS Code copies that folder elsewhere before it runs a hook, so all that a hook needs is in there.
    files += [(file, f"copilot/{name}") for file, name in companion_files()]
    kinds = sorted({Path(name).suffix for _, name in files} | {".vsixmanifest"})
    types = "".join(f'<Default Extension="{kind}" ContentType="application/octet-stream"/>' for kind in kinds)
    say = {key: escape(str(package[key]), {'"': "&quot;"}) for key in ("name", "displayName", "description", "version", "publisher")}
    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="{say['name']}" Version="{say['version']}" Publisher="{say['publisher']}"/>
    <DisplayName>{say['displayName']}</DisplayName>
    <Description xml:space="preserve">{say['description']}</Description>
    <Categories>Other</Categories>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="{package['engines']['vscode']}"/>
      <Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="ui"/>
    </Properties>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/></Assets>
</PackageManifest>
"""
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{package['name']}-{package['version']}.vsix"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", f'<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{types}</Types>')
        archive.writestr("extension.vsixmanifest", manifest)
        for file, name in files:
            archive.write(file, f"extension/{name}")
    return target


def vscode(dry_run: bool, uninstall: bool) -> bool:
    code = shutil.which("code")
    if uninstall:
        return bool(code) and run([code, "--uninstall-extension", "ai-mascot.busy-spark"], dry_run)
    target = ROOT / "dist" / "busy-spark.vsix" if dry_run else build_vsix(ROOT / "dist")
    print(f"  Packed {target}")
    if not code:
        print("  `code` was not found. In VS Code: Extensions, the ... menu, Install from VSIX.")
        return False
    return run([code, "--install-extension", str(target), "--force"], dry_run)


# ---- Antigravity, the app and the IDE ----


def antigravity(dry_run: bool, uninstall: bool, target: Path = ANTIGRAVITY) -> bool:
    print(f"  {'Remove' if uninstall else 'Write'} {target}")
    if dry_run:
        return True
    if target.exists():
        shutil.rmtree(target)
    if uninstall:
        return True
    for file, name in companion_files():
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, target / name)

    # Antigravity runs hooks by `cmd /c`, in this folder. That drops the first and last quote of a line with several, so a
    # command with a path in quotes never runs. A script beside it needs none.
    (target / "spark.cmd").write_text(f'@"{sys.executable}" -B "%~dp0companion\\hook.py" --tool gemini --event %1\r\n', encoding="mbcs" if os.name == "nt" else "utf-8", newline="")

    def entry(event: str) -> dict:
        return {"type": "command", "command": f".\\spark.cmd {event}", "timeout": 5}

    hooks = {event: [{"matcher": "*", "hooks": [entry(event)]}] if is_grouped else [entry(event)] for event, is_grouped in AGY_EVENTS.items()}
    (target / "hooks.json").write_text(json.dumps({"busy-spark": hooks}, indent=2), encoding="utf-8")
    about = {"name": "busy-spark", "version": "0.3.0", "description": "A small pixel mascot on each chat box that acts out what that chat is doing."}
    (target / "plugin.json").write_text(json.dumps(about, indent=2), encoding="utf-8")
    return True


def stop_companion() -> None:
    """One that runs is of the old version. It goes once this file is gone, and the next message brings the new one."""
    there = HOME / ".busy-spark" / "companion.json"
    if there.exists():
        there.unlink()
        time.sleep(2.5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    places = {"claude": ("Claude Code", claude), "vscode": ("Copilot in VS Code", vscode), "antigravity": ("Antigravity", antigravity)}
    for name, (label, _) in places.items():
        parser.add_argument(f"--{name}", action="store_true", help=label)
    parser.add_argument("--all", action="store_true", help="all of them")
    parser.add_argument("--pack", action="store_true", help="only build dist/busy-spark-*.vsix")
    parser.add_argument("--uninstall", action="store_true", help="take it out again")
    parser.add_argument("--dry-run", action="store_true", help="only say what would be done")
    args = parser.parse_args()
    if args.pack:
        print(build_vsix(ROOT / "dist"))
        return 0
    chosen = [name for name in places if args.all or getattr(args, name)]
    if not chosen:
        parser.print_help()
        return 1
    if not args.dry_run and {"vscode", "antigravity"} & set(chosen):
        stop_companion()
    is_fine = True
    for name in chosen:
        label, install = places[name]
        print(label)
        is_fine = install(args.dry_run, args.uninstall) and is_fine
    print("Done." if is_fine else "Not everything went through, see above.")
    if not args.uninstall and not args.dry_run:
        print("Restart the apps that were open.")
    return 0 if is_fine else 1


if __name__ == "__main__":
    raise SystemExit(main())
