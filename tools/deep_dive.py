#!/usr/bin/env python3
"""Deep dives: one concept explained at length, for an agent that is stuck. A last resort that has to be announced.

  python tools/deep_dive.py list                    the topics, a line each
  python tools/deep_dive.py open <topic> --stuck "<on what, and what you tried>" --lacked "<what the build prompt or a tool didn't give>"

`open` needs a started job. It files what was lacking as a tool gap, puts the opening on the job's receipt line and prints the
words to send to the owner and the coordinator BEFORE going on. So every opening makes governance/how-to-build.md or a tool
better, and nobody leans on these pages (decision 0061). --tool names what fell short when it isn't the prompt.
Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import gaps
import open_job
import task

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "research" / "deep-dives"
PROMPT = "how-to-build.md"
ENOUGH = 4   # words: "stuck" or "need more info" is no reason


def topics() -> dict[str, str]:
    """topic -> its summary."""
    out = {}
    for page in sorted(PAGES.glob("*.md")):
        if page.name != "INDEX.md":
            said = re.search(r"^summary:\s*(.+)$", page.read_text(encoding="utf-8"), re.M)
            out[page.stem] = said.group(1) if said else ""
    return out


def announcement(topic: str, stuck: str, lacked: str, tool: str, gap: str) -> str:
    return f"I opened the deep dive \"{topic}\". Stuck on: {stuck}. {tool} lacked: {lacked}. Filed as {gap}."


def open_topic(topic: str, stuck: str, lacked: str, tool: str = PROMPT) -> str:
    """The page, after its opening is on the job and filed as a gap."""
    known = topics()
    if topic not in known:
        raise SystemExit(f"no deep dive {topic!r}. There are: {', '.join(known)}. Decide by your own reasoning, say so, and file what "
                         f"was lacking: python tools/gaps.py tool {PROMPT} --needed \"...\" --instead \"...\"")
    for name, said in (("--stuck", stuck), ("--lacked", lacked)):
        if len(said.split()) < ENOUGH:
            raise SystemExit(f"{name} must say it in a sentence: the owner reads it")
    job = open_job.current()
    if not job:
        raise SystemExit("no job is open here: python tools/task.py start <kind> \"<the job>\"")
    gap = gaps.report_tool(tool, lacked, f"deep dive {topic}: {stuck}", job=job["id"])
    job.setdefault("deep_dives", []).append({"topic": topic, "stuck": stuck, "lacked": lacked, "tool": gap["tool"], "gap": gap["id"], "at": task.now()})
    open_job.save_job(job)
    return (f"ANNOUNCE THIS NOW, to the owner and the coordinator, before you go on:\n  {announcement(topic, stuck, lacked, gap['tool'], gap['id'])}\n"
            "It is on this job's receipt too.\n\n" + (PAGES / f"{topic}.md").read_text(encoding="utf-8").strip())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the topics")
    o = sub.add_parser("open", help="read one, with the reason")
    o.add_argument("topic")
    o.add_argument("--stuck", required=True, help="on what, and what you tried")
    o.add_argument("--lacked", required=True, help="what the prompt or tool didn't give")
    o.add_argument("--tool", default=PROMPT, help="what fell short, when it isn't the build prompt")
    a = ap.parse_args()
    if a.cmd == "list":
        print("A last resort: opening one is announced to the owner, with your reason.\n" + "\n".join(f"  {t}: {s}" for t, s in topics().items()))
    else:
        print(open_topic(a.topic, a.stuck, a.lacked, a.tool))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
