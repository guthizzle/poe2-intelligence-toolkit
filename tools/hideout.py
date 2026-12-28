#!/usr/bin/env python3
"""Hideout layouts: save them as rows, change one piece at a time, check them against the game's own shapes, write the .hideout file and draw it.

  python tools/hideout.py layouts                                   every saved layout
  python tools/hideout.py show <layout>                             its pieces, numbered
  python tools/hideout.py save <layout> <file.hideout>              save an exported or written file as a layout
  python tools/hideout.py put <layout> "<decoration>" --right 40 --up 25 [--facing 0] [--look 1]
  python tools/hideout.py move <layout> <number> [--right ...] [--up ...] [--facing ...] [--look ...]
  python tools/hideout.py remove <layout> <number>
  python tools/hideout.py check <layout>                            what the game would refuse, what touches, what blocks portals and people
  python tools/hideout.py write <layout> [--out <file.hideout>]     the file to import, after the same check
  python tools/hideout.py preview <layout> <picture.jpg> [--look-at 0 30 --distance 640]     drawn from the game's models
  python tools/hideout.py measure ["<decoration>" ...]              read sizes from the game's models into the database

<layout> is a saved layout's name or a .hideout file. put, move and remove take --save-as <name>, which leaves the old layout alone.
Agents have the same as tools: get_hideout, save_hideout, set_hideout_piece, check_hideout, make_hideout_file (python tools/ask.py).

Places are as the player sees them: right and up from the waypoint, in the units of a .hideout file (a person is about 18 high).
Facing is in degrees: 0 looks at the viewer, 90 to the right, 180 away. Every save is a new row set of the table hideout_piece in the
records database, so nothing is overwritten.

Limits: it knows the walkable edge of the Alpine Plateau only, and the places of the map portals for the Throne of the Ruler device only. It
doesn't know the trees and rocks a hideout comes with. Nothing here has seen the layout in game.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decorations  # noqa: E402
import paths  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ["saved_at", "layout", "hideout", "hideout_hash", "number", "decoration_id", "name", "x", "y", "turn", "variation"]
ONCE_ROUND, SLANT = 65536, math.sqrt(2)
AWAY_FROM_PORTAL, LANDING, LANDING_CLEAR, EDGE_CLEAR = 12, 10, 12, 4
TOUCH = 1.6          # units two shapes may share: the client rounds its outlines to whole units, and a person's feet are a guess
PERSON = 3           # radius of a person's feet
TREE = (40, 30)      # a model without an outline that is higher and wider than this is a tree: only its trunk is in the way
TRUNK = 7
FLAT = 2             # lower than this is walked over
PORTALS = {"Throne of the Ruler Map Device": [(side * r, u) for side in (-1, 1) for r, u in ((21, -33), (42, -26), (53, -4))]}   # from the device, measured on a screenshot
EDGES = {"Alpine Plateau Hideout": ((416, 384), (((142, -57), (36, -180)), ((65, 193), (142, 110)), ((-143, 151), (-74, 193)), ((-143, -108), (-19, -180))))}   # right, up from that x, y, read off the minimap
VISITORS = "Ange"    # whoever joins to trade appears in front of this one


# ---------------------------------------------------------------- places
def seen(dx: float, dy: float) -> tuple[float, float]:
    """(right, up) on the screen of a step in the file's x and y."""
    return (dx - dy) / SLANT, (dx + dy) / SLANT


def stored(right: float, up: float) -> tuple[float, float]:
    return (up + right) / SLANT, (up - right) / SLANT


def facing(turn: int) -> int:
    return round(turn * 360 / ONCE_ROUND + 45) % 360


def turned(degrees: float) -> int:
    return round((degrees - 45) / 360 * ONCE_ROUND) % ONCE_ROUND


