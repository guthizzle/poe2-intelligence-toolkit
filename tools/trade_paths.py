#!/usr/bin/env python3
"""Stops ways around the trade service: a hook on agents' tools, and a scan of the toolkit's own files.

As a Claude Code PreToolUse hook (.claude/settings.json) it reads the tool call on stdin and blocks one that would open or
call the trade site itself. `python tools/trade_paths.py` scans the checkout; tools/check.py does the same on every change.

It matches text, so it catches habits and mistakes, not disguise: an address put together from pieces, or a click on a
link, gets past it. The extension still records those requests in the owner's browser. Stdlib only.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = re.compile(r"(?:pathofexile\.com|poe\.game)/+(?:[a-z-]+/)?(?:api/)?trade2?\b|/api/trade2?/", re.I)
SENDS = re.compile(r"\bfetch\(|XMLHttpRequest|sendBeacon|WebSocket|EventSource|location\b|window\.open|\.src\s*=|importScripts|"
                   r"\burlopen|\burllib\.request|\brequests\.|\bhttpx|\bhttp\.client|\baiohttp|\bplaywright|\bselenium|\bcurl\b|\bwget\b|Invoke-WebRequest|\biwr\b")
SHELL_SENDS = re.compile(r"\b(?:curl|wget|iwr|Invoke-WebRequest|start|xdg-open|open)\b[^\n|;&]*(?:pathofexile\.com/+(?:api/)?trade)", re.I)
BROWSER = re.compile(r"chrome|browser|playwright|puppeteer", re.I)
# The only files that may both name the trade API and send something. Tests use a pretend site.
ALLOWED = {"tools/trade_extension/background.js", "tools/trade_store.py", "tools/trade_paths.py"}
WHY = ("Blocked: this would reach the trade site outside the trade service, uncounted. Book a visit first with "
       "trade.open() on http://127.0.0.1:8377/ (governance/trade-access.md). Links for the owner are only written, never opened.")


def texts(x) -> list[str]:
    if isinstance(x, str):
        return [x]
    return [t for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else []) for t in texts(v)]


def blocked(tool: str, given: dict) -> bool:
    if tool in ("Bash", "PowerShell"):
        return bool(SHELL_SENDS.search(given.get("command", "")))
    if tool == "WebFetch":
        return bool(SITE.search(given.get("url", "")))
    if BROWSER.search(tool):
        return any(SITE.search(t) for t in texts(given))
    return False


def scan(root: Path = ROOT) -> list[tuple[Path, str]]:
    """Files of the toolkit that name the trade site and could send to it themselves."""
    listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root, capture_output=True, text=True)
    files = listed.stdout.splitlines() if listed.returncode == 0 else [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
    out = []
    for name in files:
        path = root / name
        code = path.suffix in (".py", ".js", ".mjs", ".ts", ".html", ".lua", ".sh", ".ps1", ".cmd", ".bat", ".json", ".yml")
        if name in ALLOWED or "/tests/" in name or not code or name.startswith(("research/", "data/")) or not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        hit = SENDS.search(text)
        if SITE.search(text) and hit:
            out.append((path, f"names the trade site and can send to it ({hit[0].strip()}): only the trade service may (tools/trade_paths.py)"))
    return out


def main() -> int:
    if not sys.stdin.isatty() and len(sys.argv) > 1 and sys.argv[1] == "hook":
        call = json.load(sys.stdin)
        if blocked(call.get("tool_name", ""), call.get("tool_input") or {}):
            print(WHY, file=sys.stderr)
            return 2
        return 0
    found = scan()
    for path, why in found:
        print(f"{path.relative_to(ROOT).as_posix()}: {why}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
