#!/usr/bin/env python3
"""The Questions tab of the owner's app: what agents want to know from them, their answers, and what was done with each.

  python tools/owner_questions.py example        a filled-in question to copy: write yours to a file in the same shape
  python tools/owner_questions.py add <file.json> [--top | --after <id>]        put a question on the tab, or change the one with the same id
  python tools/owner_questions.py now        what is open, what is answered and still to be acted on
  python tools/owner_questions.py answers <file>        take in the owner's answers: the app's store, collection `tests`, saved with db_list
  python tools/owner_questions.py done <id> --did "..."        what the answer changed. The tab shows it under Answered
  python tools/owner_questions.py drop <id> --why "..."        take off a question that no longer matters

Ask only what the game's data, the library and earlier answers can't settle, and only if the answer changes a build, a craft or a price:
`looked` says where you looked. Most valuable first. The owner may also answer "just figure it out" (settle it yourself and say what you
chose), "I don't know" (keep the best guess, don't ask again) or in their own words. A question that needs a recording is a test:
owner_tests.py. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
from owner_tests import now  # noqa: E402

EXAMPLE = {
    "id": "boots-while-burning",
    "title": "Do the fire boots speed you up while you burn?",
    "build": "The build, craft or price it decides",
    "worth": "What the answer is worth: 10% speed",
    "why": "One or two sentences: what depends on it, with numbers.",
    "until": "What we assume until the answer is in.",
    "looked": "Where you looked first, for other agents. The owner doesn't see it.",
    "answers": [{"label": "Yes", "then": "What we do then."}, {"label": "No", "then": "What we do instead."}],
}
TEXT = {"title": 100, "build": 60, "worth": 60, "why": 300, "until": 160, "looked": 400}
KINDS = {"figure": "Just figure it out", "unknown": "I don't know", "own": "In their own words"}


def file() -> Path:
    return paths.private("tests", "questions.json")


def read() -> dict:
    return json.loads(file().read_text(encoding="utf-8")) if file().exists() else {"questions": []}


def write(data: dict) -> None:
    data["updated"] = now()
    file().parent.mkdir(parents=True, exist_ok=True)
    part = file().with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    part.replace(file())


def faults(q: object) -> list[str]:
    """What keeps a question off the tab. Empty: it can go on."""
    if not isinstance(q, dict):
        return ["the file holds no question: one JSON object, see `owner_questions.py example`"]
    out = [f"unknown field {k!r}" for k in q if k not in EXAMPLE]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(q.get("id", ""))):
        out.append("id: small letters, digits and single hyphens")
    for key, most in TEXT.items():
        v = q.get(key)
        if not isinstance(v, str) or not v.strip():
            out.append(f"{key}: missing")
        elif len(v) > most:
            out.append(f"{key}: {len(v)} characters, at most {most}")
    a = q.get("answers")
    if not isinstance(a, list) or not 2 <= len(a) <= 4 or not all(
            isinstance(x, dict) and set(x) == {"label", "then"} and all(isinstance(v, str) and v.strip() for v in x.values())
            and len(x["label"]) <= 45 and len(x["then"]) <= 130 for x in a):
        out.append("answers: 2 to 4 of {label, then}, label at most 45 characters, then at most 130")
    elif len({x["label"] for x in a}) < len(a):
        out.append("answers: two have the same label")
    return out


def find(data: dict, which: str) -> dict:
    hit = next((q for q in data["questions"] if q["id"] == which), None)
    if not hit:
        raise SystemExit(f"no question {which!r}. On the tab: " + (", ".join(q["id"] for q in data["questions"]) or "none"))
    return hit


def add(a: argparse.Namespace) -> None:
    try:
        q = json.loads(Path(a.file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"{a.file} can't be read: {e}") from None
    if bad := faults(q):
        raise SystemExit("Not added:\n  " + "\n  ".join(bad))
    data = read()
    asked = data["questions"]
    if any(d["id"] == q["id"] for d in data.get("dropped", [])):
        raise SystemExit(f"{q['id']} was dropped earlier. A new question needs a new id.")
    at = next((i for i, x in enumerate(asked) if x["id"] == q["id"]), None)
    if at is not None and asked[at].get("answer"):
        raise SystemExit(f"{q['id']} is already answered. A new question needs a new id.")
    if a.after == q["id"]:
        raise SystemExit("--after names the question itself")
    if a.after:
        find(data, a.after)
    old = asked.pop(at) if at is not None else {}
    q["added"] = old.get("added", now())
    if a.top:
        place = 0
    elif a.after:
        place = next(i for i, x in enumerate(asked) if x["id"] == a.after) + 1
    else:
        place = len(asked) if at is None else at
    asked.insert(place, q)
    write(data)
    print(f"{'Changed' if old else 'Added'}: {q['title']} The answer: python tools/owner_questions.py now")


def rows(text: str) -> dict[str, dict]:
    """The store's documents by id, from what db_list prints or saves: one JSON object a line, or one JSON list or object."""
    try:
        whole = json.loads(text)
        docs = whole if isinstance(whole, list) else whole.get("documents") or whole.get("docs") or [whole]
    except ValueError:
        docs = []
        for line in text.splitlines():
            if line.startswith("{"):
                try:
                    docs.append(json.loads(line))
                except ValueError:
                    raise SystemExit(f"a line isn't whole, so nothing was taken in: {line[:80]}") from None
    return {d["id"]: d["data"] for d in docs if isinstance(d, dict) and "id" in d and isinstance(d.get("data"), dict)}


