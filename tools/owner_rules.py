#!/usr/bin/env python3
"""The owner's standing rules: their own words, the date, which jobs and which build they are for, and what checks them.

  python tools/owner_rules.py list [build|craft|price|research|tool] [--build <build>] [--said]        the rules that hold now. --said: with their words
  python tools/owner_rules.py list --all        dropped ones too, with why
  python tools/owner_rules.py add <id> "<the rule, short>" --said "<their words>" --at <when they said it> --source <where> --jobs build,craft
                                  [--build <build>] [--phase campaign|endgame] [--how tool|could|reader] [--check <finding or tool>] [--instead-of <id>]
      a rule, or a changed one under its old id. --build: said about one build, so it holds for no other. --instead-of: the general rule it replaces there
  python tools/owner_rules.py sort <id> --how tool --check <finding or tool> ...        what checks it now
  python tools/owner_rules.py drop <id> --why "<newer words, or why it is out of date>"

how: `tool`, a check fails or warns; `could`, a check is possible and nobody built it; `reader`, it takes judgement.
`task.py start` prints the ones of the job that no tool checks. The last reader (tools/last_read.py) gets them all.
A minimum with a number is no rule here: `builds.py bar` is its only place, and `list` shows those too. Never change what a rule means, never widen one said
about one build, and never name in one an item or method the owner didn't. Rows of the table owner_rule, in the private folder. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import builds  # noqa: E402
import records  # noqa: E402

JOBS = ("build", "craft", "price", "research", "tool")
HOW = {"tool": "a tool checks it", "could": "could be checked, nothing does yet", "reader": "needs judgement"}
PHASES = ("campaign", "endgame")
SHORT = 200           # characters of a rule: it is printed at the start of jobs
FEW = {"build", "version", "the"}   # words that name no build


def rules(dropped: bool = False) -> list[dict]:
    with records.ONE_AT_A_TIME:
        return [r for r in records.kept("owner-rules") if dropped or not r.get("dropped")]


def applying(kind: str = "", about: set[str] | None = None) -> list[dict]:
    """The rules for this kind of job, general ones and those of the builds in `about` (ids). A build's own rule takes the place of the general one it names."""
    found = [r for r in rules() if (not kind or kind in r["jobs"]) and (not r.get("build") or about is not None and r["build"] in about)]
    gone = {r["instead_of"] for r in found if r.get("instead_of")}
    return [r for r in found if r["id"] not in gone]


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower().replace("'", ""))) - FEW


def about(build: str, job: str) -> bool:
    """Whether these words name this build: two words of its name do."""
    return len(words(build) & words(job)) >= min(2, len(words(build)))


def named(job: str) -> set[str]:
    """The builds with rules of their own that these words name."""
    return {b for b in {r["build"] for r in rules() if r.get("build")} if about(b, job)}


def heading(r: dict) -> str:
    """The rule in one line, with what it is limited to."""
    limits = [x for x in (r.get("build") and f"only {r['build']}", r.get("phase")) if x]
    return f"{r['rule']}{' (' + ', '.join(limits) + ')' if limits else ''}"


def at_start(kind: str, job: str) -> list[str]:
    """What task.py start prints: the rules of this job that no tool checks, a line each, and how many a tool does."""
    found = applying(kind, named(job))
    out = [f"{r['id']}: {heading(r)}" for r in found if r["how"] != "tool"]
    if found and (checked := len(found) - len(out)):
        out.append(f"{checked} more are checked by tools: python tools/owner_rules.py list {kind}")
    return out


def bars(about: set[str] | None = None) -> list[str]:
    """The minimums with a number, from their only place."""
    return [f"{what}{' on ' + gear if gear else ''}: at least {builds.short(r['least'])} {r['unit'] or ''}".rstrip() + (f", {builds.short(r['goal'])} is the goal" if r['goal'] else '') + f"{' (only ' + build + ')' if build else ''}. They said ({r['at'][:10]}): \"{r['said']}\""
            for (what, gear, build), r in builds.bars().items() if not build or about is None or build in about]


def wanted(job: str) -> list[str]:
    """The minimums a build job is held against, a line each: the general ones, and those of a build these words name in place of the general."""
    mine = {b for (_, _, b) in builds.bars() if b and about(b, job)}
    rows = {k[:2]: r for k, r in sorted(builds.bars().items(), key=lambda x: bool(x[0][2])) if not k[2] or k[2] in mine}
    return [f"{what}{' on ' + gear if gear else ''}: {builds.short(r['least'])} {r['unit'] or ''}".rstrip() + (f", the goal is {builds.short(r['goal'])}" if r["goal"] else "") for (what, gear), r in rows.items()]


def save(**new) -> None:
    now = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.%fZ}"
    records.save("owner-rules", {k: v for k, v in {**new, "at": now}.items() if v not in (None, "")})


