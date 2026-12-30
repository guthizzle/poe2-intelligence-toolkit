#!/usr/bin/env python3
"""The Price check section of the owner's app: one pasted item, answered by tools/item_value.py inside the page itself.

  python tools/price_page.py                 write app/price/ again for the app (my_listings.py check does it too)
  python tools/price_page.py show <item.txt>   what the page says about an item, as JSON

A page can't reach the databases or start a program, but a browser can run Python (Pyodide). So this packs what an estimate needs, and the page runs the same
code on it. There is no second pricing: answer() only puts item_value.value() in the page's words and in prices the game takes.
In app/price/ of the private folder: index.json (which pack is the newest), pack.tar.gz (the tools, the game tables and what was learned from the saved
listings), near-<slot>.gz (how the saved listings of one slot bear on each other, read only for an item of that slot) and python.zip (Python's own library).
Nothing is edited there by hand, and nothing reads it back but the page. Pyodide is pinned below; its other files go to app/price-engine/, from where
projects/app/gather.py takes them. Asking prices, not sales, except "quick", which rests on the owner's own sales.
"""
from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import io
import json
import math
import re
import sqlite3
import statistics
import sys
import tarfile
import tempfile
import urllib.request
from array import array
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import item_value  # noqa: E402
import line_worth  # noqa: E402
import listings  # noqa: E402
import mods  # noqa: E402
import paths  # noqa: E402
import price_error  # noqa: E402
import price_match  # noqa: E402
import prices  # noqa: E402
import trade_link  # noqa: E402
import value_model  # noqa: E402

PYODIDE = "314.0.8", "https://registry.npmjs.org/pyodide/-/pyodide-{}.tgz", "9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb"
ENGINE = "pyodide.asm.mjs", "pyodide.asm.wasm", "pyodide.mjs"
LIBRARY = "python_stdlib.zip"
TABLES = "modifier", "item_base", "trade_stat", "trade_item"   # the game tables an estimate and its trade link read through db.rows()
BESIDE = "pool_modifier", "trade_stat_kind"   # the tables beside them: which modifier a kind can roll, where a trade site line can come from
FILES = "data/item-bases/names.md", "data/trade/filters.json", *(f"schema/{n}" for n in value_model.db.GAME_SQL), "tools/listing_addon/manifest.json"
READ = "data/item-mods/mods.jsonl", "data/item-bases/bases.jsonl", "data/trade/items.tsv", "data/trade/stats.tsv"   # db.py answers these from the database, but only where the file exists
LATER = "wearers",   # item_value.py imports it only when it runs
WHOLE = 3            # from so many divines on, a price is a whole number of them. Below, 2.5 would be lost, so it is in chaos
KIND = {"F": "Fractured", "D": "Desecrated", "C": "Crafted"}
TOTAL = {"dps": "damage", "res": "resistance", "life": "life", **price_match.DEFENCES}
LEAST_QUICK = 0.1    # own sales within a day went at 0.14 to 0.58 of the price in the middle of each price band: far under that is the correction overreaching
RAISES = 1.1         # a line that makes the price at least a tenth higher is one to search for
# what the trade site calls a kind, by how its name here begins
KINDS = {"body-armours": "Body Armour", "boots": "Boots", "gloves": "Gloves", "helmets": "Helmet", "amulets": "Amulet", "rings": "Ring", "belts": "Belt", "quivers": "Quiver",
         "foci": "Focus", "bucklers": "Buckler", "targes": "Targe", "crest-shields": "Crest Shield", "tower-shields": "Tower Shield", "bows": "Bow", "crossbows": "Crossbow",
         "wands": "Wand", "staves": "Staff", "sceptres": "Sceptre", "quarterstaves": "Quarterstaff", "talismans": "Talisman", "spears": "Spear", "flails": "Flail", "claws": "Claw",
         "daggers": "Dagger", "one-hand-maces": "One-Handed Mace", "one-hand-axes": "One-Handed Axe", "one-hand-swords": "One-Handed Sword", "two-hand-maces": "Two-Handed Mace",
         "two-hand-axes": "Two-Handed Axe", "two-hand-swords": "Two-Handed Sword"}