class Layout:
    def __init__(self, name: str, hideout: str, hideout_hash: int, pieces: list[dict]):
        self.name, self.hideout, self.hash, self.pieces = name, hideout, hideout_hash, pieces

    def middle(self) -> tuple[int, int]:
        for p in self.pieces:
            if p["name"] == "Waypoint":
                return p["x"], p["y"]
        raise SystemExit(f"{self.name} has no Waypoint, and places are counted from it")

    def view(self) -> list[dict]:
        """Every piece with its number and its place as the player sees it."""
        x, y = self.middle()
        out = []
        for n, p in enumerate(self.pieces, 1):
            right, up = seen(p["x"] - x, p["y"] - y)
            out.append({"number": n, "name": p["name"], "right": round(right, 1), "up": round(up, 1), "facing": facing(p["turn"]), "look": p["variation"]})
        return out


# ---------------------------------------------------------------- files and rows
def parse(text: str, name: str) -> Layout:
    """A .hideout file. The same decoration comes back many times in it as the same key, so a plain dict would lose most."""
    try:
        whole = dict(json.loads(text, object_pairs_hook=lambda pairs: pairs))
        pieces = [{"decoration_id": str(v["hash"]), "name": n, "x": int(v["x"]), "y": int(v["y"]), "turn": int(v["r"]), "variation": int(v.get("fv", 0))}
                  for n, v in ((n, dict(v)) for n, v in whole["doodads"])]
        return Layout(name, whole["hideout_name"], int(whole["hideout_hash"]), pieces)
    except (ValueError, KeyError, TypeError) as e:
        raise SystemExit(f"{name} is not a .hideout file the game wrote: {type(e).__name__}") from None


def text(layout: Layout) -> str:
    """The file as the game writes it."""
    body = ",\n".join(f"    {json.dumps(p['name'], ensure_ascii=False)}: {{\n      \"hash\": {p['decoration_id']},\n      \"x\": {p['x']},\n      \"y\": {p['y']},\n      \"r\": {p['turn']},\n      \"fv\": {p['variation']}\n    }}"
                      for p in layout.pieces)
    return f'{{\n  "version": 1,\n  "language": "English",\n  "hideout_name": {json.dumps(layout.hideout)},\n  "hideout_hash": {layout.hash},\n  "doodads": {{\n{body}\n  }}\n}}'


def saved() -> dict[str, list[dict]]:
    """{layout: the rows of its newest save}."""
    import records
    records.sync(["hideout-layouts"])
    saves: dict[str, dict[str, list[dict]]] = {}
    for r in records.rows("hideout-layouts"):
        saves.setdefault(r["layout"], {}).setdefault(r["saved_at"], []).append(r)
    return {name: sorted(s[max(s)], key=lambda r: int(r["number"])) for name, s in saves.items()}


def read(what: str) -> Layout:
    """A saved layout by its name, or a .hideout file."""
    if what.lower().endswith(".hideout"):
        file = Path(what) if Path(what).is_absolute() else ROOT / what
        try:
            return parse(file.read_text(encoding="utf-8-sig"), file.stem)
        except (OSError, UnicodeError):
            raise LookupError(f"there is no readable file {Path(what).name[:80]}") from None
    all_ = saved()
    name = next((n for n in all_ if n.lower() == what.lower()), None)
    if not name:
        raise LookupError(f"no layout is saved as {what[:80]!r}" + (f". Saved: {', '.join(sorted(all_))}" if all_ else ". None is saved yet"))
    rows = all_[name]
    return Layout(name, rows[0]["hideout"], int(rows[0]["hideout_hash"]),
                  [{**{k: r[k] for k in ("decoration_id", "name")}, **{k: int(r[k]) for k in ("x", "y", "turn", "variation")}} for r in rows])


def save(layout: Layout) -> Path:
    at = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.%fZ}"
    return decorations.save("layouts", "layout", COLUMNS, [[at, layout.name, layout.hideout, layout.hash, n, p["decoration_id"], p["name"], p["x"], p["y"], p["turn"], p["variation"]]
                                                          for n, p in enumerate(layout.pieces, 1)])


