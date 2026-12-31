#!/usr/bin/env python3
"""TEMPORARY, while the build process is being mended: after a build is delivered, one fresh reader weighs the time each part of the work took against what it gained.

  python tools/effort_review.py pack <job id, or words of the build> ...     prints what to give one fresh agent: the split, the numbers over time, what earlier reviews decided
  python tools/effort_review.py save <id> --reader <name> --outcome "<part> | keep, speed up, change or drop | <what it gained> | <why> [| <tool gap id>]" ...
  python tools/effort_review.py show [<id>]        what was decided, and whether that part got faster since
  python tools/effort_review.py on|off --said "<the owner's words>"     only the owner ends it. Off: task.py finish and whats_left.py say nothing of it any more

It looks at the process, never at the build, and holds nothing up: the build is delivered first. No finish fails without it. The split alone: task.py times --split.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaps  # noqa: E402
import job_time  # noqa: E402
import records  # noqa: E402

SETTING = "effort-review"
OUTCOMES = ("keep", "speed up", "change", "drop")
COSTLY = (0.05, 180)      # a part from this share and this many seconds on needs an outcome
PROMPT = """You weigh how a Path of Exile 2 build was made: the time and work that went in, against what they brought. The build itself is delivered. Don't judge it, change it or talk to whoever made it.
Below is where the time went, counted by a tool. Take about 15 minutes. Only read: the numbers below, `python tools/task.py times --split <ids> --commands` (every command in order) and the build's receipt.

1. For each part that needs an outcome, say what it gained: damage or life won, a fault caught that the player would have met, a question settled. Hold the times beside the numbers of the checks: a search
   that ran for 30 minutes while the build's damage stood still gained nothing that shows. Can't tell? Say that. A gain nobody can point to isn't a gain, and a fault found late isn't the check's fault.
2. Guess what the part should have taken before you judge it. Look for: the same command again, a search on a file that was thrown away, work done again because a fault came up late, checks that
   never said anything, long stretches without a command.
