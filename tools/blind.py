#!/usr/bin/env python3
"""A blind job: a build made without seeing how others play its skill, so that comparing the two afterwards says something.

`python tools/task.py start build "<job>" --blind` starts one. Until that job ends, find.py, task.py start, skill_brief.py, builds.py and top_gear.py keep back
what players or earlier jobs did with the skills the job names, and say how much they kept back. What the game itself says stays: gems, items, passives, mechanics.

It can't stop anyone from opening a file or web page by hand. Whoever does so says it with the result.
"""
from __future__ import annotations

import re

HIDDEN = {"ladder", "ledger", "raw", "sorted", "project"}         # kinds of find.py that hold what players or earlier jobs did
OTHERS = re.compile(r"\b(ladder|players?|characters?|creators?|guides?|archetypes?|streamers?|top \d+|popular|most played|meta|poe\.ninja)\b", re.I)
NOW: tuple[str, ...] = ()       # set by task.py start: the shared folder may not show the job it has only just saved


def subject() -> tuple[str, ...]:
    """The skills (and ascendancies) the blind job at hand is about; () when no blind job is open."""
    if NOW:
        return NOW
    import task   # it imports much, and only the few commands that show results ask
    job = task.current();
    return tuple(job.get("blind") or ()) if job else ()


def names(job: str) -> list[str]:
    """What a job in words is about: its skills."""
    import skill_brief
    return skill_brief.skills_in(job)


def about(text: str, who: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(w)}\b", text, re.I) for w in who)


def hides(kind: str, ref: str, text: str, who: tuple[str, ...]) -> bool:
    """Whether a blind job about these must not see this record of the library."""
    if not who:
        return False
    return kind in HIDDEN or ref.startswith("meta/") or about(text, who) and kind in ("library", "test", "decision", "rules") and bool(OTHERS.search(text))


def said(n: int) -> str:
    return f"BLIND JOB: {n} match{'es' * (n != 1)} kept back that say what players or earlier jobs did. They open once the job is finished or stopped." if n else ""