WHOLE_ITEM = {"nearest": "What the most similar listings ask", "how near it is to the best of its base": "How near its rolls are to the best", "open slots": "Room for more modifiers", "corrupted": "Corrupted",
              "above natural levels": "More levels than it can roll", "other lines": "Its other lines together", "fractured lines": "A locked skill level line"}
SURE = {"HIGH": "Quite sure", "MEDIUM": "Fairly sure", "LOW": "Not very sure", "VERY LOW": "A guess"}


# --- one item, in the page's words ---------------------------------------------
def asked(div: float, rates: dict[str, float], like: dict | None = None) -> dict:
    """The nearest price the game takes: a whole number of one currency, that of the price "like" where this one is at least half of it."""
    if like and div >= 0.5 * (one := {"divine": 1.0, **rates}[like["unit"]]):
        return {"amount": max(1, round(div / one)), "unit": like["unit"]}
    for unit, one in (("divine", 1.0), ("chaos", rates["chaos"]), ("exalted", rates["exalted"])):
        if div >= (WHOLE if unit == "divine" else 1) * one:
            return {"amount": round(div / one), "unit": unit}
    return {"amount": 1, "unit": "exalted"}


def head(text: str) -> tuple[str, list[str]]:
    """(rarity, the name lines) of a copied item."""
    top = [ln.strip() for ln in re.split(r"^-{4,}\s*$", text, maxsplit=1, flags=re.M)[0].splitlines() if ln.strip()]
    rarity = next((ln.split(":", 1)[1].strip() for ln in top if ln.startswith("Rarity:")), "")
    return rarity, [ln for ln in top if not re.match(r"(Item Class|Rarity):", ln)]


def rows(item: dict, features: dict, v: dict) -> list[dict]:
    """Every line of the item with what it does to the price: "times" against the middle listing of its kind, "in" the total it counts in, or
    "unknown" when no saved listing has it. Then the totals and what goes for the whole item."""
    target = item_value.prepared(item["base"], item["mods"], features, item["corrupted"])
    known, times, out, used = item_value.line_worth(), {r["line"]: r["times"] for r in v["lines"]}, [], set()
    totals = {k: x for k, x in features.items() if k in line_worth.STATS}
    own = [(mark, text) for mark, text, _ in map(listings.split_mod, item["mods"]) if mark not in listings.ADDED]
    counted = [[k for k in price_match.features([text], {("pdps" if k == "dps" else k): x for k, x in totals.items()}) if k not in totals] for _, text in own]
    for (mark, text), keys in zip(own, counted):
        row, said = {"text": text, "kind": KIND.get(mark, "")}, [item_value.called(target, k) for k in keys]
        if f"no {text} on any item in the data, so it isn't in the price" in v["missing"]:
            row["unknown"] = True
        elif not re.search(r"\d", text):
            row["in"] = "the other lines"
        elif not keys:
            row["in"] = "the damage" if "dps" in totals else "the defences"
        elif all(not known.of(target["pool"], k) and k not in times for k in said) and not any(known.of(target["pool"], k) for k in keys):
            row["unknown"] = True
        elif any(k in TOTAL and sum(k in c for c in counted) > 1 for k in keys):
            row["in"] = "the " + next(TOTAL[k] for k in keys if k in TOTAL)
        else:
            row["times"] = math.prod(times.get(s, 1.0) for s in said)
            used |= set(said)
        locked = f"Fractured {re.sub(r'[+-]?[0-9]+(?:[.][0-9]+)?', '#', text)}".lower()   # a locked line counts in its total and once more on its own
        if mark == "F" and (name := next((s for s in times if s.lower() == locked and s not in used), "")):
            row = {"text": text, "kind": row["kind"], "times": times[name] * row.get("times", 1.0)}
            used.add(name)
        out.append(row)
    for line, x in times.items():
        if line not in used:
            stat = next((k for k in totals if item_value.called(target, k) == line), "")
            words = WHOLE_ITEM.get(line) or (f"{totals[stat]:,.0f} {'damage per second' if stat == 'dps' else TOTAL[stat]} at 20% quality" if stat else line[:1].upper() + line[1:])
            if stat or abs(math.log(x)) > 0.03:
                out.append({"text": words, "kind": "", "whole": True, "times": x})
    return out