# ---------------------------------------------------------------- changes
def change(layout: Layout, action: str, name: str = "", number: int = 0, right=None, up=None, face=None, look=None) -> dict:
    """Put, move or remove one piece of `layout`. Returns the piece as it is now (as it was, when removed)."""
    if action == "put":
        d = decorations.named(decorations.table(), name)
        if right is None or up is None:
            raise SystemExit("a new piece needs its place: right and up from the waypoint")
        layout.pieces.append({"decoration_id": d["id"], "name": d["name"], "x": 0, "y": 0, "turn": turned(0), "variation": 0})
        number = len(layout.pieces)
    if not 1 <= number <= len(layout.pieces):
        raise SystemExit(f"{layout.name} has pieces 1 to {len(layout.pieces)}, not {number}")
    p = layout.pieces[number - 1]
    if name and p["name"].lower() != name.lower() and p["decoration_id"] != name:
        raise SystemExit(f"piece {number} is {p['name']}, not {name}")
    if p["name"] == "Waypoint" and (action == "remove" or right is not None or up is not None):
        raise SystemExit("every place is counted from the Waypoint, so it stays")
    was = layout.view()[number - 1]
    if action == "remove":
        layout.pieces.pop(number - 1)
        return was
    x0, y0 = layout.middle()
    if right is not None or up is not None:
        dx, dy = stored(was["right"] if right is None else right, was["up"] if up is None else up)
        p["x"], p["y"] = round(x0 + dx), round(y0 + dy)
    if face is not None:
        p["turn"] = turned(face)
    if look is not None:
        p["variation"] = look
    return layout.view()[number - 1]


# ---------------------------------------------------------------- shapes
def ring(x: float, y: float, r: float) -> list[tuple[float, float]]:
    return [(x + r * math.cos(k * math.pi / 8), y + r * math.sin(k * math.pi / 8)) for k in range(16)]


def ground(row: dict, category: str, z: dict | None) -> list[list[tuple[float, float]]]:
    """Where nobody can walk, as convex shapes round the piece's own middle. Empty: walked over, or never measured."""
    if category == "NPCs":
        return [ring(0, 0, PERSON)]
    if not z:
        return []
    if z["outline"]:
        return [ring(*o) if len(o) == 3 else [(o[0], o[1]), (o[2], o[3]), (o[4], o[5])] for o in z["outline"]]
    if z["height"] < FLAT:
        return []
    a, b, c, d = z["left"], z["right"], z["front"], z["back"]
    if z["height"] > TREE[0] and min(b - a, d - c) > TREE[1]:
        return [ring(0, 0, TRUNK)]
    return [[(a, c), (b, c), (b, d), (a, d)]]


def placed(shape: list[tuple[float, float]], v: dict) -> list[tuple[float, float]]:
    a = math.radians(v["facing"])
    return [(v["right"] + x * math.cos(a) - y * math.sin(a), v["up"] + x * math.sin(a) + y * math.cos(a)) for x, y in shape]


def shared(a: list, b: list) -> float:
    """How deep two convex shapes are in each other; 0 or less when apart."""
    deep = math.inf
    for s in (a, b):
        for (x1, y1), (x2, y2) in zip(s, s[1:] + s[:1]):
            n = math.hypot(x2 - x1, y2 - y1)
            if n < 1e-9:
                continue
            ax, ay = (y2 - y1) / n, (x1 - x2) / n
            p, q = [x * ax + y * ay for x, y in a], [x * ax + y * ay for x, y in b]
            deep = min(deep, max(p) - min(q), max(q) - min(p))
    return deep


def distance(point: tuple[float, float], shape: list) -> float:
    """From a point to a convex shape; 0 inside it."""
    px, py = point
    sides, near = [], math.inf
    for (x1, y1), (x2, y2) in zip(shape, shape[1:] + shape[:1]):
        dx, dy = x2 - x1, y2 - y1
        n = dx * dx + dy * dy
        t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / n)) if n else 0
        near = min(near, math.hypot(px - x1 - t * dx, py - y1 - t * dy))
        sides.append(dx * (py - y1) - dy * (px - x1))
    return 0 if all(s >= 0 for s in sides) or all(s <= 0 for s in sides) else near


