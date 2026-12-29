#!/usr/bin/env python3
"""The menu of the owner's app: which pages it holds, in which group, and what is put away.

  python tools/app_menu.py now        every page by group, and what is hidden
  python tools/app_menu.py example        a filled-in page to copy: write yours to a file in the same shape
  python tools/app_menu.py save <file.json> [--top | --after <id>]        put a page on the menu, or change the one with the same id
  python tools/app_menu.py set <id> <field> <value>        change one field of a page, group or stand-in, such as `updated` or `group`. "" empties it
  python tools/app_menu.py drop <id> --why "..."        take a page off
  python tools/app_menu.py hide <id> --why "..."        put a page or a section away for now. The app shows why
  python tools/app_menu.py unhide <id>
  python tools/app_menu.py take        read in a menu.json that somebody changed by hand

The menu is the table app_menu: every change is a new row. The app reads app/menu.json, which is made from it here, so never edit that file.
A new page shows at the app's next opening, without publishing. The fields: projects/app/README.md, "Adding a page". Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import records  # noqa: E402

ABOUT = "Made by python tools/app_menu.py from the table app_menu. Never edit it: change the menu with that command. projects/app/README.md has the fields."
EXAMPLE = {"id": "atlas-notes", "group": "game", "kind": "page", "icon": "map", "title": "What to take on the atlas", "blurb": "One sentence: what the page tells the owner.",
           "file": "atlas-notes/index.html", "css": ["app/pages/common.css"], "updated": "2026-01-31", "first": False}
FIELDS = {"id", "group", "kind", "icon", "title", "blurb", "file", "css", "feed", "to", "link", "first", "updated"}
NEEDS = ("group", "kind", "icon", "title", "blurb", "updated")
WHAT = {"pages": "page", "groups": "group"}


def file() -> Path:
    return paths.private("app", "menu.json")


def rows() -> list[dict]:
    """Every page, group, section and stand-in that counts, the dropped ones too."""
    return [{k: v for k, v in r.items() if k not in ("at", "place")} for r in records.kept("app-menu")]


def menu(found: list[dict]) -> dict:
    """What the app reads."""
    on = [r for r in found if not r.get("dropped")]
    clean = lambda r, *off: {k: v for k, v in r.items() if k not in ("what", "hidden", *off)}  # noqa: E731
    return {"about": ABOUT, "hidden": {r["id"]: r["hidden"] for r in on if r.get("hidden")},
            "stand_ins": {r["id"]: clean(r, "id") for r in on if r["what"] == "stand_in"},
            **{many: [clean(r) for r in on if r["what"] == one] for many, one in (("groups", "group"), ("pages", "page"))}}


def of_file(data: dict) -> list[dict]:
    """The rows a menu.json stands for."""
    put_away = dict(data.get("hidden") or {})
    out = [{"what": one, **x} | ({"hidden": put_away.pop(x["id"])} if x["id"] in put_away and one == "page" else {}) for many, one in WHAT.items() for x in data[many]]
    out += [{"what": "stand_in", "id": i, **x} for i, x in (data.get("stand_ins") or {}).items()]
    return out + [{"what": "section", "id": i, "hidden": why} for i, why in put_away.items()]


def by_hand() -> bool:
    """Has somebody changed the file since it was made from the table?"""
    if not file().exists():
        return False
    there, ours = json.loads(file().read_text(encoding="utf-8")), menu(rows())
    return any(there.get(k) != ours[k] for k in ("hidden", "stand_ins", "groups", "pages"))


def write(found: list[dict]) -> None:
    if by_hand():
        raise SystemExit("app/menu.json was changed by hand, so nothing was saved. Read that in first: python tools/app_menu.py take")
    records.keep("app-menu", found)
    paths.write_json(file(), menu(found))


def faults(p: dict, found: list[dict]) -> list[str]:
    """What keeps a page off the menu. Empty: it can go on."""
    out = [f"unknown field {k!r}" for k in p if k not in FIELDS] + [f"{k}: missing" for k in NEEDS if not p.get(k)]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(p.get("id", ""))):
        out.append("id: small letters, digits and single hyphens")
    groups = [r["id"] for r in found if r["what"] == "group" and not r.get("dropped")]
    if p.get("group") and p["group"] not in groups:
        out.append(f"group: one of {', '.join(groups)}")
    if p.get("kind") not in (None, "page", "live"):
        out.append("kind: page or live")
    if p.get("kind") == "live" and not p.get("link"):
        out.append("link: missing, a live page is another artifact")
    if p.get("kind") == "page":
        out += [f"{x}: no such file in the private folder" for x in [p.get("file") or "file", *(p.get("css") or [])] if not paths.private(*x.split("/")).is_file()]
    try:
        date.fromisoformat(str(p.get("updated")))
    except ValueError:
        out.append("updated: a date like 2026-01-31")
    return out


def find(found: list[dict], which: str, *what: str) -> dict:
    hit = next((r for r in found if r["id"] == which and not r.get("dropped") and r["what"] in (what or ("page", "group", "stand_in"))), None)
    if not hit:
        raise SystemExit(f"nothing on the menu is called {which!r}: python tools/app_menu.py now")
    return hit


def save(a: argparse.Namespace) -> str:
    try:
        page = json.loads(Path(a.file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"{a.file} can't be read: {e}") from None
    found = rows()
    if bad := faults(page, found) if isinstance(page, dict) else ["the file holds no page: see `app_menu.py example`"]:
        raise SystemExit("Not saved:\n  " + "\n  ".join(bad))
    if a.after:
        find(found, a.after, "page")
    old = next((r for r in found if (r["what"], r["id"]) == ("page", page["id"])), None)
    at = found.index(old) if old else len(found)
    if old:
        found.remove(old)
    if a.top:
        at = 0
    elif a.after and a.after != page["id"]:
        at = found.index(find(found, a.after, "page")) + 1
    found.insert(at, {"what": "page", **page} | ({"hidden": old["hidden"]} if old and old.get("hidden") else {}))
    write(found)
    return f"{'Changed' if old else 'Added'}: {page['title']}. The app shows it at its next opening."


def change(a: argparse.Namespace) -> str:
    found = rows()
    r = find(found, a.id)
    if a.field in ("id", "what", "hidden", "css", "to"):
        raise SystemExit("change that with `hide` or `unhide`" if a.field == "hidden" else f"{a.field} can't be set alone: save the whole page")
    r[a.field] = {"true": True, "false": False}.get(a.value.lower(), a.value)
    if a.value == "":
        del r[a.field]
    if r["what"] == "page" and (bad := faults({k: v for k, v in r.items() if k not in ("what", "hidden")}, found)):
        raise SystemExit("Not saved:\n  " + "\n  ".join(bad))
    write(found)
    return f"{a.id}: {a.field} is {a.value or 'empty'}"


def drop(a: argparse.Namespace) -> str:
    found = rows()
    find(found, a.id, "page").update(dropped=date.today().isoformat(), why_dropped=a.why)
    write(found)
    return f"{a.id} is off the menu. Its page and its row stay."


def hide(a: argparse.Namespace) -> str:
    found = rows()
    r = next((r for r in found if r["id"] == a.id and r["what"] in ("page", "section") and not r.get("dropped")), None)
    if not r:   # the app's code names its sections, so any other id is one
        found.append(r := {"what": "section", "id": a.id})
    r["hidden"] = a.why
    write(found)
    return f"{a.id} is put away. Back with: python tools/app_menu.py unhide {a.id}"


def unhide(a: argparse.Namespace) -> str:
    found = rows()
    gone = [r for r in found if r["id"] == a.id and r.pop("hidden", None)]
    if not gone:
        raise SystemExit(f"{a.id} isn't put away")
    write(found)
    return f"{a.id} is back at the app's next opening"


def take(_: argparse.Namespace) -> str:
    now, was = of_file(json.loads(file().read_text(encoding="utf-8"))), rows()
    have = {(r["what"], r["id"]) for r in now}
    left = [r if r.get("dropped") or r["what"] == "section" else {**r, "dropped": date.today().isoformat(), "why_dropped": "taken out of menu.json by hand"}
            for r in was if (r["what"], r["id"]) not in have]
    for r in left:
        if r["what"] == "section":
            r.pop("hidden", None)
    n = records.keep("app-menu", now + left)
    paths.write_json(file(), menu(rows()))
    return f"{n} new rows"


def show(_: argparse.Namespace) -> str:
    m = menu(rows())
    out = []
    for g in m["groups"]:
        out.append(f"{g['id']}: {g['name']}{' (archive)' if g.get('old') else ''}")
        out += [f"  {p['id']}  {p['kind']}  {p['updated']}  {p['title']}" for p in m["pages"] if p["group"] == g["id"]]
    out += [f"HIDDEN {i}: {why}" for i, why in m["hidden"].items()]
    return "\n".join([*out, *(["app/menu.json was changed by hand: python tools/app_menu.py take"] if by_hand() else [])])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("now").set_defaults(run=show)
    s.add_parser("example").set_defaults(run=lambda _: json.dumps(EXAMPLE, ensure_ascii=False, indent=1))
    q = s.add_parser("save")
    q.add_argument("file")
    g = q.add_mutually_exclusive_group()
    g.add_argument("--top", action="store_true")
    g.add_argument("--after")
    q.set_defaults(run=save)
    q = s.add_parser("set")
    for x in ("id", "field", "value"):
        q.add_argument(x)
    q.set_defaults(run=change)
    for name, do in (("drop", drop), ("hide", hide)):
        q = s.add_parser(name)
        q.add_argument("id")
        q.add_argument("--why", required=True)
        q.set_defaults(run=do)
    q = s.add_parser("unhide")
    q.add_argument("id")
    q.set_defaults(run=unhide)
    s.add_parser("take").set_defaults(run=take)
    a = p.parse_args()
    print(a.run(a))


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