def doubts(missing: list[str]) -> list[str]:
    """What the saved listings have no example of, in the page's words. A line that no listing has at all is "unknown" in rows()."""
    alone = [m[1] for x in missing if (m := re.match(r"no (.+) on [a-z-]+ in the data$", x))]
    together = next((m[1] for x in missing if (m := re.search(r"with all (\d+) key lines together", x))), "")
    return ([f"No saved listing of this kind has {' or '.join(alone)}, so that part leans on other items."] if alone else []) + (
        [f"No saved listing of this kind has its {together} best lines together, so the real price can be higher."] if together else [])


def comparable(item: dict, features: dict, lines: list[dict]) -> dict | None:
    """The spec of a search for items worth as much for the same reasons, on any base of the kind: the level of skills and the dearest other line, all but one
    of the rest that raise the price, each at four fifths of its roll, and the damage or defence where that counts. None when no line raises the price."""
    kind = next((name for start, name in KINDS.items() if listings.bases()[item["base"]].startswith(start)), None)
    size = next((k for k in ("dps", *price_match.DEFENCES) if k in features), None)
    totals = {f"the {name}": r["times"] for name in TOTAL.values() for r in lines if r.get("whole") and name in r["text"]}
    level = lambda text: bool(price_match.LEVELS.search(text.lower()))  # noqa: E731
    dear = []
    for r in lines:
        times = r.get("times") or (totals.get(r.get("in"), 0) if r.get("in") != "the damage" else 0)
        if not r.get("whole") and re.search(r"\d", r["text"]) and (times >= RAISES or level(r["text"])):
            dear.append((times, r["text"]))
    dear = [text for _, text in sorted(dear, key=lambda x: -x[0])]
    if not kind or not dear:
        return None

    def least(text: str) -> str:
        if re.search(r"\b(reduced|less|fewer)\b", text):   # less is better or worse: trade_link.py knows which
            return text
        said = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)][:2 if text.startswith("Adds ") else 1]   # the site searches "Adds # to #" by its average
        return f"{text} :: {statistics.mean(said) * (1 if level(text) else 0.8):.3g}:"

    must = [t for t in dear if level(t)][:1]
    must += [t for t in dear if t not in must][:1]
    rest = [least(t) for t in dear if t not in must][:3]
    counts = size == "dps" or (size and totals.get(f"the {TOTAL[size]}", 0) >= RAISES)
    return {"item": "", "category": kind, "rarity": "rare", "mods": [least(t) for t in must], "group": f"{max(1, len(rest) - 1)} of {' | '.join(rest)}" if rest else "",
            "filters": [f"{size}={0.8 * features[size]:.0f}:"] if counts else []}


def link(spec: dict | None) -> str | None:
    """The trade search of a spec from comparable() or listings.search_for(). None where the trade site has no such line."""
    if not spec:
        return None
    args = [spec["item"]] if spec["item"] else ["--category", spec["category"]]
    args += ["--rarity", spec["rarity"]] + [x for m in spec["mods"] for x in ("--mod", m)] + [x for f in spec["filters"] for x in ("--filter", f)]
    args += ["--group", spec["group"]] if spec.get("group") else []
    try:
        a = trade_link.parser().parse_args(args)
        a.league = trade_link.default_league()
        return trade_link.link(trade_link.build(a)[0], a.league)
    except (trade_link.NotFound, SystemExit, OSError):
        return None


def rates() -> dict[str, float]:
    book = prices.Book()
    return {"chaos": book.rate("c"), "exalted": book.rate("e")}


def listed_prices() -> dict[str, list]:
    """{name in small letters: [divines, when, page]} of everything with a price of its own: currency, gems, uniques at any roll."""
    return {key.split("/", 1)[1]: [r["divine"], f"{r['time']:%Y-%m-%dT%H:%MZ}", key.split("/", 1)[0]] for key, r in prices.Book().rows.items() if r.get("divine") and "/" in key}


