"""The one tool that fetches: it runs tools/get.py, which brings game data and prices into this copy (decision 0029).

It starts that command as a process of its own and waits a little. A long one (prices take over a minute) goes on by itself, and the
same call again tells how it went. What was built is then read with the other tools.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from harness.core import ROOT, Answer, Problem, Tool, next_call, source, tracked_version, utc, warn

LOGS = ROOT / "local" / "get"
WAIT = 45             # seconds one call waits; clients give up at about 60
GIVEN_UP = 900        # seconds after which a run that never said how it ended counts as broken off
SHOWN = 1500          # characters of the command's own words passed on
KINDS = ["items", "uniques", "affinities", "ascendancies", "passives", "tree_changes", "gems", "trade_names", "monsters", "pob_facts", "keywords", "areas", "atlas",
         "constants", "achievements", "conditions", "wombgift_rates", "decorations", "client_stats", "buffs", "dialogue", "all", "prices", "weights", "wombgift_tree", "atlas_tree", "stonefist", "listings", "snapshot_meta"]
END = "EXIT "


def ended(log: Path) -> tuple[int | None, str]:
    """(exit code or None while it runs, what it said)."""
    said = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    head, _, code = said.rpartition(END)
    return (int(code), head.strip()) if code.strip().lstrip("-").isdigit() else (None, said.strip())


def start(kind: str, again: bool, log: Path) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    log.write_text("", encoding="utf-8")
    apart = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([sys.executable, str(ROOT / "tools" / "get.py"), kind, "--log", str(log), *(["--again"] if again else [])],
                     cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **apart)


def fetch_data(kind: str = "list", again: bool = False) -> Answer:
    import get
    if kind == "list":
        rows = get.status()
        return Answer({"kinds": rows}, [source("tools/get.py", "tool", "tools/get.py", tracked_version(), "confirmed")], independent=True)
    log = LOGS / f"{kind}.log"
    if not log.exists() or time.time() - log.stat().st_mtime > GIVEN_UP:  # else it still runs, or ended with nobody told yet
        start(kind, again, log)
    until = time.time() + WAIT
    while (got := ended(log))[0] is None and time.time() < until:
        time.sleep(0.3)
    code, said = got
    where = [source("tools/get.py", "tool", "tools/get.py", tracked_version(), "confirmed", at=utc(log.stat().st_mtime))]
    if code is None:
        return Answer({"kind": kind, "state": "running", "said": said[-SHOWN:]}, where, [warn("partial_data", "Still running. Make the same call again in a minute.")],
                      {"reason": "still running", "next": next_call("fetch_data", kind=kind)})
    log.replace(log.with_suffix(".last"))  # told once; the next call starts a new run
    if code:
        raise Problem("unavailable", f"{kind} was not fetched: {said[-SHOWN:]}", "fetch_failed", retry=next_call("fetch_data", kind=kind, again=again), sources=where)
    return Answer({"kind": kind, "state": "done", "said": said[-SHOWN:]}, where)


TOOLS = [Tool(
    "fetch_data",
    "Fetch or refresh one kind of game data or prices in this copy, whenever you need it. Use it when another tool says data is missing, or "
    "when saved prices are old. Kind list (the default) changes nothing: it shows every kind, whether it is here and where it comes from. "
    "snapshot_meta saves today's prices and says how to add the ladder. weights reads poe2db, about two minutes. wombgift_tree and atlas_tree read the newest client. listings only reports: "
    "this never searches the trade site. A fuller table that is already here is kept.",
    {"type": "object", "additionalProperties": False, "required": [], "properties": {
        "kind": {"type": "string", "description": "what to fetch", "enum": ["list", *KINDS], "default": "list"},
        "again": {"type": "boolean", "description": "build it again even when it is current", "default": False}}},
    fetch_data, ({}, {"kind": "list"}))]