def one(which: str) -> dict:
    found = {r["id"]: r for r in rules(dropped=True)}
    if which not in found:
        raise SystemExit(f"no rule is called {which!r}: python tools/owner_rules.py list --all")
    return found[which]


def faults(r: dict) -> list[str]:
    out = [] if re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", r["id"]) else ["id: small letters, digits and single hyphens"]
    out += [f"{k}: missing" for k in ("rule", "said", "said_at", "source") if not (r.get(k) or "").strip()]
    if len(r.get("rule") or "") > SHORT:
        out.append(f"the rule has {len(r['rule'])} characters, at most {SHORT}: every maker reads it")
    if not re.match(r"\d{4}-\d\d-\d\d", r.get("said_at") or ""):
        out.append("--at starts with a date: 2026-12-30, or 2026-12-30T04:55Z")
    if bad := [j for j in r["jobs"] if j not in JOBS] or (not r["jobs"] and ["none"]):
        out.append(f"--jobs: {', '.join(bad)} (there are {', '.join(JOBS)})")
    if r["how"] == "tool" and not r.get("checks"):
        out.append("--how tool needs --check: the finding or tool that checks it")
    return out


def cmd_list(a) -> int:
    about = {builds.find(a.build)["id"]} if a.build else {r["build"] for r in rules() if r.get("build")}
    found = applying(a.kind or "", about)
    for how, title in HOW.items():
        some = [r for r in found if r["how"] == how]
        if some:
            print(f"\n## {title[0].upper()}{title[1:]} ({len(some)})")
        for r in some:
            print(f"- {r['id']}: {heading(r)} [{r['said_at'][:10]}{'; ' + ', '.join(r['checks']) if r.get('checks') else ''}]")
            if a.said:
                print(f"    \"{r['said']}\" ({r['source']})")
    if a.kind in (None, "build") and (least := bars(about)):
        print("\n## Minimums (python tools/builds.py bar)\n" + "\n".join(f"- {b}" for b in least))
    if a.all:
        print("\n## Dropped\n" + "\n".join(f"- {r['id']}: {r['rule']} ({r['why_dropped']})" for r in rules(dropped=True) if r.get("dropped")))
    if not found:
        print("No rules are saved in this copy's private folder.")
    return 0


def cmd_add(a) -> int:
    old = next((r for r in rules(dropped=True) if r["id"] == a.id), {})
    r = {"id": a.id, "place": old.get("place") or len(rules(dropped=True)) + 1, "rule": a.rule, "said": a.said, "said_at": a.at, "source": a.source, "jobs": [j.strip() for j in a.jobs.split(",") if j.strip()],
         "build": a.build and builds.find(a.build)["id"], "phase": a.phase, "how": a.how, "checks": a.check, "instead_of": a.instead_of and one(a.instead_of)["id"]}
    if old and old["said_at"] > r["said_at"]:
        raise SystemExit(f"not saved: {a.id} was said later than that ({old['said_at']}), and the newest words count")
    if bad := faults(r):
        raise SystemExit("not saved:\n  " + "\n  ".join(bad))
    save(**r)
    print(f"{'Changed' if old else 'Saved'} {a.id}: {heading(r)}")
    return 0


def cmd_sort(a) -> int:
    r = {**one(a.id), "how": a.how, "checks": a.check}
    if bad := faults(r):
        raise SystemExit("not saved:\n  " + "\n  ".join(bad))
    save(**r)
    print(f"{a.id}: {HOW[a.how]}{' (' + ', '.join(a.check) + ')' if a.check else ''}")
    return 0


def cmd_drop(a) -> int:
    r = one(a.id)
    save(**r, dropped=f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}", why_dropped=a.why)
    print(f"Dropped {a.id}: {r['rule']}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("list")
    x.add_argument("kind", nargs="?", choices=JOBS)
    x.add_argument("--build")
    x.add_argument("--said", action="store_true")
    x.add_argument("--all", action="store_true")
    x = sub.add_parser("add")
    x.add_argument("id")
    x.add_argument("rule")
    for name in ("--said", "--at", "--source", "--jobs"):
        x.add_argument(name, required=True)
    x.add_argument("--build")
    x.add_argument("--phase", choices=PHASES)
    x.add_argument("--how", choices=HOW, default="reader")
    x.add_argument("--check", action="append", default=[])
    x.add_argument("--instead-of")
    x = sub.add_parser("sort")
    x.add_argument("id")
    x.add_argument("--how", choices=HOW, required=True)
    x.add_argument("--check", action="append", default=[])
    x = sub.add_parser("drop")
    x.add_argument("id")
    x.add_argument("--why", required=True)
    a = p.parse_args()
    return {"list": cmd_list, "add": cmd_add, "sort": cmd_sort, "drop": cmd_drop}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