3. Choose one outcome for each: keep (worth it), speed up (worth it, too slow: a tool's doing), change (the order or the way of working wastes it), drop (it brought nothing, and would bring nothing next time).
   One build is one case: before "drop" look at what earlier reviews said about the same part.
4. Speed up needs a tool gap that says which tool, on what, how long, and how long it should take: python tools/gaps.py tool <tool> --needed "..." --instead "..." --minutes <lost>. One that is open already: report it again.
5. Dropping a check, or changing a rule of the owner, is only a proposal: it goes to them, and nothing changes before they say yes. Don't edit the toolkit.
6. Where an earlier review decided something, say whether it helped.

Save it: python tools/effort_review.py save {id} --reader <your name> --outcome "<part> | <outcome> | <what it gained> | <why> [| <gap id>]", one --outcome for each of: {parts}.
Then answer with what it printed, and nothing else."""


def now() -> str:
    return f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.%fZ}"


def on() -> bool:
    return (records.setting(SETTING) or "").startswith("on")


def reviews() -> list[dict]:
    return sorted(records.kept("effort-reviews"), key=lambda r: r["id"])


def done_for(job_id: str) -> bool:
    return any(job_id in r["jobs"] and r.get("reader") for r in reviews())


def asks(job_id: str) -> str:
    """The line under a finished build. Empty when the owner ended these reviews."""
    if not on() or done_for(job_id):
        return ""
    return ("AFTER you have delivered the build, not before: one fresh agent weighs the time it took (temporary, while the process is mended). WARNING until it is done; nothing waits for it.\n"
            f"  python tools/effort_review.py pack {job_id}")


def one(which: str) -> dict:
    found = next((r for r in reviews() if r["id"] == which), None)
    if not found:
        raise SystemExit(f"no such review: {which}. python tools/effort_review.py show")
    return found


def before(r: dict) -> list[str]:
    """What earlier reviews decided about the parts this one looks at."""
    out = []
    for old in [x for x in reviews() if x["id"] < r["id"] and x.get("reader")][-4:]:
        for p in old["parts"]:
            if p.get("outcome") and p["outcome"] != "keep":
                here = next((x["minutes"] for x in r["parts"] if x["part"] == p["part"]), 0)
                gap = gaps.tool_gaps().get(p.get("gap") or "")
                closed = f" ({p['gap']}: {'closed, ' + gap['closed'] if gap and gap.get('closed') else 'still open'})" if p.get("gap") else ""
                out.append(f"{old['id']}, {old['build']}: {p['part']} took {p['minutes']:.0f} min of {old['minutes']:.0f}: {p['outcome']}. {p['why']}{closed} Here it took {here:.0f} of {r['minutes']:.0f}.")
    return out


def cmd_pack(a) -> int:
    jobs, near = job_time.of(a.what, a.days)
    if not jobs:
        raise SystemExit(f"no build job of the last {a.days:g} days has these words or ids")
    split = job_time.split(jobs)
    whole = sum(split["parts"].values())
    parts = [{"part": k, "minutes": round(v / 60, 1), "must": v / whole >= COSTLY[0] and v >= COSTLY[1]} for k, v in split["parts"].items()]
    r = {"id": f"ER-{datetime.now(timezone.utc):%y%m%d%H%M%S%f}", "at": now(), "build": jobs[-1].get("subject") or jobs[-1]["job"], "jobs": [j["id"] for j in jobs], "minutes": round(whole / 60, 1), "parts": parts}
    records.save("effort-reviews", r)
    must = [p["part"] for p in parts if p["must"]]
    print(f"{r['id']}: give ONE fresh agent, in the background, everything below. Tell the owner nothing until it has answered.\n\n{PROMPT.format(id=r['id'], parts='; '.join(must))}\n\n# The jobs counted\n"
          + "\n".join(f"- {j['id']} ({j.get('outcome') or 'still open'}): {j['job'][:140]}" for j in jobs)
          + ("\nNot counted, though they share many words. The same build? Then pack again with their ids too:\n" + "\n".join(f"- {j['id']}: {j['job'][:140]}" for j in near[:5]) if near else "")
          + f"\n\n# Where the time went\n{job_time.told(split)}\n\n# What earlier reviews decided\n" + ("\n".join(f"- {x}" for x in before(r)) or "Nothing that asked for a change."))
    return 0


def outcome(text: str) -> dict:
    bits = [b.strip() for b in text.split("|")]
    if len(bits) not in (4, 5) or bits[1] not in OUTCOMES or len(bits[3].split()) < 4 or not bits[2]:
        raise SystemExit(f'"{text[:80]}": say it as "<part> | {" or ".join(OUTCOMES)} | <what it gained> | <why, in a sentence> [| <tool gap id>]"')
    if bits[1] == "speed up" and (len(bits) < 5 or bits[4] not in gaps.tool_gaps()):
        raise SystemExit(f"{bits[0]}: speed up needs the id of a tool gap, or nobody will do it: python tools/gaps.py tool <tool> --needed \"...\" --instead \"...\" --minutes <lost>")
    return dict(zip(("part", "outcome", "gained", "why", "gap"), bits))


def cmd_save(a) -> int:
    r = one(a.id)
    if r.get("reader"):
        raise SystemExit(f"{a.id} was done already, by {r['reader']}")
    said = {o["part"]: o for o in map(outcome, a.outcome)}
    if odd := set(said) - {p["part"] for p in r["parts"]}:
        raise SystemExit(f"no such part: {', '.join(sorted(odd))}. They are: {'; '.join(p['part'] for p in r['parts'])}")
    if left := [p["part"] for p in r["parts"] if p["must"] and p["part"] not in said]:
        raise SystemExit(f"no outcome yet for: {'; '.join(left)}")
    r = {**r, "at": now(), "reader": a.reader, "parts": [{**p, **said.get(p["part"], {})} for p in r["parts"]]}
    records.save("effort-reviews", r)
    print(told(r))
    return 0


def told(r: dict) -> str:
    out = [f"{r['id']} {r['build']}: {r['minutes']:,.0f} minutes" + ("" if r.get("reader") else ", nobody has weighed it yet")]
    for p in r["parts"]:
        if p.get("outcome"):
            ask = " A PROPOSAL: ask the owner before anything changes." if p["outcome"] in ("drop", "change") else ""
            out.append(f"  {p['outcome'].upper()} {p['part']} ({p['minutes']:.0f} min). Gained: {p['gained'].rstrip('.')}. {p['why'].rstrip('.')}.{' ' + p['gap'] + '.' if p.get('gap') else ''}{ask}")
    return "\n".join(out)


def cmd_show(a) -> int:
    print("\n".join(told(r) for r in ([one(a.id)] if a.id else reviews()[-10:])) or "None yet.")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("pack")
    x.add_argument("what", nargs="+", help="job ids, or words of the build in quotes")
    x.add_argument("--days", type=float, default=7)
    x = sub.add_parser("save")
    x.add_argument("id")
    x.add_argument("--reader", required=True)
    x.add_argument("--outcome", action="append", required=True)
    x = sub.add_parser("show")
    x.add_argument("id", nargs="?")
    for name in ("on", "off"):
        sub.add_parser(name).add_argument("--said", required=True, help="the owner's words")
    a = p.parse_args()
    if a.cmd in ("on", "off"):
        records.set_setting(SETTING, f"{a.cmd}: {a.said}")
        print(f"The time and effort review is {a.cmd}.")
        return 0
    return {"pack": cmd_pack, "save": cmd_save, "show": cmd_show}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
