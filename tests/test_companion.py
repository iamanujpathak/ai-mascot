"""The companion without a screen: what hooks say, what chats make of it, and which box gets which chat."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "companion"))

from busy_spark.acts import SCARVES, act_for_tool, news_from, scarf_for  # noqa: E402
from busy_spark.chats import Chats  # noqa: E402
from busy_spark.follow import Follower  # noqa: E402
from busy_spark.hub import Hub  # noqa: E402
from busy_spark.linker import Box, Linker  # noqa: E402
from busy_spark.player import Films, Painter, Player  # noqa: E402
from busy_spark.titles import _entry  # noqa: E402

# As VS Code's Copilot and Antigravity document and send them.
COPILOT = {"timestamp": "2026-12-28T10:00:00Z", "hook_event_name": "PreToolUse", "session_id": "c-1", "transcript_path": "C:\\x\\t.jsonl", "tool_name": "run_in_terminal", "tool_input": {"command": "echo SECRET"}, "tool_use_id": "t1"}
ANTIGRAVITY = {"conversationId": "g-1", "workspacePaths": ["/w"], "transcriptPath": "/home/me/.gemini/antigravity/transcript.jsonl", "lastUserInput": "SECRET", "toolCall": {"id": "t9", "name": "view_file", "args": {"AbsolutePath": "SECRET"}}}


def box(key: str, app: str = "vscode", **more: object) -> Box:
    return Box(key, app, "copilot" if app == "vscode" else "gemini", 1, 0, 100, 400, 200, **more)  # type: ignore[arg-type]


class Hooks(unittest.TestCase):
    def test_copilot(self) -> None:
        self.assertEqual(news_from("copilot", "preToolUse", COPILOT), {"tool": "copilot", "app": "vscode", "chat": "c-1", "is": "tool", "id": "t1", "act": "command"})
        self.assertEqual(news_from("copilot", "agentStop", COPILOT)["how"], "done")
        self.assertEqual(news_from("copilot", "subagentStart", {**COPILOT, "agent_id": "a"})["is"], "agent")

    def test_copilot_in_a_terminal_is_no_chat_of_vs_code(self) -> None:
        self.assertEqual(news_from("copilot", "preToolUse", {"sessionId": "x", "toolName": "bash"})["app"], "copilot-cli")

    def test_antigravity(self) -> None:
        self.assertEqual(news_from("gemini", "PreToolUse", ANTIGRAVITY), {"tool": "gemini", "app": "antigravity", "chat": "g-1", "is": "tool", "id": "t9", "act": "reading"})
        ide = {**ANTIGRAVITY, "transcriptPath": "C:\\Users\\me\\.gemini\\antigravity-ide\\t.jsonl"}
        self.assertEqual(news_from("gemini", "PreInvocation", {**ide, "invocationNum": 0}), {"tool": "gemini", "app": "antigravity-ide", "chat": "g-1", "is": "asked"})
        self.assertEqual(news_from("gemini", "PreInvocation", {**ide, "invocationNum": 2})["is"], "thinks")
        self.assertEqual(news_from("gemini", "Stop", {**ANTIGRAVITY, "terminationReason": "USER_CANCELED"})["how"], "idle")
        self.assertEqual(news_from("gemini", "Stop", {**ANTIGRAVITY, "terminationReason": "ERROR", "error": "RESOURCE_EXHAUSTED: quota"})["how"], "spent")

    def test_nothing_that_was_written_is_passed_on(self) -> None:
        for tool, payload in (("copilot", COPILOT), ("gemini", ANTIGRAVITY)):
            for event in ("UserPromptSubmit", "PreInvocation", "PreToolUse", "PostToolUse", "Stop"):
                self.assertNotIn("SECRET", json.dumps(news_from(tool, event, payload)))

    def test_tools(self) -> None:
        for name, act in {"run_in_terminal": "command", "read_file": "reading", "replace_string_in_file": "editing", "create_file": "editing", "fetch_webpage": "web", "grep_search": "reading", "search_web": "web", "run_command": "command", "view_file": "reading", "write_to_file": "editing", "runSubagent": "agent", "vscode_askQuestions": "waiting", "list_dir": "reading", "browser_subagent": "agent", "something": "thinking"}.items():
            self.assertEqual(act_for_tool(name), act, name)


class Minds(unittest.TestCase):
    def hear(self, chats: Chats, chat: str, what: str, now: float = 100.0, **more: object) -> str:
        heard = chats.hear({"tool": "copilot", "app": "vscode", "chat": chat, "is": what, **more}, now)
        assert heard is not None
        return heard.act

    def test_a_response(self) -> None:
        chats = Chats()
        self.assertEqual(self.hear(chats, "a", "asked"), "thinking")
        self.assertEqual(self.hear(chats, "a", "tool", id="1", act="command"), "command")
        self.assertEqual(self.hear(chats, "a", "tool", id="2", act="reading"), "reading")
        self.assertEqual(self.hear(chats, "a", "toolOver", id="2"), "command")
        self.assertEqual(self.hear(chats, "a", "toolOver", id="1"), "thinking")
        self.assertEqual(self.hear(chats, "a", "ended", how="done"), "done")

    def test_no_chat_moves_another(self) -> None:
        chats = Chats()
        self.hear(chats, "a", "asked")
        self.hear(chats, "b", "tool", id="1", act="editing")
        self.hear(chats, "b", "ended", how="error")
        self.assertEqual({c.id: c.act for c in chats.all(100.0).values()}, {"a": "thinking", "b": "error"})

    def test_nobody_works_for_ever(self) -> None:
        chats = Chats()
        self.hear(chats, "a", "asked", 100.0)
        self.hear(chats, "b", "tool", 100.0, id="1", act="command")
        self.assertEqual({c.id: c.act for c in chats.all(400.0).values()}, {"a": "idle", "b": "command"})

    def test_strangers_are_not_heard(self) -> None:
        self.assertIsNone(Chats().hear({"tool": "other", "app": "x", "chat": "y", "is": "asked"}))


class Logs(unittest.TestCase):
    """Copilot's newer engine: hooks only for some steps, and a log that has them all."""

    def setUp(self) -> None:
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        before = os.environ.get("COPILOT_HOME")
        os.environ["COPILOT_HOME"] = self.home.name
        self.addCleanup(lambda: os.environ.pop("COPILOT_HOME") if before is None else os.environ.update(COPILOT_HOME=before))
        self.log = Path(self.home.name) / "session-state" / "s-1" / "events.jsonl"
        self.log.parent.mkdir(parents=True)
        self.chats = Chats()
        self.follower = Follower(self.chats)

    def write(self, what: str, **data: object) -> None:
        with self.log.open("ab") as file:
            file.write(json.dumps({"type": what, "data": data}, separators=(",", ":")).encode() + b"\n")

    def act(self, now: float) -> str:
        self.follower.read_on(now)
        return self.chats.all(now)[("vscode", "s-1")].act

    def hook(self, event: str, now: float, **more: object) -> None:
        news = news_from("copilot", event, {"sessionId": "s-1", "timestamp": 1, "cwd": "C:\\w", **more}, "vscode")
        assert news is not None
        self.chats.hear(news, now)

    def test_a_response(self) -> None:
        self.write("session.start")
        self.write("user.message", content="SECRET")
        self.hook("UserPromptSubmit", 100)
        self.assertEqual(self.act(100), "thinking")
        self.write("assistant.turn_start")
        self.write("assistant.message", content="SECRET")
        self.assertEqual(self.act(101), "writing")
        self.write("tool.execution_start", toolName="powershell", toolCallId="t")
        self.write("permission.requested", requestId="p")
        self.assertEqual(self.act(102), "waiting")
        self.write("permission.completed", requestId="p")
        self.assertEqual(self.act(103), "command")
        self.write("tool.execution_complete", toolCallId="t")
        self.write("assistant.turn_end")
        self.write("assistant.turn_start")
        self.assertEqual(self.act(104), "thinking")
        self.assertEqual(self.act(106), "thinking")
        self.write("assistant.turn_end")
        self.assertEqual(self.act(107), "thinking")
        self.assertEqual(self.act(109), "done")
        # Late, and told twice: it stays over until somebody asks again.
        self.write("hook.start", hookType="agentStop")
        turn = self.chats.all(110)[("vscode", "s-1")].turn
        self.assertEqual(self.act(110), "done")
        self.assertEqual(self.chats.all(110)[("vscode", "s-1")].turn, turn)
        self.write("user.message")
        self.assertEqual(self.act(111), "thinking")

    def test_a_permission_that_is_given_at_once_is_not_seen(self) -> None:
        self.write("user.message")
        self.hook("UserPromptSubmit", 100)
        self.write("tool.execution_start", toolName="view", toolCallId="t")
        self.write("permission.requested", requestId="p")
        self.write("permission.completed", requestId="p")
        self.assertEqual(self.act(101), "reading")

    def test_its_hooks_do_not_tell_it_twice(self) -> None:
        self.write("user.message")
        self.hook("UserPromptSubmit", 100)
        self.act(100)
        self.hook("PreToolUse", 101, toolName="edit")
        self.assertEqual(self.act(101), "thinking")

    def test_a_line_that_is_only_half_there(self) -> None:
        self.write("user.message")
        self.hook("UserPromptSubmit", 100)
        self.act(100)
        with self.log.open("ab") as file:
            file.write(b'{"type":"tool.execution_start","data":{"toolName":"gr')
        self.assertEqual(self.act(101), "thinking")
        with self.log.open("ab") as file:
            file.write(b'ep","toolCallId":"1"}}\n')
        self.assertEqual(self.act(102), "reading")

    def test_an_id_leads_nowhere_else(self) -> None:
        self.chats.hear({"tool": "copilot", "app": "vscode", "chat": "../s-1", "is": "asked"}, 100)
        self.follower.read_on(100)
        self.assertEqual(self.follower._logs, {})

    def test_a_title_by_when_it_was_asked(self) -> None:
        entry = lambda title, at: {"title": title, "timing": {"lastRequestStarted": at * 1000}}  # noqa: E731
        entries = {"plain": entry("P", 1), "agent-host-copilotcli:/a": entry("A", 97), "agent-host-copilotcli:/b": entry("B", 50)}
        self.assertEqual(_entry(entries, "plain", 0)["title"], "P")
        self.assertEqual(_entry(entries, "s-1", 100)["title"], "A")
        self.assertIsNone(_entry({**entries, "agent-host-copilotcli:/c": entry("C", 98)}, "s-1", 100))


