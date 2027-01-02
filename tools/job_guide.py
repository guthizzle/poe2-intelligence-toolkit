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
FIRST = {"try_out.py": "amulet, supports and mana, many swaps in one call (try_out.py, seconds each)", "mana_fight.py": "whether the mana lasts (mana_fight.py)"}
LINES = 6         # lines of one unique shown


def by_turns(search: str, build: Path | None = None) -> None:
    """Before a long search of a build job, what makes it worth its minutes: small choices settled first, every line of its uniques read, one search and not one after each change.
    Counts the searches that somebody starts in this job. Call it before toolkit.turn. search: gear, tree or both."""
    import jobs
    try:
        job = jobs.current()
        if os.environ.get("POE2_TURN") or os.environ.get("POE2_PROOF") or not job or job["kind"] != "build":     # a search started by another counts for that one
            return
        done = [*job.get("searches", ()), search]
        jobs.save_job({**job, "searches": done})
        ran = job_tools(job["id"])
        if lacks := [what for tool, what in FIRST.items() if tool not in ran]:
            print("NOTE: settle first what is cheap to settle, or this search is run again after it: " + "; ".join(lacks) + ". Then one long search of the tree, and gear once, when tree and mana hold.", flush=True)
        elif len(done) >= BY_TURNS:
            print(f"NOTE: this is long search {len(done)} of this job. In a measured build ten of them after the first good one gained nothing. Try the change by hand first (try_out.py), run mana_fight.py on "
                  "the file you start from, and search again only for something that a swap can't settle.", flush=True)
        if len(done) >= BY_TURNS and len({*done} - {"both"}) > 1:
            print("Gear and tree by turns: one command does both, with every line held, in about 8 minutes:\n"
                  "  python tools/quick_build.py search <build.xml> -o <new.xml> --from-worn --hold ... --keep ... --ban ...\n"
                  "Say all your lines at once: each one that comes later costs a whole search. Run build_check.py before it, so that what it finds is among them.", flush=True)
        if build:
            other_copies(build)
            if "fail_fast.py" not in ran:
                print("NOTE: nobody asked yet whether this draft can become a build at all. About a minute, before this search: python tools/fail_fast.py \"" + str(build) + "\"", flush=True)
    except (OSError, KeyError, ValueError):
        pass


def job_tools(job_id: str) -> set[str]:
    """The tools this job has run without an error."""
    import runlog
    return {r.get("tool") for r in runlog.rows(job_id) if r.get("kind") == "run" and not r.get("exit")}


def other_copies(build: Path) -> None:
    """Says once a job, for each unique in the build, the lines that only some copies have and this one lacks. One such line took the place of a rune worth more than the item."""
    import jobs
    job = jobs.current()
    if os.environ.get("POE2_PROOF") or not job or job["kind"] != "build":
        return
    found = {n: x for n, x in unread_lines(build).items() if n not in job.get("copies_told", ())}
    if not found:
        return
    jobs.save_job({**job, "copies_told": [*job.get("copies_told", ()), *found]})
    print("Lines that only some copies of a unique have, and yours doesn't. Would another copy do more, or free a rune or a slot? Settle it before you search or price around it:")
    for name, lines in found.items():
        print(f"  {name}: {' | '.join(lines[:LINES])}" + (f" | and {len(lines) - LINES} more: python tools/find.py \"{name}\"" if len(lines) > LINES else ""), flush=True)


def unread_lines(build: Path) -> dict[str, list[str]]:
    """{unique: lines other copies of it have} for the uniques in this file."""
    import xml.etree.ElementTree as ET

    import trade_link
    out: dict[str, list[str]] = {}
    try:
        items = [[x.strip() for x in (i.text or "").splitlines() if x.strip()] for i in ET.parse(build).getroot().iter("Item")]
    except (OSError, ET.ParseError):
        return {}
    for lines in items:
        if len(lines) < 2 or "UNIQUE" not in lines[0].upper():
            continue
        worn = {trade_link.shape(re.sub(r"\{[^}]*\}", "", x)) for x in lines}
        fixed = {trade_link.shape(x) for u in trade_link.unique(lines[1]) for x in u["explicit"]} & worn
        more = [x for u in trade_link.unique(lines[1]) for x in dict.fromkeys(u["some_copies"]) if trade_link.shape(x) not in worn | fixed]
        if more:
            out[lines[1]] = more
    return out