def ahead(v: dict, far: float) -> tuple[float, float]:
    a = math.radians(v["facing"])
    return v["right"] + far * math.sin(a), v["up"] - far * math.cos(a)


def check(layout: Layout) -> tuple[list[str], list[str]]:
    """(what is wrong, what could not be checked)."""
    known, have, big = {r["id"]: r for r in decorations.table()}, decorations.owned(), decorations.size()
    wrong, unknown, solid = [], [], []
    if not have:
        unknown.append("nothing is saved about what the owner has")
    for p, v in zip(layout.pieces, layout.view()):
        d, here = known.get(p["decoration_id"]), f"{v['number']} {p['name']}"
        if not d or d["name"] != p["name"]:
            wrong.append(f"{here}: hash {p['decoration_id']} is {d['name'] if d else 'no decoration of PoE2'}")
            continue
        if not 0 <= p["variation"] < max(1, int(d["variations"])):
            wrong.append(f"{here}: look {p['variation']}, but it has {d['variations']}, counted from 0")
        if have and d["id"] not in have:
            wrong.append(f"{here}: not in what the owner has")
        z = big.get((d["id"], p["variation"]))
        if not z and d["category"] != "NPCs":
            unknown.append(f"{p['name']} was never measured (python tools/hideout.py measure \"{p['name']}\")")
        v.update(category=d["category"], shapes=[placed(s, v) for s in ground(v, d["category"], z)])
        solid.append(v)
    for n, a in enumerate(solid):
        for b in solid[:n]:
            if a["name"].split()[:2] == b["name"].split()[:2] and len(a["name"].split()) > 2:
                continue    # pieces of one wall join
            deep = max((shared(s, t) for s in a["shapes"] for t in b["shapes"]), default=0)
            if deep > TOUCH:
                wrong.append(f"{b['number']} {b['name']} and {a['number']} {a['name']} stand {deep:.1f} into each other")
    near = lambda point, *leave: min(((distance(point, s), f"{v['number']} {v['name']}") for v in solid if v["number"] not in leave for s in v["shapes"]), default=(math.inf, ""))  # noqa: E731
    for v in solid:
        if v["name"].endswith("Map Device"):
            if v["name"] not in PORTALS:
                unknown.append(f"where the portals of the {v['name']} open")
            for right, up in PORTALS.get(v["name"], ()):
                far, what = near(placed([(right, up)], v)[0], v["number"])
                if far < AWAY_FROM_PORTAL:
                    wrong.append(f"{what} is {far:.0f} from a map portal, which needs {AWAY_FROM_PORTAL}")
        if v["name"] == VISITORS:
            far, what = near(ahead(v, LANDING), v["number"])
            if far < LANDING_CLEAR:
                wrong.append(f"{what} is {far:.0f} from where visitors appear in front of {VISITORS}, which needs {LANDING_CLEAR}")
        elif v["category"] == "NPCs" or v["name"] == "Stash":
            far, what = near(ahead(v, 8), v["number"])
            if far < PERSON:
                wrong.append(f"{what} stands in front of {v['number']} {v['name']}")
    if layout.hideout not in EDGES:
        unknown.append(f"where the {layout.hideout} ends")
    else:
        (x, y), lines = EDGES[layout.hideout]
        dx, dy = seen(layout.middle()[0] - x, layout.middle()[1] - y)
        for (a, b), (c, d) in lines:
            n = math.hypot(b - d, c - a)
            side = lambda r, u: ((r + dx - a) * (b - d) + (u + dy - b) * (c - a)) / n  # noqa: E731, B023
            inside = 1 if side(-dx, -dy) > 0 else -1
            for v in solid:
                least = min(inside * side(r, u) for s in v["shapes"] or [[(v["right"], v["up"])]] for r, u in s)
                if least < EDGE_CLEAR:
                    wrong.append(f"{v['number']} {v['name']} is {least:.0f} from the edge of the ground")
    return wrong, list(dict.fromkeys(unknown))