def slot_of(text: str) -> str | None:
    """The slot whose near-<slot>.gz the answer needs, None for an item without an estimate."""
    rarity, names = head(text)
    if rarity != "Rare":
        return None
    bases = listings.bases()
    base = max((b for b in bases if any(re.search(rf"\b{re.escape(b)}\b", n) for n in names)), key=len, default="")
    pool = bases.get(base, "")
    return None if not pool or pool.startswith(("tablet", "jewels")) else value_model.slot(pool)


def answer(text: str) -> dict:
    """{"name", "base", "rarity"} and either "price" or "why" there is none.

    price: "ask" (what items like it ask), "low", "high" (half of such estimates are inside), "sure", "because", "least" (true: only a minimum), "mirror", "rough" (look before you list),
    "quick" (to sell within a day, from the owner's own sales, or None when that isn't lower or is under LEAST_QUICK) and "sales" (how many). lines: rows(). near: the closest saved listings. doubts: what the
    saved listings have no example of. link: the trade search."""
    text = text.replace("\r\n", "\n").strip()
    rarity, names = head(text)
    if not rarity or not names:
        return {"why": "That isn’t an item from the game. Hover it in the game, press Ctrl+C, then paste it here."}
    if re.search(r"^(LevelReq|Implicits): ", text, re.M):
        return {"why": "That was copied from Path of Building. Hover the item in the game, press Ctrl+C, then paste it here."}
    out = {"name": names[0], "base": names[1] if len(names) > 1 else "", "rarity": rarity.lower(), "facts": [], "price": None, "lines": [], "near": [], "doubts": [], "link": None, "why": ""}
    now = rates()
    if slot_of(text) is None:
        found = listed_prices().get(names[0].lower())
        if found:
            unique = rarity == "Unique"
            return out | {"single": {"price": asked(found[0], now), "seen": found[1]}, "why": "The cheapest copy at any roll. A good roll can be worth far more." if unique else ""}
        return out | {"why": "Only rare gear is priced from its lines. Jewels, tablets, magic and plain items aren’t yet." if rarity != "Unique" else "There is no saved price for this unique."}
    item, _ = listings.read_item(text)
    out["base"] = item["base"]
    level = re.search(r"^Item Level: (\d+)", text, re.M)
    out["facts"] = [f"Item level {level[1]}"] if level else []
    if not listings.rolls(item["mods"]):
        return out | {"why": "This item has no rolled lines to price."}
    features = price_match.features(listings.own_mods(item["mods"]), listings.shown_stats(text))
    v = item_value.value(item, features)
    p = v["price"]
    wide = v["search"] or listings.search_for({**item, "features": features})
    if not p:
        out["link"] = link(wide)
        return out | {"why": "There are no saved listings to price it from."}
    matches = next(f for f in v["factors"] if f["name"] == "matches")
    least = bool(p.get("nothing_as_good_saved"))
    seen = max((o["seen"] for o in matches["listings"]), default="")
    ask = asked(p["divine"], now)
    lines = rows(item, features, v)
    out["link"] = link(comparable(item, features, lines)) or link(wide)
    quick = v["sales"]["divine"] if v["sales"] else None
    dearer = bool(quick) and quick >= p["divine"]   # what sold in a day fetched more than the estimate: no lower price to name, but a reason not to go under it
    if dearer or (quick and quick < LEAST_QUICK * p["divine"]):
        quick = None
    return out | {
        "price": {"ask": ask, "low": asked(p["low"], now, ask), "high": asked(p["high"], now, ask), "at": [p["divine"], p["low"], p["high"]], "sure": SURE[p["confidence"]],
                  "level": p["confidence"], "because": p["because"], "least": least, "mirror": bool(p.get("mirror_tier")), "only": bool((p.get("mirror_tier") or {}).get("one_of_a_kind")), "rough": p["too_rough_to_list_by"], "matches": len(matches["listings"]), "newest": seen,
                  "quick": asked(quick, now) if quick else None, "sales": v["sales"]["sales"] if v["sales"] else 0},
        "lines": lines,
        "doubts": doubts(v["missing"]) + (["Going by your own sales, gear like this goes within a day at this price or more, so don’t list it for less."] if dearer else []),
        "near": [{"price": asked(o["divine"], now), "base": o["base"], "seen": o["seen"],
                  "mods": [t for mark, t, _ in map(listings.split_mod, o["mods"].split(" | ")) if mark not in listings.ADDED]} for o in matches["listings"]]}


