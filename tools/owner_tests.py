#!/usr/bin/env python3
"""Tests on the Questions tab of the owner's app: which in-game tests wait for them, how to run each, and what came out.

  python tools/owner_tests.py example        a filled-in test to copy: write yours to a file in the same shape
  python tools/owner_tests.py add <file.json> [--top]        put a test on the tab, or replace the one with the same id. --top: first in the list
  python tools/owner_tests.py result <id> pass|fail|unclear "what the recording showed, with its number" --changes "what it means for the build"
         --rule <id of the ledger row that says it>  or  --no-rule "<why nobody will need it again>"
  python tools/owner_tests.py drop <id> --why "..."        take a test off that nobody needs run any more
  python tools/owner_tests.py now        what the tab shows

Only a test whose answer changes a build the owner has picked goes on the tab, and only if the library has no firm answer (owner, 2026-12-22;
projects/test-lab/protocols/README.md). A result also goes to its build (`builds.py show`) and names the ledger row it became, so that nobody assumes it again. `picked` says where they picked it. Set the pass and fail numbers before the first recording is seen.
Tests are rows of the table owner_test: every change is a new row. The app reads tests/tests.json, made from them here, within five minutes. What the owner marked (runs done, recorded, not worth it) is in the app's store,
collection `tests`, one document per test id. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import records  # noqa: E402

EXAMPLE = {
    "id": "fire-boots-speed",
    "title": "Do the fire boots speed you up while you burn?",
    "build": "The build it decides",
    "picked": "Where and when the owner picked that build",
    "minutes": 5,
    "why": "One or two sentences: what depends on it, with the build's numbers.",
    "until": "What we assume until the answer is in.",
    "need": ["One thing to have ready per line: gear, level, place"],
    "steps": ["One short action per line", "The same steps are done in every run"],
    "runs": [{"name": "With the fire boots", "count": 3}, {"name": "With plain boots", "count": 3}],
    "record": "What must be visible in the recording, and where to send it.",
    "pass": "What we must measure for a yes, and what it means.",
    "fail": "What we must measure for a no, and what it means.",
}
TEXT = {"title": 90, "build": 60, "picked": 200, "why": 320, "record": 320, "pass": 260, "fail": 260}
LISTS = {"need": (0, 8), "steps": (1, 10)}
LINE = 200


def file() -> Path:
    return paths.private("tests", "tests.json")


def read(kind: str = "owner-tests", what: str = "tests") -> dict:
    """{"tests": those on the tab, in order, "dropped": those taken off}, from the table."""
    out: dict = {what: [], "dropped": []}
    for r in records.kept(kind):
        out["dropped" if r.get("dropped") else what].append({k: v for k, v in r.items() if k not in ("at", "place")})
    return out


def write(data: dict, kind: str = "owner-tests", what: str = "tests", page: Path | None = None) -> None:
    on = {x["id"] for x in data[what]}
    data["dropped"] = [x for x in data["dropped"] if x["id"] not in on]   # put back on the tab: the row that dropped it stays as history
    records.keep(kind, data[what] + data["dropped"])
    paths.write_json(page or file(), {**data, "updated": now()})


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def faults(t: object) -> list[str]:
    """What keeps a test off the tab. Empty: it can go on."""
    if not isinstance(t, dict):
        return ["the file holds no test: one JSON object, see `owner_tests.py example`"]
    out = [f"unknown field {k!r}" for k in t if k not in EXAMPLE]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(t.get("id", ""))):
        out.append("id: small letters, digits and single hyphens")
    for key, most in {**TEXT, "until": 260}.items():
        v = t.get(key)
        if v is None and key == "until":
            continue
        if not isinstance(v, str) or not v.strip():
            out.append(f"{key}: missing")
        elif len(v) > most:
            out.append(f"{key}: {len(v)} characters, at most {most}")
    if not isinstance(t.get("minutes"), int) or isinstance(t.get("minutes"), bool) or t["minutes"] < 1:
        out.append("minutes: a whole number")
    for key, (least, most) in LISTS.items():
        v = t.get(key, [])
        if not isinstance(v, list) or not least <= len(v) <= most or not all(isinstance(x, str) and 0 < len(x) <= LINE for x in v):
            out.append(f"{key}: a list of {least} to {most} lines, each at most {LINE} characters")
    runs = t.get("runs", [])
    if not isinstance(runs, list) or not all(isinstance(r, dict) and isinstance(r.get("name"), str) and r["name"].strip()
                                             and type(r.get("count")) is int and 1 <= r["count"] <= 10 for r in runs):
        out.append("runs: a list of {name, count}, count 1 to 10")
    return out


def find(data: dict, which: str) -> dict:
    hit = next((t for t in data["tests"] if t["id"] == which), None)
    if not hit:
        raise SystemExit(f"no test {which!r}. On the tab: " + (", ".join(t["id"] for t in data["tests"]) or "none"))
    return hit


def add(a: argparse.Namespace) -> None:
    try:
        t = json.loads(Path(a.file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"{a.file} can't be read: {e}") from None
    if bad := faults(t):
        raise SystemExit("Not added:\n  " + "\n  ".join(bad))
    data = read()
    at = next((i for i, x in enumerate(data["tests"]) if x["id"] == t["id"]), None)
    old = data["tests"].pop(at) if at is not None else {}
    if old.get("result"):
        raise SystemExit(f"{t['id']} already has its result. A new question needs a new id.")
    t["added"] = old.get("added", now())
    if old:
        t["changed"] = now()
    data["tests"].insert(0 if a.top else len(data["tests"]) if at is None else at, t)
    write(data)
    print(f"{'Changed' if old else 'Added'}: {t['title']} The tab shows it within five minutes. Its result: python tools/owner_tests.py result {t['id']} ...")


def result(a: argparse.Namespace) -> None:
    import builds
    import ledger
    if a.rule and not any(r.get("id") == a.rule for name in ledger.LEDGERS for r in ledger.rows(name)):
        raise SystemExit(f"no ledger row {a.rule}: save what the test showed first, python tools/ledger.py add predictions (or combos)")
    data = read()
    test = find(data, a.id)
    test["result"] = {"verdict": a.verdict, "said": a.said, "changes": a.changes, "at": now(), **({"rule": a.rule} if a.rule else {"no_rule": a.no_rule})}
    write(data)
    print(f"{a.id}: {a.verdict}. The tab shows it under Results.")
    if a.verdict != "unclear":
        try:
            builds.tested(builds.find(test["build"])["id"], test["title"], "works" if a.verdict == "pass" else "fails", a.said, f"in-game test {a.id}" + (f", {a.rule}" if a.rule else ""))
        except SystemExit as e:
            print(f"Not saved with a build: {e}. Say which: python tools/builds.py tested", file=sys.stderr)


def drop(a: argparse.Namespace) -> None:
    data = read()
    t = find(data, a.id)
    data["tests"].remove(t)
    data["dropped"].append({**t, "why_dropped": a.why, "dropped": now()})
    write(data)
    print(f"{a.id} is off the tab. Its row stays.")


def show(_: argparse.Namespace) -> None:
    tests = read()["tests"]
    for t in tests:
        r = t.get("result")
        print(f"{t['id']}  {'result: ' + r['verdict'] if r else 'waiting'}  {t['build']}  {t['title']}")
    print(f"{sum(not t.get('result') for t in tests)} waiting, {sum(bool(t.get('result')) for t in tests)} with a result.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("example").set_defaults(run=lambda _: print(json.dumps(EXAMPLE, ensure_ascii=False, indent=1)))
    q = s.add_parser("add")
    q.add_argument("file")
    q.add_argument("--top", action="store_true")
    q.set_defaults(run=add)
    q = s.add_parser("result")
    q.add_argument("id")
    q.add_argument("verdict", choices=["pass", "fail", "unclear"])
    q.add_argument("said")
    q.add_argument("--changes", required=True)
    kept = q.add_mutually_exclusive_group(required=True)
    kept.add_argument("--rule", help="the ledger row that now says what the game does")
    kept.add_argument("--no-rule", help="why this result is no rule for other builds")
    q.set_defaults(run=result)
    q = s.add_parser("drop")
    q.add_argument("id")
    q.add_argument("--why", required=True)
    q.set_defaults(run=drop)
    s.add_parser("now").set_defaults(run=show)
    a = p.parse_args()
    a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
