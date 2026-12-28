"""What is installed, in a folder of its own, run just as each app runs it."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "companion"))

import install  # noqa: E402
from busy_spark.acts import news_from  # noqa: E402


@unittest.skipUnless(os.name == "nt", "as Windows runs them")
class Installed(unittest.TestCase):
    def setUp(self) -> None:
        # With a space in it, as in many a user's name.
        self.home = Path(tempfile.mkdtemp(prefix="busy spark "))
        self.env = {**os.environ, "BUSY_SPARK_HOME": str(self.home / "word"), "BUSY_SPARK_NO_WAKE": "1"}

    def tearDown(self) -> None:
        shutil.rmtree(self.home, ignore_errors=True)

    def notes(self) -> list[dict]:
        return [json.loads(note.read_text(encoding="utf-8")) for note in sorted((self.home / "word" / "spool").glob("*.json"))]

    def test_antigravity(self) -> None:
        plugin = self.home / "plugins" / "busy-spark"
        self.assertTrue(install.antigravity(False, False, plugin))
        hooks = json.loads((plugin / "hooks.json").read_text(encoding="utf-8"))["busy-spark"]
        for event, entries in hooks.items():
            command = entries[0]["hooks"][0]["command"] if "matcher" in entries[0] else entries[0]["command"]
            payload = {"conversationId": "g", "transcriptPath": "/h/.gemini/antigravity/t", "invocationNum": 0, "toolCall": {"id": "1", "name": "run_command"}}
            # Just as Go hands it on.
            done = subprocess.run(f'cmd /c "{command}"', cwd=plugin, input=json.dumps(payload).encode(), capture_output=True, env=self.env, timeout=20, check=True)
            self.assertEqual(done.stdout.strip(), b"{}", event)
        self.assertEqual([note["is"] for note in self.notes()], ["asked", "tool", "toolOver", "ended"])
        install.antigravity(False, True, plugin)
        self.assertFalse(plugin.exists())

    def test_copilot(self) -> None:
        with zipfile.ZipFile(install.build_vsix(self.home)) as archive:
            archive.extractall(self.home / "x y")
        extension = self.home / "x y" / "extension"
        package = json.loads((extension / "package.json").read_text(encoding="utf-8"))
        # VS Code runs the hooks from a copy of this one folder, so nothing beside it is there.
        plugin = self.home / "copy of it" / "1a2b"
        shutil.copytree(extension / package["contributes"]["chatPlugins"][0]["path"], plugin)
        shutil.rmtree(self.home / "x y")
        hooks = json.loads((plugin / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        # Its older engine runs them by PowerShell, and its newer one as Node hands a line to `cmd /c`.
        engines = {
            "older": lambda command: ["powershell.exe", "-ExecutionPolicy", "Bypass", "-NoProfile", "-NoLogo", "-Command", command],
            "newer": lambda command: ["cmd.exe", "/c", command],
        }
        for engine, line in engines.items():
            running = []
            for event, (entry,) in hooks.items():
                payload = {"hook_event_name": event, "session_id": engine, "tool_name": "read_file", "tool_use_id": "1", "agent_id": "a"}
                if engine == "newer":
                    payload = {"sessionId": engine, "timestamp": 1, "toolName": "view", "toolArgs": {}}
                cwd = entry["cwd"].replace("${PLUGIN_ROOT}", str(plugin))
                process = subprocess.Popen(line(entry["command"]), cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=self.env)
                assert process.stdin is not None
                process.stdin.write(json.dumps(payload).encode())
                process.stdin.close()
                running.append(process)
            for process in running:
                assert process.stdout is not None
                self.assertEqual(process.stdout.read().strip(), b"{}")
                process.stdout.close()
                process.wait(20)
            notes = [note for note in self.notes() if note["chat"] == engine]
            self.assertEqual({note["app"] for note in notes}, {"vscode"})
            self.assertEqual(sorted(note["is"] for note in notes), ["agent", "agentOver", "asked", "compacts", "ended", "opened", "tool", "toolOver"])


if __name__ == "__main__":
    unittest.main()