def write(layout: Layout, out: Path | None = None) -> Path:
    """The file to import. The mark at its start is the game's own."""
    file = out or paths.private("hideout", f"{layout.name}.hideout")
    if file.suffix != ".hideout" or any(c in file.name for c in '<>:"/\\|?*'):
        raise SystemExit(f"{file.name!r} can't be the name of a .hideout file")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(b"\xef\xbb\xbf" + text(layout).encode("utf-8"))
    return file


def told(layout: Layout) -> bool:
    wrong, unknown = check(layout)
    print(f"{layout.name}, {layout.hideout}: {len(layout.pieces)} pieces, {len({p['name'] for p in layout.pieces})} different")
    print("\n".join(wrong) or "Nothing is wrong.")
    if unknown:
        print("Not checked: " + "; ".join(unknown))
    return bool(wrong)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("layouts")
    for cmd in ("show", "check", "save", "put", "move", "remove", "write", "preview"):
        p = sub.add_parser(cmd)
        p.add_argument("layout")
        if cmd == "save":
            p.add_argument("file")
        if cmd == "put":
            p.add_argument("decoration")
        if cmd in ("move", "remove"):
            p.add_argument("number", type=int)
        if cmd in ("put", "move"):
            for place in ("right", "up", "facing"):
                p.add_argument(f"--{place}", type=float)
            p.add_argument("--look", type=int)
        if cmd in ("put", "move", "remove"):
            p.add_argument("--save-as", default="")
        if cmd == "write":
            p.add_argument("--out", type=Path)
        if cmd == "preview":
            p.add_argument("picture", type=Path)
            p.add_argument("--look-at", type=float, nargs=2, default=(0, 30), metavar=("RIGHT", "UP"))
            p.add_argument("--distance", type=float, default=640, help="206 is how the game shows it")
    sub.add_parser("measure").add_argument("decorations", nargs="*")
    a = ap.parse_args()
    if a.cmd == "measure":
        import hideout_models
        return hideout_models.measure(a.decorations)
    if a.cmd == "layouts":
        for name, rows in sorted(saved().items()):
            print(f"{name}: {rows[0]['hideout']}, {len(rows)} pieces, saved {rows[0]['saved_at'][:16]}")
        return 0
    try:
        layout = read(a.file if a.cmd == "save" else a.layout)
    except LookupError as e:
        raise SystemExit(str(e)) from None
    if a.cmd == "show":
        for v in layout.view():
            print(f"{v['number']:>3}  {v['name']}  right {v['right']:g}, up {v['up']:g}, facing {v['facing']}, look {v['look']}")
    elif a.cmd == "check":
        return told(layout)
    elif a.cmd == "write":
        told(layout)
        print(f"wrote {paths.shown(write(layout, a.out))}")
    elif a.cmd == "preview":
        import hideout_models
        return hideout_models.preview(layout, a.picture, a.look_at, a.distance)
    else:
        if a.cmd == "save":
            layout.name = a.layout
        else:
            v = change(layout, a.cmd, getattr(a, "decoration", ""), getattr(a, "number", 0), getattr(a, "right", None), getattr(a, "up", None), getattr(a, "facing", None), getattr(a, "look", None))
            print(f"{'removed' if a.cmd == 'remove' else 'now'}: {v['number']} {v['name']}, right {v['right']:g}, up {v['up']:g}, facing {v['facing']}, look {v['look']}")
            if not a.save_as and a.layout.lower().endswith(".hideout"):
                raise SystemExit("this is a file: give --save-as a name to keep the change")
            layout.name = a.save_as or layout.name
        print(f"saved {layout.name} in {paths.shown(save(layout))}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
