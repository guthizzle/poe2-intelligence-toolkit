#!/usr/bin/env python3
"""Lay out one stash tab for a levelling run: what goes where, what to carry in each stage, when to put it on.

    python tools/campaign_kit.py save <list.json>          checks a setup's list, saves it in the database and makes the page anew
    python tools/campaign_kit.py save <list.json> --dry    only checks it and prints the plan
    python tools/campaign_kit.py show <setup>              prints a saved list, to change and save again
    python tools/campaign_kit.py drop <setup>              takes a setup off the page
    python tools/campaign_kit.py page                      makes the page anew from the database
    python tools/campaign_kit.py art                       fetches and packs the pictures of the two panels

The records database is the one place a setup lives in (tables setup, setup_act, setup_item, setup_item_line, setup_gem,
setup_currency: `python tools/records.py tables setup`). The list you hand to `save` is only how it gets there: delete it after.
A list (projects/campaign-stash/README.md has every field) is written by whoever plans the run: acts, items, gems and
currency with the level each goes in. This adds what the game's own tables know: how many squares an item takes, what it asks
for, how high it stacks, its picture and its text. Then it gives everything a place on real grids (the stash tab is 12 by 12,
the inventory 12 by 5), and what isn't owned yet a link to its search on the trade site, made offline by trade_link.py. It stops at a name that doesn't exist in the data, and at an item planned below the level it needs.

A list is one setup: a build (`build`, its id in the app's builds) and, where the run differs by class, a `start`. The page keeps
every saved setup and switches between them. Each build has its own stash; the starts of one build
share it: the first one saved has the best places, a thing another start uses too keeps its square, and only extras are added.

The app reads app/campaign/run.json in the private folder, pictures included, because a browser can't open a database, so a new plan shows without publishing the app.
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_stages  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402
import trade_link  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STASH, BAG = (12, 12), (12, 5)   # squares across and down
BAND = 4                         # gear lies in bands as high as the tallest item
SLOTS = ("Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt",
         "Life Flask", "Mana Flask", "Charm 1", "Charm 2", "Charm 3", "Jewel")
WEAPONS = SLOTS[:2]
CLASSES = ("Warrior", "Duelist", "Ranger", "Huntress", "Witch", "Sorceress", "Mercenary", "Monk", "Druid", "Shadow")
UI = "art/textures/interface/2d/2dart/uiimages/"
PANEL, COMMON, TAB = UI + "ingame/inventorypanel/4k/", UI + "common/4k/", UI + "ingame/stashtabwindow/4k/"
HEADS = {"unique": "unique", "rare": "rare", "magic": "magic", "normal": "white", "gem": "gem", "currency": "currency"}


# ---------------------------------------------------------------- what the game's tables know
def rows(name: str) -> list[dict]:
    file = ROOT / "data" / name
    if not file.exists():
        raise SystemExit(f"{file.relative_to(ROOT)} isn't here: python tools/setup_toolkit.py")
    with file.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f)) if name.endswith(".csv") else [json.loads(line) for line in f if line.strip()]


class Known:
    """Bases, uniques and gems by name."""

    def __init__(self) -> None:
        self.bases = {}
        for b in rows("item-bases/bases.jsonl"):
            if b["name"] not in self.bases or b["release_state"] == "released":
                self.bases[b["name"]] = b
        self.uniques = {u["name"]: u for u in rows("uniques/uniques.jsonl")}
        self.gems = {g["name"]: g for g in rows("skill-gems-1_0/gems.csv")}

    def gem_text(self, name: str) -> list[str]:
        file = ROOT / "data" / "skill-gems-1_0" / (self.gems[name]["file"] or "-")
        if not file.is_file():
            return []
        text = file.read_text(encoding="utf-8")
        about = re.findall(r"^> (.+)$", text, re.M)
        first = re.search(r"^## Level 1\n((?:- .+\n?)*)", text, re.M)
        lines = re.findall(r"^- (.+)$", first[1], re.M) if first and self.gems[name]["kind"] == "support" else []
        return about + lines


def needs(name: str, base: dict | None, unique: dict | None) -> int:
    """The level an item asks for. A unique's own level counts for its plain base only."""
    asked = int((base or {}).get("requirements", {}).get("level") or 0)
    if unique and (not base or base["name"] == unique["base_type"]):
        asked = max(asked, int(unique["level"] or 0))
    return max(1, asked)


