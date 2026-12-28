#!/usr/bin/env python3
"""Hideout decorations: the game's list, which ones the owner has, how big they are, and a check of a .hideout file before it is imported.

  python tools/decorations.py list [<words>] [--category <name>] [--owned]     names, cost, variations and sizes
  python tools/decorations.py own <file.tsv | ->                               save what the owner has. Columns: name, category, status, note
  python tools/decorations.py sizes <file.json>                                save measured sizes: {name: [{"box": [x0, x1, y0, y1, z0, z1]}, ...]}
  python tools/decorations.py check <file.hideout>                             names, variations, what isn't owned or in PoE2

The game's list is the table `decoration` of the game database (python tools/get.py decorations). What is saved goes to the private folder and
shows up in the records database: `decoration_owned` (status owned, in use, gone, or unread where a name couldn't be read) and `decoration_size`.
The newest row of a decoration counts. Sizes are in the units of a .hideout file; a person is about 18 high.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import client_tables  # noqa: E402
import datasets  # noqa: E402
import paths  # noqa: E402

FILE = "hideout-decorations/decorations.tsv"
COLUMNS = ["id", "name", "category", "paid", "variations", "hideouts", "picture"]
OWN = ["seen_at", "decoration_id", "name", "category", "status", "note"]
SIZE = ["decoration_id", "name", "variation", "width", "depth", "height", "game_version"]
STATUS = ("owned", "in use", "gone", "unread")
IN_POE2 = "bool_57"   # nobody has named this column yet. It agrees with poe2db on every decoration compared, and PoE1's own pieces lack it


# ---------------------------------------------------------------- the game's list
def from_export(folder: Path) -> list[list]:
    """Every decoration that exists in PoE2, from the client's tables."""
    read = lambda t: client_tables.read_csv(folder, t)
    mtx = {r["rownum"]: r for r in read("MtxTypeGameSpecific")}
    names, groups, areas = read("MtxTypes"), read("HideoutDoodadCategory"), read("WorldAreas")
    homes = [areas[int(h["HideoutArea"])]["Name"] if h["HideoutArea"] else "" for h in read("Hideouts")]
    out = []
    for d in read("HideoutDoodads"):
        m = mtx[d["MtxTypeGameSpecific"]]
        name = names[int(m["Type"])]["Name"]
        if d[IN_POE2] != "1" or not name or "[DNT" in name or "Test Pole" in name:
            continue
        looks = len(json.loads(d["Variation_AOFiles"] or "[]"))
        out.append([m["HASH32"], name, groups[int(d["Category"])]["Name"] if d["Category"] else "", int(d["IsNonMasterDoodad"] == "1"), looks,
                    "; ".join(homes[i] for i in client_tables.keys(d["Hideout"])), m["DDSFile"]])
    if len({r[0] for r in out}) != len(out):
        raise SystemExit("two decorations share an id: the client's table changed, so read it again before trusting it")
    return sorted(out, key=lambda r: (r[2], r[1], r[0]))


def build(folder: Path) -> None:
    rows = from_export(folder)
    if not rows:
        raise SystemExit(f"no decoration has {IN_POE2} = 1: the client's table changed")
    file = datasets.DATA / FILE
    file.parent.mkdir(parents=True, exist_ok=True)
    client_tables.write_tsv(file, COLUMNS, rows)
    datasets.stamp(file.parent, [datasets.pin("dat-export")])


def table() -> list[dict]:
    import db
    file = datasets.DATA / FILE
    if not file.exists():
        raise SystemExit("The game's decorations aren't here yet: python tools/get.py decorations")
    return db.rows(file)


# ---------------------------------------------------------------- what was saved
def newest(kind: str, *key: str) -> dict[tuple, dict]:
    """The newest saved row of each key. A name that couldn't be read has no id, so its own words name it."""
    import records
    records.sync([kind])
    out: dict[tuple, dict] = {}
    for r in sorted(records.rows(kind), key=lambda r: r.get("seen_at", "")):
        out[tuple(r[k] for k in key) if r["decoration_id"] else (r["name"],)] = r
    return out


def owned() -> dict[str, dict]:
    """{decoration id: its newest row} of what the owner has."""
    return {r["decoration_id"]: r for r in newest("decorations-owned", "decoration_id").values() if r["decoration_id"] and r["status"] in ("owned", "in use")}


def save(folder: str, stem: str, header: list[str], rows: list[list]) -> Path:
    file = paths.adding(paths.private("hideout", folder, f"{stem}.tsv"))
    file.parent.mkdir(parents=True, exist_ok=True)
    client_tables.write_tsv(file, header, rows)
    return file