def said(text: str) -> str:
    return json.dumps(answer(text), ensure_ascii=False)


# --- in the page ----------------------------------------------------------------
class Near(value_model.Triangles):
    """The triangles of a packed model, in single precision, each from its own file."""

    def __missing__(self, name: str) -> tuple[list[list[float]], list[float]]:
        flat, rows_, across, at = array("f"), [], [], 0
        flat.frombytes((self.path / f"near-{name}").read_bytes())
        while at < len(flat):
            end = at + len(rows_)
            rows_.append(flat[at:end].tolist())
            across.append(flat[end])
            at = end + 1
        self[name] = rows_, across
        return self[name]


def opened(folder: Path) -> None:
    """Makes item_value.py answer from an unpacked pack, in which nothing can be learned anew. Only the page calls it."""
    kept = json.loads((folder / "kept.json").read_text(encoding="utf-8"))
    others = [{**i, "time": datetime.fromisoformat(i["time"])} for i in json.loads((folder / "listings.json").read_text(encoding="utf-8"))]
    model = value_model.Model.__new__(value_model.Model)
    learned = json.loads((folder / "model.json").read_text(encoding="utf-8"))
    model.worthy = line_worth.Worth.restored(learned.pop("worthy"))
    model.__dict__.update(learned)
    model.items = [i for i in others if i["div"]]
    model.factors = Near(folder), Near(folder)["parts"]
    value_model.db._checked = True   # the packed tables are the newest there are here
    item_value.learned = lambda: (others, model)
    item_value.line_worth = lambda: model.worthy
    item_value.mirror = lambda: kept["mirror"]
    item_value.orb_prices = lambda: kept["orbs"] and tuple(kept["orbs"])
    globals().update(rates=lambda: kept["rates"], listed_prices=lambda: kept["prices"])


# --- packing --------------------------------------------------------------------
def tables(file: Path) -> None:
    """The game tables an estimate reads, as a database of their own with the same names."""
    with sqlite3.connect(file) as to:
        value_model.db.game()
        to.execute("attach database ? as game", (str(value_model.db.GAME),))
        for t in (*TABLES, *BESIDE):
            to.execute(f'create table "{t}" as select rowid as "rowid", * from game."{t}"' if t in TABLES else f'create table "{t}" as select * from game."{t}"')
        marks = ",".join("?" * len(TABLES))
        to.execute(f'create table source_row as select * from game.source_row where table_name in ({marks})', TABLES)
        to.execute('create index by_table on source_row (table_name, "row")')
        to.execute('create index by_pool on pool_modifier (pool)')
        to.commit()
        to.execute("detach database game")
    to.close()