# ---------------------------------------------------------------- places
class Grid:
    def __init__(self, size: tuple[int, int]) -> None:
        self.wide, self.high = size
        self.used: set[tuple[int, int]] = set()

    def free(self, x: int, y: int, w: int, h: int) -> bool:
        return x >= 0 and y >= 0 and x + w <= self.wide and y + h <= self.high and not any((a, b) in self.used for a in range(x, x + w) for b in range(y, y + h))

    def take(self, x: int, y: int, w: int, h: int) -> list[int]:
        self.used |= {(a, b) for a in range(x, x + w) for b in range(y, y + h)}
        return [x, y]


def lay_gear(grid: Grid, gear: list[dict], top: int = 0) -> int | None:
    """Left to right in the order they go on, in bands four squares high. Gives the first row below, or None when it doesn't fit."""
    bands = range(top, grid.high - BAND + 1, BAND)
    for t in gear:
        spot = next(((x, y) for b in bands for x in range(grid.wide) for y in range(b, b + BAND - t["h"] + 1) if grid.free(x, y, t["w"], t["h"])), None)
        if not spot:
            return None
        t["at"] = grid.take(*spot, t["w"], t["h"])
    return max((y for _, y in grid.used), default=top - 1) + 1


def lay_groups(grid: Grid, groups: list[list[dict]], top: int) -> int | None:
    """Single squares, a group (a skill and its supports) side by side, two groups to a row."""
    half, spot = grid.wide // 2, top * 2
    for g in groups:
        for i in range(0, len(g), half):
            for k, t in enumerate(g[i:i + half]):
                x, y = spot % 2 * half + k, spot // 2
                if not grid.free(x, y, 1, 1):
                    return None
                t["at"] = grid.take(x, y, 1, 1)
            spot += 1
    return (spot + 1) // 2


