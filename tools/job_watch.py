#!/usr/bin/env python3
"""Watches a job's tool calls, as Claude Code's PreToolUse hook (.claude/settings.json): notes web visits, and keeps craft jobs out of archived craft files.

`task.py finish` reads the notes: a job with web visits can't finish until they are logged (tools/gaps.py log). An archived file is refused with exit code 2,
and nothing is deleted. It reads the call's text, so an address or path put together from pieces gets past it, and so does a link clicked on a page.
Hooks run only where Claude Code was started in this repository: not in a project's cloud thread and not in other AI apps. There `finish` asks the agent, the
receipt says that it is their word, and only the toolkit's own commands refuse archived files (tools/toolkit.py). Stdlib only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runlog  # noqa: E402

ARCHIVE = re.compile(r"\barchive[\\/]+(?:profit-)?craft|(?<![\w-])crafting-20\d\d-\d\d-\d\d\b", re.I)
WHY = ("Blocked: these are archived craft files, old findings that are wrong in places. A craft is worked out from the tables: python tools/craft.py, and "
       "python tools/top_gear.py items <slot> for what top players wear.")
HOST = re.compile(r"https?://([a-z0-9.-]+)", re.I)
SENDS = re.compile(r"\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b|\burlopen\(|\brequests\.(?:get|post)\(|\bhttpx\.", re.I)
BROWSER = re.compile(r"chrome|browser|playwright|puppeteer", re.I)
QUIET = re.compile(r"tabs_|request_access|select_browser|list_connected|resize", re.I)   # browser calls that read no page
# Not game data: this computer, code, packages, and pages of our own
OWN = re.compile(r"(?:^|\.)(?:localhost|127\.0\.0\.1|test|github\.com|githubusercontent\.com|pypi\.org|pythonhosted\.org|npmjs\.org|python\.org|claude\.ai|claude\.com|anthropic\.com)$", re.I)


def texts(x) -> list[str]:
    return [x] if isinstance(x, str) else [t for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else []) for t in texts(v)]


def visits(tool: str, given: dict) -> list[str]:
    """The hosts a call visits, "web search", or "an open page" for a look at a page whose address the call doesn't say."""
    if tool == "WebSearch":
        return ["web search"]
    if tool in ("Bash", "PowerShell"):
        command = given.get("command", "")
        return hosts([command]) if SENDS.search(command) else []
    if tool == "WebFetch":
        return hosts([re.sub(r"^(?!https?://)", "https://", given.get("url", ""))])
    if BROWSER.search(tool) and not QUIET.search(tool):
        url = given.get("url", "")
        return hosts([url if "://" in url else f"https://{url}"]) if url and url not in ("back", "forward") else hosts(texts(given)) or ["an open page"]
    return []


def hosts(said: list[str]) -> list[str]:
    return list(dict.fromkeys(h.lower().removeprefix("www.") for t in said for h in HOST.findall(t)))


def lookups(seen: list[str]) -> list[str]:
    """The visits that may have been for game data. An open page counts only when no other page was opened: else it is one of those."""
    pages = [n for n in seen if n not in ("web search", "an open page")]
    return [n for n in seen if not OWN.search(n) and (n != "an open page" or not pages)]


def unlogged(seen: list[str], sources: list[str]) -> list[str]:
    """The visits that none of these logged sources names. A search or an open page is covered by any log."""
    said = " ".join(sources).lower()
    name = lambda host: host.split(".")[-2] if host.count(".") else host  # noqa: E731
    return [n for n in lookups(seen) if (not sources if n in ("web search", "an open page") else name({"youtu.be": "youtube.com"}.get(n, n)) not in said)]


def crafting() -> bool:
    """Whether the open job is a craft job."""
    try:
        return json.loads(runlog.CURRENT.read_text(encoding="utf-8")).get("kind") == "craft"
    except (OSError, ValueError, AttributeError):
        return False


def archived(said: list[str]) -> bool:
    return crafting() and any(ARCHIVE.search(t) for t in said)


def hook(call: dict) -> str:
    """Notes what the call does; why it must not run, or blank."""
    tool, given = call.get("tool_name", ""), call.get("tool_input") or {}
    if not runlog.CURRENT.exists():
        return ""
    if tool in ("Bash", "PowerShell") and "task.py" in given.get("command", ""):
        runlog.saw("watching", "yes")
    if tool in ("Bash", "PowerShell", "Read", "Grep", "Glob") and archived(texts(given)):
        runlog.saw("archive", tool)
        return WHY
    for name in visits(tool, given):
        runlog.saw("web", name)
    return ""


def main() -> int:
    why = hook(json.load(sys.stdin))
    print(why, file=sys.stderr)
    return 2 if why else 0


if __name__ == "__main__":
    sys.exit(main())
