"""What a hook of Copilot or Antigravity says, put into the few words a mascot understands.

Only the *kind* of thing is ever taken from a hook: which event, which tool, which chat. What was
written, which file it is about and what a command says never leaves the hook's own process.
"""

from __future__ import annotations

import re
from typing import Any

SCARVES = ("#f2bd4b", "#4fc38a", "#e5534b", "#5aa9f8", "#f27fb2", "#a5d64c", "#e9edf5", "#b18cf5")


def scarf_for(chat: str) -> str:
    """The same scarf for a chat every time. Kept in step with `scarfFor` in plugin/hooks/cast.ts."""
    total = 0
    for char in chat:
        total = (total * 31 + ord(char)) & 0xFFFFFFFF
    return SCARVES[total % len(SCARVES)]


# In this order: the first that fits wins. Names are lower case with every `_`, `-` and `.` left out.
_TOOLS = (
    ("agent", re.compile(r"subagent|^agent$|^task$|swarm")),
    ("waiting", re.compile(r"ask(ed)?question|askuser|notifyuser|^ask$|confirm")),
    ("web", re.compile(r"browser|web|fetch|url|playwright|navigate|screenshot")),
    ("editing", re.compile(r"edit|write|create|replace|patch|insert|delete|rename|notebook")),
    ("command", re.compile(r"command|terminal|bash|powershell|shell|execut|runtask|runtests|^run")),
    ("reading", re.compile(r"read|view|search|grep|glob|find|list|^get|usages|codebase|problems|errors|changes")),
)


def act_for_tool(name: str) -> str:
    """Which screen a tool gets. Anything unknown is thought about."""
    plain = re.sub(r"[_\-.\s]", "", name).lower()
    for act, pattern in _TOOLS:
        if pattern.search(plain):
            return act
    return "thinking"


def _app_of(tool: str, payload: dict[str, Any]) -> str:
    path = str(payload.get("transcriptPath") or payload.get("transcript_path") or "").replace("\\", "/")
    if tool == "gemini":
        if "/antigravity-ide/" in path:
            return "antigravity-ide"
        return "antigravity-cli" if "/antigravity-cli/" in path else "antigravity"
    # VS Code writes its fields with underscores, and Copilot's command line in camel case.
    return "vscode" if "hook_event_name" in payload else "copilot-cli"


def _text(payload: dict[str, Any], *names: str) -> str:
    for name in names:
        value = payload.get(name)
        if isinstance(value, (str, int)) and str(value):
            return str(value)
    return ""


def news_from(tool: str, event: str, payload: dict[str, Any], app: str = "") -> dict[str, Any] | None:
    """One hook as news for the hub, or None if a mascot has no use for it. `app` is where it ran, if whoever set it up knows."""
    chat = _text(payload, "conversationId", "session_id", "sessionId")
    if not chat:
        return None
    what = re.sub(r"[^a-z]", "", (event or _text(payload, "hook_event_name", "hookEventName")).lower())
    call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
    name = _text(call, "name") or _text(payload, "tool_name", "toolName")
    call_id = _text(call, "id") or _text(payload, "tool_use_id", "toolCallId") or name
    base = {"tool": tool, "app": app or _app_of(tool, payload), "chat": chat[:128]}

    if what in ("userpromptsubmit", "userpromptsubmitted"):
        return {**base, "is": "asked"}
    if what == "sessionstart":
        return {**base, "is": "opened"}
    if what == "preinvocation":
        # Antigravity calls this before every request: the first one of a turn is somebody asking.
        return {**base, "is": "asked"} if _text(payload, "invocationNum") in ("", "0") else {**base, "is": "thinks"}
    if what == "pretooluse":
        act = act_for_tool(name)
        if act == "agent":
            # VS Code tells of its agents by themselves. Antigravity only shows the tool that starts one.
            return {**base, "is": "agent", "id": call_id} if tool == "gemini" else {**base, "is": "thinks"}
        return {**base, "is": "tool", "id": call_id, "act": act}
    if what in ("posttooluse", "posttoolusefailure"):
        if act_for_tool(name) == "agent":
            return {**base, "is": "agentOver", "id": call_id} if tool == "gemini" else {**base, "is": "thinks"}
        return {**base, "is": "toolOver", "id": call_id}
    if what in ("subagentstart", "subagentstop"):
        agent = _text(payload, "agent_id", "agentId", "agentName") or "agent"
        return {**base, "is": "agent" if what.endswith("start") else "agentOver", "id": agent}
    if what == "precompact":
        return {**base, "is": "compacts"}
    if what in ("stop", "agentstop", "sessionend"):
        why = _text(payload, "terminationReason").upper()
        error = _text(payload, "error").lower()
        if any(word in error for word in ("quota", "rate limit", "429", "usage limit", "resource_exhausted")):
            return {**base, "is": "ended", "how": "spent"}
        if why == "ERROR" or error:
            return {**base, "is": "ended", "how": "error"}
        return {**base, "is": "ended", "how": "idle" if why == "USER_CANCELED" or what == "sessionend" else "done"}
    if what == "erroroccurred":
        return {**base, "is": "ended", "how": "error"}
    return None