def named(rows: list[dict], name: str, category: str = "") -> dict:
    """The one decoration of that name. A name several share needs its category or its id."""
    found = [r for r in rows if r["id"] == name] or [r for r in rows if r["name"].lower() == name.lower() and category.lower() in ("", r["category"].lower())]
    if len(found) != 1:
        raise SystemExit(f"{name!r} is {'no decoration of PoE2' if not found else 'the name of several: ' + ', '.join(r['id'] + ' in ' + r['category'] for r in found)}")
    return found[0]


def own(lines: list[dict], at: str = "") -> Path:
    """Save rows of name, category, status and note. Every name is checked before anything is written."""
    all_, at, out = table(), at or f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}", []
    for r in lines:
        status = (r.get("status") or "owned").strip()
        if status not in STATUS:
            raise SystemExit(f"{r['name']}: the status is one of {', '.join(STATUS)}, not {status!r}")
        d = {"id": "", "name": r["name"], "category": r.get("category") or ""} if status == "unread" else named(all_, r["name"].strip(), (r.get("category") or "").strip())
        out.append([r.get("seen_at") or at, d["id"], d["name"], d["category"], status, r.get("note") or ""])
    if not out:
        raise SystemExit("nothing to save")
    return save("owned", "owned", OWN, out)


def sizes(found: dict[str, list]) -> Path:
    """Save the boxes measured on the game's models, one row for each variation."""
    all_, out = table(), []
    for name, looks in found.items():
        same = [r for r in all_ if r["name"] == name]
        if len(same) != 1:
            print(f"left out {name}: {len(same)} decorations have that name", file=sys.stderr)
            continue
        for n, look in enumerate(looks):
            if look and (b := look.get("box")):
                out.append([same[0]["id"], name, n, round(b[1] - b[0], 1), round(b[3] - b[2], 1), round(max(0, -b[4]), 1), client_tables.VERSION])
    return save("sizes", "sizes", SIZE, out)


# ---------------------------------------------------------------- a file for the game
def placed(text: str) -> tuple[str, list[tuple[str, dict]]]:
    """(the hideout, every object) of a .hideout file. The same name comes back many times in it, so a plain dict would lose most."""
    whole = dict(json.loads(text, object_pairs_hook=lambda pairs: pairs))
    return whole["hideout_name"], [(n, dict(v)) for n, v in whole["doodads"]]


def check(text: str) -> list[str]:
    """What the game would refuse or leave out."""
    home, objects = placed(text)
    known, have, out = {r["id"]: r for r in table()}, owned(), []
    for name, o in objects:
        d = known.get(str(o["hash"]))
        if not d:
            out.append(f"{name}: hash {o['hash']} is no decoration of PoE2")
        elif d["name"] != name:
            out.append(f"{name}: hash {o['hash']} is {d['name']}")
        else:
            if o.get("fv", 0) >= max(1, int(d["variations"])):
                out.append(f"{name}: variation {o['fv']}, but it has {d['variations']}")
            if have and d["id"] not in have:
                out.append(f"{name}: not in what the owner has")
    out = list(dict.fromkeys(out))
    print(f"{home}: {len(objects)} objects, {len({n for n, _ in objects})} different{'' if have else '. Nothing is saved about what the owner has, so that was not checked'}")
    return out


def show(words: str, category: str, only_owned: bool) -> None:
    have, size = owned(), {}
    for (id_, *_), r in sorted(newest("decoration-sizes", "decoration_id", "variation").items(), key=lambda x: int(x[1]["variation"])):
        size.setdefault(id_, []).append(f"{r['variation']}: {float(r['width']):.0f} x {float(r['depth']):.0f}, {float(r['height']):.0f} high")
    n = 0
    for r in table():
        if all(w in f"{r['name']} {r['category']}".lower() for w in words.lower().split()) and category.lower() in r["category"].lower() and (not only_owned or r["id"] in have):
            n += 1
            print(f"{r['name']}  [{r['category']}]  {'paid' if r['paid'] == '1' else 'free'}, {r['variations']} looks{', ' + have[r['id']]['status'] if r['id'] in have else ''}"
                  + (f"\n    {'; '.join(size[r['id']])}" if r["id"] in size else ""))
    print(f"{n} decorations")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("words", nargs="?", default="")
    p.add_argument("--category", default="")
    p.add_argument("--owned", action="store_true")
    for name in ("own", "sizes", "check"):
        sub.add_parser(name).add_argument("file")
    a = ap.parse_args()
    if a.cmd == "list":
        show(a.words, a.category, a.owned)
        return 0
    text = sys.stdin.read() if a.file == "-" else Path(a.file).read_text(encoding="utf-8-sig")
    if a.cmd == "check":
        wrong = check(text)
        print("\n".join(wrong) or "Every name, hash and variation is right.")
        return bool(wrong)
    file = own(list(csv.DictReader(re.sub(r"\r\n?", "\n", text).splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE))) if a.cmd == "own" else sizes(json.loads(text))
    print(f"saved {paths.shown(file)}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