class Links(unittest.TestCase):
    def setUp(self) -> None:
        self.chats, self.linker = Chats(), Linker()

    def ask(self, chat: str, now: float, app: str = "vscode") -> None:
        self.chats.hear({"tool": "copilot" if app == "vscode" else "gemini", "app": app, "chat": chat, "is": "asked"}, now)

    def link(self, now: float, *boxes: Box) -> dict[str, str]:
        return {key: chat[1] for key, chat in self.linker.link(list(boxes), self.chats.all(now), now).items()}

    def test_the_box_you_pressed_enter_in(self) -> None:
        self.assertEqual(self.link(1, box("L", has_keys=True), box("R")), {})
        self.ask("a", 2)
        self.assertEqual(self.link(2, box("L", has_keys=True), box("R")), {"L": "a"})
        self.link(9, box("L"), box("R", has_keys=True))
        self.ask("b", 10)
        self.assertEqual(self.link(10, box("L"), box("R", has_keys=True)), {"L": "a", "R": "b"})
        # The first one asks again while the other has the keys: both stay where they are.
        self.ask("a", 11)
        self.assertEqual(self.link(11, box("L"), box("R", has_keys=True)), {"L": "a", "R": "b"})

    def test_who_cannot_be_told_is_not_guessed(self) -> None:
        self.ask("a", 100)
        self.assertEqual(self.link(100, box("L"), box("R")), {})

    def test_the_only_box_there_is(self) -> None:
        self.ask("a", 100)
        self.assertEqual(self.link(100, box("L")), {"L": "a"})

    def test_a_box_that_is_only_found_after_the_question(self) -> None:
        self.ask("a", 100)
        self.assertEqual(self.link(100), {})
        self.assertEqual(self.link(103, box("L", has_keys=True), box("R")), {"L": "a"})

    def test_apps_stay_apart(self) -> None:
        self.ask("g", 100, "antigravity")
        self.assertEqual(self.link(100, box("V", has_keys=True)), {})
        self.assertEqual(self.link(101, box("V", has_keys=True), box("I", "antigravity-ide")), {})
        self.assertEqual(self.link(102, box("V", has_keys=True), box("A", "antigravity")), {"A": "g"})

    def test_a_title_says_it_and_when_it_goes_so_does_the_chat(self) -> None:
        self.ask("a", 100)
        self.ask("b", 100)
        titled = lambda chat: box("L", titles=frozenset({("vscode", chat)}))  # noqa: E731
        self.assertEqual(self.link(101, titled("a")), {"L": "a"})
        self.assertEqual(self.link(102, titled("b")), {"L": "b"})
        self.assertEqual(self.link(103, box("L")), {"L": "b"})
        self.assertEqual(self.link(110, box("L")), {})

    def test_two_titles_say_nothing(self) -> None:
        self.ask("a", 100)
        self.ask("b", 100)
        self.assertEqual(self.link(120, box("L", titles=frozenset({("vscode", "a"), ("vscode", "b")})), box("R")), {})


