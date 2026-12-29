#!/usr/bin/env python3
"""Hideout decorations: the game's list, which ones the owner has and how big they are. Layouts and .hideout files are tools/hideout.py.

  python tools/decorations.py list [<words>] [--category <name>] [--owned]     names, cost, variations and sizes
  python tools/decorations.py own <file.tsv | ->                               save what the owner has. Columns: name, category, status, note

Agents ask with `python tools/ask.py get_decorations` and save with `save_decorations`.
The game's list is the table `decoration` of the game database (python tools/get.py decorations). What is saved goes to the private folder and
shows up in the records database: `decoration_owned` (status owned, in use, gone, or unread where a name couldn't be read) and `decoration_size`.
The newest row of a decoration counts. Sizes are in the units of a .hideout file; a person is about 18 high.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import client_tables  # noqa: E402
import datasets  # noqa: E402
import paths  # noqa: E402

FILE = "hideout-decorations/decorations.tsv"
COLUMNS = ["id", "name", "category", "paid", "variations", "hideouts", "picture", "models"]
OWN = ["seen_at", "decoration_id", "name", "category", "status", "note"]
SIZE = ["decoration_id", "name", "variation", "left", "right", "front", "back", "lowest", "height", "outline", "game_version"]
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
        models = json.loads(d["Variation_AOFiles"] or "[]")
        out.append([m["HASH32"], name, groups[int(d["Category"])]["Name"] if d["Category"] else "", int(d["IsNonMasterDoodad"] == "1"), len(models),
                    "; ".join(homes[i] for i in client_tables.keys(d["Hideout"])), m["DDSFile"], ";".join(models)])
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


_last = ""


def now() -> str:
    """The time, and never the same one twice: the newest save counts, and Windows' clock can stand still between two."""
    global _last
    at = datetime.now(timezone.utc)
    while f"{at:%Y-%m-%dT%H:%M:%S.%fZ}" <= _last:
        at += timedelta(microseconds=1)
    _last = f"{at:%Y-%m-%dT%H:%M:%S.%fZ}"
    return _last


def save(folder: str, stem: str, header: list[str], rows: list[list]) -> Path:
    """Always a new file, so that two saves of one process are both kept."""
    file = paths.private("hideout", folder, f"{stem}.{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{secrets.token_hex(3)}.tsv")
    file.parent.mkdir(parents=True, exist_ok=True)
    client_tables.write_tsv(file, header, rows)
    return file


def named(rows: list[dict], name: str, category: str = "") -> dict:
    """The one decoration of that name. A name several share needs its category or its id."""
    found = [r for r in rows if r["id"] == name] or [r for r in rows if r["name"].lower() == name.lower() and category.lower() in ("", r["category"].lower())]
    if len(found) != 1:
        raise SystemExit(f"{name!r} is {'no decoration of PoE2' if not found else 'the name of several: ' + ', '.join(r['id'] + ' in ' + r['category'] for r in found)}")
    return found[0]


def owning(lines: list[dict], at: str = "") -> list[list]:
    """The rows to save, from name, category, status and note. Every name is checked first, so one mistake saves nothing."""
    all_, at, out = table(), at or now(), []
    for r in lines:
        status = (r.get("status") or "owned").strip()
        if status not in STATUS:
            raise SystemExit(f"{r['name']}: the status is one of {', '.join(STATUS)}, not {status!r}")
        d = {"id": "", "name": r["name"], "category": r.get("category") or ""} if status == "unread" else named(all_, r["name"].strip(), (r.get("category") or "").strip())
        out.append([r.get("seen_at") or at, d["id"], d["name"], d["category"], status, r.get("note") or ""])
    if not out:
        raise SystemExit("nothing to save")
    return out


def own(lines: list[dict], at: str = "") -> Path:
    return save("owned", "owned", OWN, owning(lines, at))


def sizes(found: dict[str, list]) -> Path:
    """Save what was measured on the game's models, one row for each look: {decoration id: [{"box": [x0, x1, y0, y1, z0, z1], "outline": [...]}]}.
    A model's front is its own -y and its z points down."""
    names, out = {r["id"]: r["name"] for r in table()}, []
    for id_, looks in found.items():
        for n, look in enumerate(looks):
            if look and (b := look.get("box")):
                out.append([id_, names[id_], n, *b[:4], round(-b[5], 1), round(max(0, -b[4]), 1), json.dumps(look.get("outline") or [], separators=(",", ":")), client_tables.VERSION])
    return save("sizes", "sizes", SIZE, out)


def size() -> dict[tuple[str, int], dict]:
    """{(decoration id, look): its measured size}, numbers as numbers and the outline as a list of triangles and circles."""
    out = {}
    for r in newest("decoration-sizes", "decoration_id", "variation").values():
        out[r["decoration_id"], int(r["variation"])] = {**{k: float(r[k]) for k in ("left", "right", "front", "back", "lowest", "height")}, "outline": json.loads(r["outline"] or "[]")}
    return out


def pick(words: str = "", category: str = "", have: str = "any") -> list[dict]:
    """The game's decorations that have all the words, each with `status` (empty when the owner doesn't have it) and `sizes`."""
    mine, big, out = owned(), {}, []
    for (id_, n), z in sorted(size().items()):
        big.setdefault(id_, []).append({"look": n, "wide": round(z["right"] - z["left"]), "deep": round(z["back"] - z["front"]), "high": round(z["height"])})
    for r in table():
        status = mine.get(r["id"], {}).get("status", "")
        if all(w in f"{r['name']} {r['category']}".lower() for w in words.lower().split()) and category.lower() in r["category"].lower() and have in ("any", "owned" if status else "missing"):
            out.append({**r, "status": status, "sizes": big.get(r["id"], [])})
    return out


def show(words: str, category: str, only_owned: bool) -> None:
    found = pick(words, category, "owned" if only_owned else "any")
    for r in found:
        print(f"{r['name']}  [{r['category']}]  {'paid' if str(r['paid']) == '1' else 'free'}, {r['variations']} looks{', ' + r['status'] if r['status'] else ''}"
              + ("\n    " + "; ".join(f"{z['look']}: {z['wide']} x {z['deep']}, {z['high']} high" for z in r["sizes"]) if r["sizes"] else ""))
    print(f"{len(found)} decorations")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("words", nargs="?", default="")
    p.add_argument("--category", default="")
    p.add_argument("--owned", action="store_true")
    sub.add_parser("own").add_argument("file")
    a = ap.parse_args()
    if a.cmd == "list":
        show(a.words, a.category, a.owned)
        return 0
    text = sys.stdin.read() if a.file == "-" else Path(a.file).read_text(encoding="utf-8-sig")
    file = own(list(csv.DictReader(re.sub(r"\r\n?", "\n", text).splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE)))
    print(f"saved {paths.shown(file)}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