def answers(a: argparse.Namespace) -> None:
    data, got = read(), rows(Path(a.file).read_text(encoding="utf-8"))
    new = 0
    for q in data["questions"]:
        d = got.get("q-" + q["id"])
        if d is None:
            continue
        said = {k: d.get(k) or "" for k in ("pick", "note", "at")}
        old = q.get("answer")
        if not (said["pick"] or said["note"]):  # taken back
            if old:
                q.pop("answer")
                q.pop("done", None)
                new += 1
                print(f"{q['id']}: the owner took the answer back, so it is open again")
        elif said != old:
            q["answer"] = said
            q.pop("done", None)  # a changed answer is acted on again
            new += 1
            print(told(q))
    if new:
        write(data)
    print(f"{new} new. Act on each, then: python tools/owner_questions.py done <id> --did \"...\"")


def told(q: dict) -> str:
    """One answered question: what was asked, what the owner said, what was promised for it."""
    s = q["answer"]
    then = next((x["then"] for x in q["answers"] if x["label"] == s["pick"]), "")
    return "\n".join([f"{q['id']}  [{q['build']}]  {q['title']}", f"  said: {KINDS.get(s['pick'], s['pick']) or KINDS['own']}"]
                     + ([f"  note: {s['note']}"] if s["note"] else []) + ([f"  promised: {then}"] if then else []))


def done(a: argparse.Namespace) -> None:
    data = read()
    q = find(data, a.id)
    if not q.get("answer"):
        raise SystemExit(f"{a.id} has no answer yet. Settled without the owner? Then: drop {a.id} --why \"...\"")
    if not a.did.strip():
        raise SystemExit("--did: say what the answer changed")
    q["done"] = {"did": a.did, "at": now()}
    write(data)
    print(f"{a.id}: done. The tab shows it under Answered. Save the fact where agents look too: python tools/ledger.py add combos")


def drop(a: argparse.Namespace) -> None:
    data = read()
    q = find(data, a.id)
    data["questions"].remove(q)
    data.setdefault("dropped", []).append({**q, "why_dropped": a.why, "dropped": now()})
    write(data)
    print(f"{a.id} is off the tab. It is kept under `dropped` in the file.")


def show(_: argparse.Namespace) -> None:
    asked = read()["questions"]
    waiting = [q for q in asked if q.get("answer") and not q.get("done")]
    for q in waiting:
        print(told(q))
    for q in asked:
        if not q.get("answer"):
            print(f"{q['id']}  open  [{q['build']}]  {q['title']}")
    print(f"{sum(not q.get('answer') for q in asked)} open, {len(waiting)} answered and not acted on, {sum(bool(q.get('done')) for q in asked)} done.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("example").set_defaults(run=lambda _: print(json.dumps(EXAMPLE, ensure_ascii=False, indent=1)))
    q = s.add_parser("add")
    q.add_argument("file")
    g = q.add_mutually_exclusive_group()
    g.add_argument("--top", action="store_true")
    g.add_argument("--after")
    q.set_defaults(run=add)
    s.add_parser("now").set_defaults(run=show)
    q = s.add_parser("answers")
    q.add_argument("file")
    q.set_defaults(run=answers)
    q = s.add_parser("done")
    q.add_argument("id")
    q.add_argument("--did", required=True)
    q.set_defaults(run=done)
    q = s.add_parser("drop")
    q.add_argument("id")
    q.add_argument("--why", required=True)
    q.set_defaults(run=drop)
    a = p.parse_args()
    a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
