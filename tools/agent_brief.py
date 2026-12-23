#!/usr/bin/env python3
"""Give new agents the harness brief (governance/agent-brief.md).

Usage:
  python tools/agent_brief.py           SubagentStart hook: prints the JSON that
                                        adds the brief to the subagent's context
  python tools/agent_brief.py --text    prints the brief, to paste into a prompt

Wired up in .claude/settings.json. No third-party dependencies.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRIEF = ROOT / "governance" / "agent-brief.md"
START, END = "<!-- brief:start -->", "<!-- brief:end -->"


def brief() -> str:
    """The brief block, or '' if the file or its markers are missing."""
    if not BRIEF.exists():
        return ""
    text = BRIEF.read_text(encoding="utf-8")
    if START not in text or END not in text:
        return ""
    return text.split(START, 1)[1].split(END, 1)[0].strip()


def main() -> int:
    body = brief()
    if not body:
        print(f"agent_brief: no brief block in {BRIEF}", file=sys.stderr)
        return 1
    if "--text" in sys.argv[1:]:
        print(body)
        return 0
    try:
        sys.stdin.read()  # hook input; not needed, read so the pipe closes cleanly
    except Exception:
        pass
    context = f"{body}\n\nHarness root: {ROOT.as_posix()}"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": context}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