def modules() -> list[Path]:
    """This tool and every tool it loads, found in their import lines, so that a pack is the same whoever writes it. What a function imports only when it runs is
    left out unless LATER names it: the test runs a pack by itself."""
    here, found, left = Path(__file__).resolve().parent, set(), [Path(__file__).stem, *LATER]
    while left:
        path = here / f"{left.pop()}.py"
        if path in found or not path.exists():
            continue
        found.add(path)
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            left += [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
    return sorted(found)


def folder() -> Path:
    return paths.private("app", "price")


def put(name: str, data: bytes) -> None:
    folder().mkdir(parents=True, exist_ok=True)
    part = folder() / f"{name}.part"
    part.write_bytes(data)
    part.replace(folder() / name)


def engine() -> Path:
    """Pyodide's files, fetched once for each pinned version and checked against its sum. Returns the folder for gather.py."""
    version, url, right = PYODIDE
    to = paths.private("app", "price-engine")
    if not all((to / version / n).exists() for n in (*ENGINE, LIBRARY)):
        with urllib.request.urlopen(url.format(version), timeout=120) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != right:
            raise SystemExit(f"Pyodide {version} isn't the file that was pinned: {hashlib.sha256(data).hexdigest()}")
        (to / version).mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            for n in (*ENGINE, LIBRARY):
                (to / version / n).write_bytes(t.extractfile(f"package/{n}").read())
    return to / version


def write() -> dict:
    """Packs the newest estimate for the page. Returns index.json's content."""
    others, model = item_value.learned()
    if not model:
        raise SystemExit("too few saved listings to price from, so the page gets nothing")
    if model.factors is None:
        model.factorise()
    orbs, now = item_value.orb_prices(), rates()
    kept = {"rates": now, "mirror": item_value.mirror(), "orbs": orbs, "prices": listed_prices()}
    learned = {k: getattr(model, k) for k in ("high", "middle", "asks", "names", "at", "size", "group", "pull", "weight", "usual")} | {"worthy": model.worthy.kept()}
    for pool in {i["pool"] for i in model.items}:
        model.usually(pool)
    said = lambda data: json.dumps(data, ensure_ascii=False).encode()  # noqa: E731
    small = lambda low: array("f", [x for row, across in zip(*low) for x in (*row, across)]).tobytes()  # noqa: E731
    pieces: dict[str, bytes] = {"pack/kept.json": said(kept), "pack/model.json": said(learned), "pack/near-parts": small(model.factors[1]),
                                "pack/listings.json": said([{**{k: x for k, x in i.items() if k != "id"}, "time": i["time"].isoformat()} for i in others])}
    root = paths.ROOT
    pieces |= {f"kit/tools/{p.name}": p.read_bytes() for p in modules()} | {f"kit/{n}": (root / n).read_bytes() for n in FILES} | {f"kit/{n}": b"" for n in READ}
    with tempfile.TemporaryDirectory() as t:
        tables(Path(t) / "game.sqlite")
        pieces["kit/db/game.sqlite"] = (Path(t) / "game.sqlite").read_bytes()
    pieces["data/sales/price-error.json"] = price_error.file().read_bytes() if price_error.file().exists() else b"{}"
    for p in (max(paths.private("raw").glob("*_poe-ninja-base-usage.json"), default=None), mods.COE):
        if p and p.exists():
            pieces[f"data/raw/{p.name}"] = p.read_bytes()
    slots = {kind: small(model.factors[0][kind]) for kind in model.group}
    ident = hashlib.sha256(b"".join(k.encode() + hashlib.sha256(v).digest() for k, v in sorted({**pieces, **slots}.items()) if k != "kit/db/game.sqlite")).hexdigest()[:16]
    before = json.loads((folder() / "index.json").read_text(encoding="utf-8")) if (folder() / "index.json").exists() else {}
    if before.get("id") == ident:
        return before
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as t:
        for name, data in pieces.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    put("pack.tar.gz", gzip.compress(ident.encode() + out.getvalue(), 6, mtime=0))   # every packed file begins with the id, so the page never mixes two packs
    for kind, data in slots.items():
        put(f"near-{kind}.gz", gzip.compress(ident.encode() + data, 6, mtime=0))
    put("python.zip", (engine() / LIBRARY).read_bytes())
    index = {"id": ident, "python": PYODIDE[0], "made": f"{datetime.now().astimezone().astimezone(item_value.timezone.utc):%Y-%m-%dT%H:%MZ}", "listings": len(others),
             "newest": max(i["time"] for i in others).isoformat(), "slots": sorted(slots)}
    paths.write_json(folder() / "index.json", index)   # last, so that it never names what isn't there yet
    return index


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", choices=["write", "show"], default="write")
    ap.add_argument("item", nargs="?", help="show: a file with the copied item, or - for stdin")
    a = ap.parse_args()
    if a.what == "show":
        if not a.item:
            ap.error("show needs the item's file")
        print(json.dumps(answer(sys.stdin.read() if a.item == "-" else Path(a.item).read_text(encoding="utf-8-sig")), ensure_ascii=False, indent=1))
        return 0
    got = write()
    size = sum(p.stat().st_size for p in folder().glob("*"))
    print(f"the app can price from {got['listings']:,} saved listings, packed {got['made']}: {folder()} ({size / 1e6:.0f} MB, of which a visit reads the pack and one slot)")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