class Pictures(unittest.TestCase):
    films = Films()

    def test_a_mascot_acts_out_its_chat(self) -> None:
        chats, player = Chats(), Player(self.films, "copilot", 0.0)
        chat = chats.hear({"tool": "copilot", "app": "vscode", "chat": "a", "is": "tool", "id": "1", "act": "command"}, 5.0)
        player.follow(chat, 5.0)
        self.assertIn(player.picture(5.5).body, self.films.data["films"]["copilot"]["command"])
        self.assertEqual(player.picture(5.5).scarf, scarf_for("a"))
        player.follow(chats.hear({"tool": "copilot", "app": "vscode", "chat": "a", "is": "ended", "how": "done"}, 6.0), 6.0)
        player.picture(6.1)
        self.assertEqual(player.act, "done")
        player.picture(9.5)
        self.assertEqual(player.act, "idle")

    def test_the_screen_of_a_quick_tool_stays_long_enough_to_be_seen(self) -> None:
        chats, player = Chats(), Player(self.films, "copilot", 0.0)
        base = {"tool": "copilot", "app": "vscode", "chat": "a"}
        player.follow(chats.hear({**base, "is": "tool", "id": "1", "act": "command"}, 5.0), 5.0)
        over = chats.hear({**base, "is": "toolOver", "id": "1"}, 5.2)
        player.follow(over, 5.2)
        self.assertEqual(player.act, "command")
        player.follow(over, 7.1)
        self.assertEqual(player.act, "thinking")

    def test_paints_every_picture(self) -> None:
        painter = Painter(self.films, 1)
        for tool in self.films.data["cast"]:
            for film in self.films.data["films"][tool].values():
                player = Player(self.films, tool, 0.0, "crown")
                picture = player.picture(0.0)
                pixels = painter.pixels(type(picture)(film[0], "#ffffff", "crown"))
                self.assertEqual(len(pixels), painter.width * painter.height * 4)
                self.assertTrue(any(pixels))

    def test_filmed_from_what_is_drawn_now(self) -> None:
        import hashlib

        text = "".join((ROOT / "plugin" / "hooks" / name).read_text(encoding="utf-8") for name in ("cast.ts", "engine.ts"))
        self.assertEqual(self.films.data["source"], hashlib.sha256(text.encode()).hexdigest(), "run: node tools/build.mjs")

    def test_scarves_are_the_mods(self) -> None:
        cast = (ROOT / "plugin" / "hooks" / "cast.ts").read_text(encoding="utf-8")
        listed = re.search(r"SCARVES[^=]*= \[(.*?)\]", cast)
        assert listed is not None
        self.assertEqual(tuple(re.findall(r"#\w{6}", listed[1])), SCARVES)