def lay_stash(gear: list[dict], gems: list[list[dict]], money: list[dict]) -> list[str]:
    """One tab when it all fits: gear on top, gems below by skill, currency in the last row. Else gems and currency get a second one."""
    def lay(tabs: list[list]) -> bool:
        for n, (g, s, m) in enumerate(tabs):
            grid = Grid(STASH)
            down = lay_gear(grid, g)
            down = down if down is None else lay_groups(grid, s, down)
            if down is None or down > STASH[1] - -(-len(m) // STASH[0]):
                return False
            for i, t in enumerate(m):
                t["at"] = grid.take(i % STASH[0], STASH[1] - 1 - i // STASH[0], 1, 1)
            for t in [*g, *(x for group in s for x in group), *m]:
                t["tab"] = n
        return True
    if lay([[gear, gems, money]]):
        return ["Campaign"]
    if lay([[gear, [], []], [[], gems, money]]):
        return ["Gear", "Gems"]
    raise SystemExit("this doesn't fit into two stash tabs: take something off the list")


def lay_bag(things: list[dict], act: int, start: int) -> int:
    """Where an act's things lie in the inventory, from the right edge, so what drops has one block of room. A thing that
    comes off lies where the one that replaced it was, if it fits (`off`, beside `bag` for what is still to go on). Gives how many squares stay free at the fullest moment."""
    grid = Grid(BAG)
    def place(t: dict, when: str = "bag") -> None:
        spot = next(((x, y) for x in range(BAG[0] - t["w"], -1, -1) for y in range(BAG[1] - t["h"] + 1) if grid.free(x, y, t["w"], t["h"])), None)
        if not spot:
            raise SystemExit(f"stage {act}: {t['name']} no longer fits into the inventory with everything else that goes on in this stage")
        t.setdefault(when, {})[act] = grid.take(*spot, t["w"], t["h"])
    coming = sorted((t for t in things if t["act"] == act and t["level"] > start), key=lambda t: (-t["h"], -t["w"], t["level"]))
    for t in coming:
        place(t)
    gone = [t for t in things if t["kind"] == "gear" and t["out"] and start < t["out"] and t["out_act"] == act]
    for t in gone:
        new = next((n for n in coming if n.get("replaces") == t["id"] or n.get("slot") == t["slot"] and n["level"] == t["out"]), None)
        if new and (new["w"], new["h"]) == (t["w"], t["h"]):
            t.setdefault("off", {})[act] = new["bag"][act]
        else:
            place(t, "off")
    full = 0
    for level in sorted({start, *(t["level"] for t in coming), *(t["out"] for t in gone)}):
        full = max(full, sum(t["w"] * t["h"] for t in coming if t["level"] > level) + sum(t["w"] * t["h"] for t in gone if t["out"] <= level))
    return BAG[0] * BAG[1] - full


# ---------------------------------------------------------------- the plan
def setup(kit: dict) -> str:
    """A setup's id: its build's, and its start's where it has one. It is the page's address too."""
    return "--".join(re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") for s in (kit.get("build") or "", kit.get("start") or "") if s)


def plan(kit: dict, known: Known, stacks: dict[str, list]) -> dict:
    wrong: list[str] = []
    acts, last = [], 1
    for s in sorted(kit.get("stages") or [{"level": s.to_level} for s in build_stages.stages() if s.to_level <= 80], key=lambda s: s["level"]):
        acts.append({"act": s.get("act") or len(acts) + 1, "name": f"Act {s['act']}" if s.get("act") else f"Levels {last} to {s['level']}", "from": last, "to": s["level"]})
        last = s["level"]
    act_of = lambda level: next((a["act"] for a in acts if level <= a["to"]), acts[-1]["act"])
    gear, gems, money = [], {}, []
    for i in kit.get("items", []):
        u = known.uniques.get(i["name"]) if i.get("unique") else None
        base = known.bases.get(i.get("base") or (u or {}).get("base_type") or i["name"])
        if i.get("unique") and not u:
            wrong.append(f"no unique is called {i['name']}")
        if not base:
            wrong.append(f"{i['name']}: no base is called {i.get('base')}")
            continue
        if i["slot"] not in SLOTS:
            wrong.append(f"{i['name']}: {i['slot']} is no slot; there are {', '.join(SLOTS)}")
        # An owned copy with its rolls was read in the game: it outranks a unique's level in the tables, which can be wrong (Horns of Brynden: 50, really 1)
        if i.get("second_set") and (i["slot"] not in WEAPONS or not i["level"] <= i["second_set"] < (i.get("out_level") or 101)):
            wrong.append(f"{i['name']}: second_set is the level a weapon goes into weapon set 2, while it is worn")
        asked = needs(i["name"], base, None if i.get("owned") and i.get("mods") else u)
        if i["level"] < asked:
            wrong.append(f"{i['name']} is planned for level {i['level']} but {base['name']} needs {asked}")
        text = i.get("mods") or [*(u or {}).get("implicit", []), *(u or {}).get("explicit", [])]
        gear.append({"id": i["id"], "kind": "gear", "name": i["name"], "base": base["name"], "rarity": "unique" if i.get("unique") else i.get("rarity", "rare"), "slot": i["slot"], "level": i["level"],
                     "out": i.get("out_level"), "out_act": act_of(i["out_level"]) if i.get("out_level") else None, "act": act_of(i["level"]), "second": i.get("second_set"), "ilvl": i.get("item_level"), "replaces": i.get("replaces"), "needs": asked, "text": text,
                     "sure": bool(i.get("mods")), "must": i.get("must") or [], "flavour": (u or {}).get("flavour", ""), "w": base["size"][0], "h": base["size"][1], "sockets": i.get("sockets") or [], "skills": (u or {}).get("grants_skills", []),
                     "owned": bool(i.get("owned")), "note": " ".join(filter(None, (i.get("note"), f"Buy one of item level {i['item_level']} or higher." if i.get("item_level") and not i.get("owned") else ""))), "art": i["name"] if i.get("unique") else base["name"]})
    for n, g in enumerate(kit.get("gems", [])):
        k = known.gems.get(g["name"])
        if not k and not g["name"].startswith("Uncut "):
            wrong.append(f"no gem is called {g['name']}")
            continue
        for c in range(g.get("qty") or 1):
            gems.setdefault(g.get("in_skill") or g["name"], []).append(
                {"id": f"gem-{n}-{c}", "kind": g["kind"], "name": g["name"], "rarity": "gem", "colour": (k or {}).get("colour", ""), "level": g["level"], "act": act_of(g["level"]), "out": g.get("out_level"),
                 "out_act": act_of(g["out_level"]) if g.get("out_level") else None, "skill": g.get("in_skill") or g["name"], "replaces": g.get("replaces"), "text": known.gem_text(g["name"]) if k else [],
                 "w": 1, "h": 1, "owned": bool(g.get("owned")), "note": g.get("note") or "", "art": g["name"]})
    for n, c in enumerate(kit.get("currency", [])):
        if c["name"] not in stacks:
            wrong.append(f"no currency is called {c['name']}")
            continue
        left, k = c.get("qty"), 0
        while k == 0 or left:   # one square a stack
            here = min(left, stacks[c["name"]][0]) if left else None
            money.append({"id": f"money-{n}-{k}", "kind": "currency", "name": c["name"], "rarity": "currency", "qty": here, "of": c.get("qty"), "level": c.get("level") or 1, "act": act_of(c.get("level") or 1), "out": None, "text": [stacks[c["name"]][1]] if stacks[c["name"]][1] else [], "w": 1, "h": 1,
                          "owned": bool(c.get("owned")), "note": c.get("use") or "", "art": c["name"]})
            left, k = (left - here if left else 0), k + 1
    ids = {t["id"] for t in gear}
    wrong += [f"{t['name']} replaces {t['replaces']!r}, which is no item's id" for t in gear if t["replaces"] and t["replaces"] not in ids]
    for slot in SLOTS[:-1]:
        for worn in ([{**t, "out": min(filter(None, (t["out"], t["second"])), default=None)} for t in gear if t["slot"] == slot and (t["second"] or 99) > t["level"]],
                     [{**t, "level": t["second"]} for t in gear if t["slot"] == slot and t["second"]]):   # each weapon set by itself
            worn.sort(key=lambda t: t["level"])
            wrong += [f"{slot}: {a['name']} is still on at level {b['level']}, when {b['name']} goes on" for a, b in zip(worn, worn[1:]) if a["out"] is None or a["out"] > b["level"]]
    if wrong:
        raise SystemExit("the list has faults:\n  " + "\n  ".join(wrong))
    gear.sort(key=lambda t: (t["act"], t["level"], -t["h"] * t["w"], t["name"]))
    groups = sorted(gems.values(), key=lambda g: min(t["level"] for t in g))
    for g in groups:
        g.sort(key=lambda t: (t["kind"] != "skill", t["level"], t["name"]))
    tabs = lay_stash(gear, groups, money)
    things = [*gear, *(t for g in groups for t in g), *money]
    carried = [t for t in things if t["kind"] != "currency" or t["level"] > 1]   # what is used at a level comes along
    for a in acts:
        a["room"] = lay_bag(carried, a["act"], a["from"])
    return {"id": setup(kit), "build": kit.get("build") or "", "start": kit.get("start") or "", "name": kit.get("name") or "Campaign run", "updated": kit.get("updated") or "", "settled": bool(kit.get("settled")), "note": kit.get("note") or "", "tabs": tabs, "acts": acts, "things": things}


# ---------------------------------------------------------------- several starting classes on one stash
def number(build: str, things: list[dict]) -> None:
    """`key`: the same thing for every start. Gear goes by its id; the second Burn is the second Burn, whatever skill it is in."""
    seen: dict[tuple, int] = {}
    for t in things:
        same = (t["kind"], t["name"])
        seen[same] = seen.get(same, 0) + 1
        t["key"] = build + ":" + (t["id"] if t["kind"] == "gear" else f"{t['kind']}|{t['name']}|{seen[same]}")


def together(runs: list[dict]) -> None:
    """Puts every run on the first one's tabs: a shared thing keeps its square, an extra one gets the first free square."""
    tabs, grids, known = list(runs[0]["tabs"]), [], {}
    def take(t: dict, tab: int, x: int, y: int) -> None:
        t["tab"], t["at"] = tab, grids[tab].take(x, y, t["w"], t["h"])
        known[t["key"]] = t
    for run in runs:
        number(run["build"], run["things"])
    grids += [Grid(STASH) for _ in tabs]
    for t in runs[0]["things"]:
        take(t, t["tab"], *t["at"])
    for run in runs[1:]:
        extra = []
        for t in run["things"]:
            old = known.get(t["key"])
            if old and (old["name"], old["w"], old["h"]) != (t["name"], t["w"], t["h"]):
                raise SystemExit(f"{t['id']!r} is {t['name']} for {run['start']} but {old['name']} for another start: one id is one thing")
            if old:
                t["tab"], t["at"] = old["tab"], old["at"]
            else:
                extra.append(t)
        for t in sorted(extra, key=lambda t: -t["h"] * t["w"]):   # stable: within a size, the order they go on
            order = range(len(grids)) if t["kind"] == "gear" else reversed(range(len(grids)))
            spot = next(((n, x, y) for n in order for y in range(STASH[1] - t["h"] + 1) for x in range(STASH[0] - t["w"] + 1) if grids[n].free(x, y, t["w"], t["h"])), None)
            if not spot:
                tabs.append("More" if "More" not in tabs else f"More {len(tabs)}")
                grids.append(Grid(STASH))
                spot = (len(grids) - 1, 0, 0)
            take(t, *spot)
    for run in runs:
        run["tabs"] = tabs[:max((t["tab"] for t in run["things"]), default=0) + 1]


# ---------------------------------------------------------------- pictures
def pictures(names: set[str]) -> dict[str, str]:
    from build_view import Art
    art, out = Art(), {}
    for n in sorted(names):
        data = art.get(n)
        if data:
            out[n] = "data:image/webp;base64," + base64.b64encode(data).decode()
        else:
            print(f"note: no picture of {n}", file=sys.stderr)
    return out


def stack_sizes() -> dict[str, list]:
    """{currency or rune: [how many lie on one square, its text]}, from the pinned RePoE copy of the client's table."""
    from build_view import ART, Art
    art = Art()
    file = ART / "stacks.json"
    if not file.exists():
        lock = json.loads((ROOT / "vendor" / "repoe-poe2.lock").read_text(encoding="utf-8"))
        src = next(x for x in lock["sources"] if x["name"] == "repoe-poe2")
        raw = art._fetch(src["repo"].replace("https://github.com/", "https://raw.githubusercontent.com/") + f"/{src['commit']}/data/base_items.json")
        if raw is None:
            raise SystemExit("the stack sizes couldn't be fetched from GitHub")
        got = {}
        for b in json.loads(raw).values():
            has = b.get("properties") or {}
            if b.get("name") and has.get("stack_size"):
                got[b["name"]] = [int(has["stack_size"]), has.get("description") or ""]
        file.write_text(json.dumps(got), encoding="utf-8")
    return json.loads(file.read_text(encoding="utf-8"))


def folder() -> Path:
    return paths.private("app", "campaign")


def art_files() -> list[str]:
    out = [f"{COMMON}{n}.dds" for n in ("paneltitlebar", "panelbottom")] + [f"{TAB}{n}.dds" for n in ("stashtabbg", "stashtablabeltexture")]
    out += [f"{PANEL}{n}.dds" for n in ("inventorypanelupperbackground", "inventoryareaframe", "inventorysquare", "inventorypanelpotionlifeleft", "inventorypanelpotionmanaright", "inventorypanelcharmslots3x1")]
    return out + [f"{UI}ingame/itemsheader{k}{side}.dds" for k in HEADS.values() for side in ("left", "middle", "right")]


def write_art(have: Path | None) -> None:
    """Both panels as the game draws them, empty, and the headers of the item texts."""
    from PIL import Image
    files = art_files()
    with tempfile.TemporaryDirectory() as tmp:
        where = have or Path(tmp)
        if not have:
            import wombgift_tables as client
            client.client_files(where, files)
        get = lambda name: Image.open(where / f"{name}.dds").convert("RGBA")
        out = folder() / "art"
        out.mkdir(parents=True, exist_ok=True)
        wide, edge, cell, title = 1312, 22, 1268 / 12, 174   # the frame's outer width, its border, a square, the title's height
        square = get("inventorysquare").crop((7, 7, 113, 113))   # from line to line: neighbours share one
        frame = get("inventoryareaframe").crop((0, 0, wide, 608))
        def panel(high: int) -> Image.Image:
            image = Image.new("RGBA", (wide, high), (8, 8, 8, 255))
            image.alpha_composite(get("paneltitlebar").crop((6, 0, 6 + wide, title)))
            return image
        def squares(image: Image.Image, top: int, down: int) -> None:
            for y in range(down):
                for x in range(12):
                    image.paste(square, (round(edge + x * cell), round(top + y * cell)))
            inner = round(down * cell)
            image.alpha_composite(frame.crop((0, 0, wide, 300)), (0, top - 62))
            image.alpha_composite(frame.crop((0, 300, wide, 340)).resize((wide, max(1, inner - 260 - 20 + 62 - 20))), (0, top - 62 + 300))
            image.alpha_composite(frame.crop((0, 570, wide, 608)), (0, top + inner - 20))
        bag = panel(1748)
        bag.alpha_composite(get("inventorypanelupperbackground").crop((0, 0, wide, 1028)), (0, title - 42))
        for name, x, y in (("inventorypanelpotionlifeleft", 298, 790), ("inventorypanelcharmslots3x1", 490, 846), ("inventorypanelpotionmanaright", 842, 790)):
            bag.alpha_composite(get(name), (x, title - 42 + y))
        squares(bag, 1200, 5)
        stash = panel(1580)
        stash.alpha_composite(get("stashtabbg").crop((0, 0, wide, 1580 - title)), (0, title))
        squares(stash, 292, 12)
        for name, image in (("bag", bag), ("stash", stash)):
            image.convert("RGB").save(out / f"{name}.webp", "WEBP", quality=84, method=5)
        get("stashtablabeltexture").crop((0, 0, 1237, 63)).convert("RGB").resize((618, 32), Image.LANCZOS).save(out / "tab.webp", "WEBP", quality=84)
        for short, k in HEADS.items():
            for side in ("left", "middle", "right"):
                image = get(f"itemsheader{k}{side}")
                image.crop(image.getbbox()).save(out / f"{short}-{side}.webp", "WEBP", quality=88)
    size = sum(f.stat().st_size for f in out.glob("*.webp"))
    print(f"wrote {len(list(out.glob('*.webp')))} pictures, {size / 1e6:.1f} MB, to {paths.shown(out)}. Publish them with the app: projects/app/gather.py")


# ---------------------------------------------------------------- where to buy it
MUST = re.compile(r"to Level of|\bDPS\b", re.I)   # the lines a stand-in can't do without
CATEGORY = {"Helmet": "helmet", "Body Armour": "chest", "Gloves": "gloves", "Boots": "boots", "Amulet": "amulet", "Ring 1": "ring", "Ring 2": "ring", "Belt": "belt"}


def search_for(t: dict, base: dict | None) -> list[str]:
    """What to look for on the trade site, as trade_link.py's own arguments. A unique: its name on the planned base, with the
    rolls the plan names at three quarters or better. A rare: any that can be worn at its level, with the levels it adds and the
    lines in `must`; without `must`, half the other lines at 70% or better, because a low-level rare with every line is almost never for sale. The rest: by name."""
    if t["kind"] != "gear":
        return [t["name"]]
    loose = lambda line, part: f"{line} :: " + str(trade_link.number(round(sum(n) / len(n) * part, 1))) + ":" if (n := [float(x) for x in re.findall(r"\d+(?:\.\d+)?", line)]) else line
    need = t.get("must") or []   # what the plan can't do without, at the roll it says
    if t["rarity"] == "unique":
        rolls = {trade_link.shape(line) for line, _ in trade_link.unique_rolls(t["name"])}
        named = [m for m in t["text"] if t["sure"] and trade_link.shape(m) in rolls and trade_link.more_is_better(m) and not m.startswith("-")]
        return [t["name"], "--base", t["base"], *(x for m in named if trade_link.shape(m) not in {trade_link.shape(n) for n in need} for x in ("--mod", loose(m, .75))), *(x for m in need for x in ("--mod", m))]
    if t["rarity"] in ("normal", "magic") or not t["sure"]:
        return [t["base"]]
    out = ["--rarity", "rare", *(["--filter", f"lvl=:{t['level']}"] if t["level"] > 1 else [])]
    out = [t["base"], *out] if t["slot"] in (*WEAPONS, "Amulet", "Ring 1", "Ring 2", "Belt") or t["slot"] not in CATEGORY else ["--category", CATEGORY[t["slot"]], *out]
    if "--category" in out:   # the planned kind of armour: another kind asks for another attribute
        out += [x for kind, short in (("armour", "ar"), ("evasion", "ev"), ("energy_shield", "es")) if (base or {}).get("properties", {}).get(kind) for x in ("--filter", f"{short}=1:")]
    must = [*need, *(m for m in t["text"] if MUST.search(m) and trade_link.shape(m) not in {trade_link.shape(n) for n in need})]
    own = [trade_link.shape(i["text"]) for i in (base or {}).get("implicits", [])]   # every copy of the base has these
    rest = [] if need else [m for n, m in enumerate(t["text"]) if m not in must and not (trade_link.shape(m) in own and n < len(own))]
    return out + [x for m in must for x in ("--mod", m)] + [x for m in rest for x in ("--any", loose(m, .7))] + (["--any-min", str(-(-len(rest) // 2))] if rest else [])


def trade(t: dict, base: dict | None = None) -> str:
    """The address of that search, made offline from the site's own lists. Nothing here opens it. Empty when the site has no such thing."""
    args = trade_link.parser().parse_args(search_for(t, base))
    args.league = trade_link.default_league()
    args.filter += [f"ilvl={t['ilvl']}:"] if t.get("ilvl") else []
    for _ in range(12):
        try:
            return trade_link.link(trade_link.build(args)[0], args.league)
        except trade_link.NotFound as e:
            lost = next((m for m in args.mod + args.any if m.partition("::")[0].strip() in str(e)), None)
            if not lost:
                print(f"note: no trade link for {t['name']}: {str(e).splitlines()[0]}", file=sys.stderr)
                return ""
            print(f"note: {t['name']}: the trade search leaves out {lost.partition('::')[0].strip()!r}", file=sys.stderr)
            args.mod, args.any = [m for m in args.mod if m != lost], [m for m in args.any if m != lost]
            args.any_min = min(args.any_min, len(args.any)) or 1
    return ""


# ---------------------------------------------------------------- the database
FIELDS = {part: set(fields) for part, (_, fields) in records.SETUP_PARTS.items()}
FIELDS["items"] |= set(records.SETUP_LINES)
ABOUT = {"build", "start", "name", "updated", "settled", "note", "game_version"}
YES_NO = {"unique", "owned", "settled"}


def check(kit: dict) -> str:
    """Stops at a list the database couldn't give back whole. Gives the setup's id."""
    if not re.fullmatch(r"[a-z0-9-]+", kit.get("build") or ""):
        raise SystemExit(f"build is {kit.get('build')!r}: give the build's id, small letters and hyphens, as the app's builds have it")
    if kit.get("start") and not kit["start"].startswith(CLASSES):
        raise SystemExit(f"start is {kit['start']!r}: give a class ({', '.join(CLASSES)}), and an ascendancy after it where two need their own list")
    wrong = [f"no field is called {k}" for k in kit if k not in ABOUT and k not in FIELDS]
    wrong += [f"{part}: no field is called {k}" for part, known in FIELDS.items() for k in sorted({k for row in kit.get(part) or [] for k in row} - known)]
    if wrong:
        raise SystemExit("the list has faults:\n  " + "\n  ".join(wrong) + "\nprojects/campaign-stash/README.md names every field")
    return setup(kit)


def store(kit: dict) -> None:
    """One file for a setup, always whole: other copies read it into their own database (decision 0031)."""
    now, me, place = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), setup(kit), paths.private("setups")
    first = records.connect("setups").execute("select min(first_saved) from setup where id = ?", (me,)).fetchone()[0]
    place.mkdir(parents=True, exist_ok=True)
    part = place / f"{me}.{os.getpid()}.part"
    part.write_text(json.dumps({**kit, "id": me, "first_saved": first or now, "saved_at": now}, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(part, place / f"{me}.json")


def saved() -> dict[str, dict]:
    """Every setup's list from the database's tables, the one saved first in front: it has the best places in its build's stash."""
    con = records.connect("setups")
    def table(name: str, fields: dict[str, str], save: str) -> list[dict]:
        found = con.execute(f"select {', '.join(chr(34) + c + chr(34) for c in fields.values())} from {name} where save = ? order by rowid", (save,))
        return [{f: bool(v) if f in YES_NO else v for f, v in zip(fields, row) if v is not None} for row in found]
    out = {}
    for me, save in con.execute('select t.id, t.save from setup t join "save" s on s.id = t.save where s.gone = 0 and not coalesce(t.dropped, 0) order by t.first_saved, t.id').fetchall():
        kit = table("setup", {f: f for f in ("build", "start", "name", "updated", "settled", "note")}, save)[0]
        kit |= {part: table(name, fields, save) for part, (name, fields) in records.SETUP_PARTS.items()}
        for i in kit["items"]:
            for field, kind in records.SETUP_LINES.items():
                found = [t for t, in con.execute("select text from setup_item_line where save = ? and item = ? and kind = ? order by place", (save, i["id"], kind))]
                if found:
                    i[field] = found
        out[me] = kit
    return out


def write_page(kits: dict[str, dict], new: str | None = None, dry: bool = False) -> None:
    """The files the app reads, made from the lists: a browser can't open the database."""
    known, stacks = Known(), stack_sizes()
    runs = [plan(k, known, stacks) for k in kits.values()]
    for build in dict.fromkeys(r["build"] for r in runs):
        together([r for r in runs if r["build"] == build])
    found = {}
    for run in runs:
        for t in run["things"]:
            if not t["owned"]:   # what is owned needs no link
                same = json.dumps([t[k] for k in ("kind", "name", "level", "text")] + [t.get("base")])
                found[same] = t["trade"] = found[same] if same in found else trade(t, known.bases.get(t.get("base")))
        if run["id"] == new:
            show(run)
    if dry:
        return
    print("Setups: " + ", ".join(f"{r['id']}{'' if r['settled'] else ' (not settled)'}" for r in runs))
    file, things = folder() / "run.json", [t for run in runs for t in run["things"]]
    out = {"runs": runs, "pictures": pictures({t["art"] for t in things} | {s for t in things for s in t.get("sockets", [])})}
    file.parent.mkdir(parents=True, exist_ok=True)
    for name, data in ((file.name, out), ("setups.json", [{k: r[k] for k in ("id", "build", "name", "start")} for r in runs])):   # the builds page links to the second
        part = file.with_name(f"{name}.{os.getpid()}.part")
        part.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        os.replace(part, file.with_name(name))
    print(f"wrote {paths.shown(file)}, {file.stat().st_size / 1e3:.0f} KB")


# ---------------------------------------------------------------- commands
def show(run: dict) -> None:
    for a in run["acts"]:
        mine = [t for t in run["things"] if t["act"] == a["act"] and (t["kind"] != "currency" or t["level"] > 1)]
        print(f"{a['name']}: take out {len(mine)}, at least {a['room']} of {BAG[0] * BAG[1]} inventory squares free")
        for level in sorted({t["level"] for t in mine}):
            print(f"  {level:>3}  " + ", ".join(t["name"] + (f" (in {t['skill']})" if t["kind"] == "support" else "") for t in mine if t["level"] == level))
    left = [t["name"] for t in run["things"] if not t["owned"]]
    print(f"{len(run['things'])} things on {len(run['tabs'])} tab{'s' if len(run['tabs']) > 1 else ''}, {len(left)} not marked as owned" + ("" if run["settled"] else ". The plan isn't settled yet"))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    save = sub.add_parser("save", help="check a list, save it in the database and make the page anew")
    save.add_argument("kit", type=Path, help="a file with the list; it isn't read again")
    save.add_argument("--dry", action="store_true", help="only check it")
    sub.add_parser("show", help="print a saved setup's list, to change and save again").add_argument("setup")
    sub.add_parser("page", help="make the page anew from the database")
    sub.add_parser("drop", help="take a setup off the page").add_argument("setup")
    sub.add_parser("art", help="fetch and pack the pictures of the panels").add_argument("--from", dest="have", type=Path, help="a folder that has the client's files already")
    a = p.parse_args()
    if a.do == "art":
        write_art(a.have)
        return 0
    if a.do == "show":
        kit = saved().get(a.setup)
        if not kit:
            raise SystemExit(f"no setup is called {a.setup}; there are {', '.join(saved()) or 'none'}")
        print(json.dumps(kit, ensure_ascii=False, indent=1))
        return 0
    if a.do == "save":
        kit = json.loads(a.kit.read_text(encoding="utf-8"))
        me = check(kit)
        write_page({**saved(), me: kit}, me, dry=True)   # with the others: starts of one build share a stash
        if a.dry:
            return 0
        store(kit)
        print(f"saved {me} in the records database")
    if a.do == "drop":
        if a.setup not in saved():
            raise SystemExit(f"no setup is called {a.setup}; there are {', '.join(saved()) or 'none'}")
        if len(saved()) == 1:
            raise SystemExit(f"{a.setup} is the only setup: save another one first")
        store({**saved()[a.setup], "dropped": True})
    write_page(saved())
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
