"""The prompts an agent gets: the toolkit's own (CLAUDE.md), then those of its job, said by the tool it runs at each step (decision 0071).

`task.py start` and `task.py prompt <kind>` print the toolkit's prompt, the job's first step and its page of tools. The prompt of a later step comes from the tool of that
step, once in a job. The words live in one place each: CLAUDE.md, governance/how-to-build.md, how-to-craft.md and governance/jobs/. What a check can see isn't in them:
the check says it when it is wrong. Imported only; stdlib only.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLKIT = ROOT / "CLAUDE.md"
JOBS = ROOT / "governance" / "jobs"      # one page of tools and rules for each kind
# kind of job -> its page, and which tools say which step of it. A kind without one has its thinking at the top of its page in governance/jobs/.
PAGES = {"build": ROOT / "governance" / "how-to-build.md", "craft": ROOT / "governance" / "how-to-craft.md"}
STEPS = {"build": {"idea": "task.py start", "make": "quick_build.py, skill_test.py, make_build.py, gear_search.py, gear_tune.py, tree_weights.py",
                   "finish": "build_check.py", "stop": "task.py stop"},
         "craft": {"idea": "task.py start", "judge": "craft.py show", "miss": "craft.py next, tried"}}
MARK = re.compile(r"^<!-- step: (\w+) -->\n", re.M)
ONLY_CHANGES = "<!-- only for a change to the repository -->"


def toolkit_prompt(kind: str = "") -> str:
    """What every agent gets. Changing the repository is for tool jobs; the others are told where it stands."""
    words, _, changes = TOOLKIT.read_text(encoding="utf-8").partition(ONLY_CHANGES)
    return words.strip() + "\n\n" + (changes.strip() if kind == "tool" else "To change or push anything in the repository, a library page too: read the end of CLAUDE.md first.")


def sense() -> str:
    """Its part on results that make no sense, for clients that only call the functions (tools/mcp_server.py)."""
    return "Does it make sense?" + toolkit_prompt().partition("## Does it make sense?")[2].partition("\n## ")[0].rstrip()


def part(kind: str, step: str) -> str:
    """The words for one step."""
    cut = MARK.split(PAGES[kind].read_text(encoding="utf-8"))
    return dict(zip(cut[1::2], cut[2::2]))[step].strip()


def job_prompt(kind: str) -> str:
    """How to think about this kind of job, then its tools."""
    first = [part(kind, "idea"), "The words for each later step come with its tool: " + "; ".join(f"{s} with {who}" for s, who in STEPS[kind].items() if s != "idea") + "."] if kind in PAGES else []
    return "\n\n".join([*first, (JOBS / f"{kind}.md").read_text(encoding="utf-8").strip()])


def tell(kind: str, step: str) -> str:
    """The words for this step when the open job is of this kind and hasn't had them, else ''."""
    import jobs
    job = jobs.current()
    if not job or job["kind"] != kind or step in job.get("told", ()):
        return ""
    jobs.save_job({**job, "told": [*job.get("told", ()), step]})
    return part(kind, step)


def say(kind: str, step: str) -> None:
    """Print them, for a tool's own output. Never the reason that a tool fails."""
    try:
        if not os.environ.get("POE2_PROOF") and (words := tell(kind, step)):      # a run that finish repeats prints only its result
            print(f"\n{words}\n", flush=True)
    except (OSError, KeyError, ValueError) as e:
        print(f"note: the words for this step can't be read ({e}): {PAGES[kind]}", file=sys.stderr)


BY_TURNS = 3      # searches of gear and tree in one job from where a builder is doing by hand what quick_build.py does at once


def by_turns(search: str) -> None:
    """Counts the searches of gear and of tree that somebody starts in this job, and says what does both, once they are run in turns. Call it before toolkit.turn."""
    import jobs
    try:
        job = jobs.current()
        if os.environ.get("POE2_TURN") or os.environ.get("POE2_PROOF") or not job or job["kind"] != "build":     # a search started by another counts for that one
            return
        done = [*job.get("searches", ()), search]
        jobs.save_job({**job, "searches": done})
        if len(done) >= BY_TURNS and len(set(done)) > 1:
            print(f"NOTE: this is search {len(done)} of gear and tree by turns in this job. One command does both, with every line held, in about 8 minutes:\n"
                  "  python tools/quick_build.py search <build.xml> -o <new.xml> --from-worn --hold ... --keep ... --ban ...\n"
                  "Say all your lines at once: each one that comes later costs a whole search. Run build_check.py before it, so that what it finds is among them.", flush=True)
    except (OSError, KeyError, ValueError):
        pass