class Wire(unittest.TestCase):
    def run_hook(self, where: str, payload: dict, event: str = "preToolUse") -> tuple[str, float]:
        began = time.perf_counter()
        done = subprocess.run([sys.executable, str(ROOT / "companion" / "hook.py"), "--tool", "copilot", "--event", event], input=json.dumps(payload).encode(), capture_output=True, timeout=20, env={**os.environ, "BUSY_SPARK_HOME": where, "BUSY_SPARK_NO_WAKE": "1"}, check=True)
        return done.stdout.decode().strip(), time.perf_counter() - began

    def test_from_a_hook_to_a_chat(self) -> None:
        with tempfile.TemporaryDirectory() as where:
            # Nobody there yet: it leaves a note, and does not wait.
            said, took = self.run_hook(where, COPILOT)
            self.assertEqual(said, "{}")
            self.assertLess(took, 3)
            chats = Chats()
            hub = Hub(chats, Path(where))
            self.assertEqual(hub.read_notes(), 1)
            self.assertEqual([c.act for c in chats.all().values()], ["command"])
            hub.start()
            try:
                self.run_hook(where, COPILOT, "agentStop")
                self.assertEqual([c.act for c in chats.all().values()], ["done"])
            finally:
                hub.stop()
            self.assertFalse((Path(where) / "companion.json").exists())

    def test_whatever_comes_in_an_agent_never_notices(self) -> None:
        with tempfile.TemporaryDirectory() as where:
            done = subprocess.run([sys.executable, str(ROOT / "companion" / "hook.py"), "--tool"], input=b"not json", capture_output=True, timeout=20, env={**os.environ, "BUSY_SPARK_HOME": where, "BUSY_SPARK_NO_WAKE": "1"}, check=False)
            self.assertEqual((done.returncode, done.stdout.strip()), (0, b"{}"))


if __name__ == "__main__":
    unittest.main()
