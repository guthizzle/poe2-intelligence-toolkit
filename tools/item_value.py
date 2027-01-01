#!/usr/bin/env python3
"""What a rare item is worth, reasoned from every factor there is, with each factor shown so that you can disagree.

  python tools/item_value.py <item.txt>          the item copied in game (Ctrl+C), or - to read it from stdin
  python tools/item_value.py <item.txt> --json   the same, for a program
  python tools/item_value.py <item.txt> --set damage=90 --why "it has no attack speed"
        your own number for one factor, and the price again. Repeat both for more. --set "melee skills=x3" changes what one line
        multiplies the price by; --set price=150 is your own verdict. Saved, so sold.py show can put it beside the sale
  python tools/item_value.py <item.txt> --hide-matches     as if nobody had a listing with the item's main line
  python tools/item_value.py test [--least 20]   how far off it is: saved listings priced from all the others, and again with their
        matches hidden too. One in 8, a few minutes; --every 1 takes them all, in half an hour
  python tools/item_value.py test --unseen <folder> [--half a | --learn]   listings read for a test and kept out of the saved ones: by kind and level
  python tools/item_value.py learn               learn the prices from the saved listings now. It starts by itself when that is due
  python tools/item_value.py test --sales        the same against what the owner's items sold for

The factors:
  similar   all saved listings: what each of the item's lines does to the price, and what the listings nearest to it ask (tools/value_model.py)
  matches   saved listings with the same key lines
  damage    what listings of this kind ask for equal damage, whatever gives it. A second opinion
  cost      how many rolls the lines take, at today's price of the orbs. Asks don't follow it, so it only counts when there is nothing else
Shown beside them, without a number of their own: who wears the base, and what such an item sells for within a day (tools/price_error.py, from
the owner's sales and what stood unsold; without its file, the share of such prices that the sales fetched).

Every item gets a price, also one better than everything saved. How good it is as a whole is held against the best its own base can roll (value_model.standing), with no list of
bases or modifiers. When nothing of its kind is saved that is as good, the range is as wide as such prices were off when every item as good was hidden. Armour, evasion or
energy shield above the most the base can roll, as sanctifying can give, raises the price by how far it is past that and past the best saved.

"similar" and "matches" decide, half each, with any factor you set yourself beside them. Each estimate says how far off ones like it were: 1.3 times with close
listings saved, over 2 without any. Where that is too rough to list by, it says so and prints the search that settles it. It learns from
the listings in this copy (tools/listings.py); one search for the item's own kind is enough to start. With none it has only the craft
cost, which is no better than a guess. What it learned is kept in the private folder (price-model/): learning
takes about a minute and runs beside an answer, never before it, once enough new listings of a kind are in. Asks, not sales. Nothing here goes online. Stdlib only.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys
import time
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import listings
import metrics
import mods
import paths
import price_match
import prices
import quick_sale
import records
import sales
import toolkit
import unique_copies  # noqa: E402
import value_model
from line_worth import STATS, Worth

COUNTS = {"similar": 2.0, "matches": 2.0, "damage": 1.0, "cost": 1.0}   # the last two only when somebody set them by hand
# How far off estimates were, by how unsure the model was: 7,754 listings asking 1 divine or more, each priced by a model that hadn't seen it, 2026-12-30
# (unsure up to, half within this many times, 8 in 10 within this many, confidence).
MISS = ((0.55, 1.3, 1.8, "HIGH"), (0.95, 1.6, 2.6, "MEDIUM"), (1.25, 1.9, 3.7, "LOW"), (math.inf, 2.8, 7.7, "VERY LOW"))
# Its key lines never seen together on this kind: 1,490 listings with all like them hidden, 2026-12-28. Off either way, not only low. Gold
# Amulets with +3 projectile levels, Spirit and two rarity lines came out at a fifth of their asks until the first of them were saved
APART = 2.0, 3.7, "LOW"
GUESS = 2.8, 7.6, "VERY LOW"   # the same with only the craft cost
ROUGH = 1.65         # an estimate that is typically further off than this isn't good enough to list by
HARD = 1 / 100       # a line rarer than this per roll gets a Fracturing Orb, which takes the right one 1 time in 4
OWN = {"matches": 1.4, "damage": 2.4, "cost": 2.8}   # half of each factor's own prices were within this many times
FLOOR = 40, 20       # so many listings read in one minute at one price of so many divines or more show where a search began
LEARN_FROM = 10, 50  # listings of the item's own kind, or of any kind. Ten of its own already gave 2.2 times off, twenty 2.0
COST = 1.8, 0.6      # what items ask that take so much to make: 1.8 x cost^0.6. Always saying 10 divines did as well (2.7 times off)
CLASH = 3            # factors further apart than this disagree
FRACTURE_FROM = 4    # modifiers a rare needs for a Fracturing Orb
SEARCH_FROM = 2      # divines from which one search is worth its requests
NAMES = {"matches": "Direct matches", "similar": "Similar items", "damage": "Equal damage", "cost": "Cost to make"}
DECIDE = toolkit.DECIDE
NEAR_TOP = 3.0       # value_model.standing() from where an item is near the top of its kind: six is perfect
WEAPON_FROM = 0.7    # and the share of the best damage from where a weapon is
# How far off a price is when nothing as good is saved: (half within this many times, 8 in 10). 1,039 items near the top of their kind priced with every one of the kind as good
# or better hidden (2026-12-30): right in the middle (1.08 times under the ask), 1.5 and 2.5 times off; the 33 best of their kinds 2.0 and 3.7
BEYOND = 2.0, 3.8
# Defence past the most its base can roll: the price grows e to this power for each whole share past it. Rests on few: an ask of 2,000 and the owner's word on two robes at 1.13 and 1.15
# of the most, eleven asks between 1.02 and 1.08, one of them against it (70 divines where this says 440). So the range is wider still
# On 31 December 2026, 432 items read for a test: one was past everything saved, a shield at 1.07 asked at 1,900. This rule said 1,690 and 20.6 would have hit it
PAST_GROWS = 19
PAST_MOST = 0.2      # further past than this nobody has seen one, so it raises the price no more
PAST_OFF = 2.2, 4.5
FANTASY = 4          # mirrors: asks above this many (one ring stood at 99) are no evidence and are left out
KEEP = 4             # learned models that stay, as copies of the toolkit at different versions share the folder
MIRROR = "currency/mirror of kalandra"


# --- the item and the listings -------------------------------------------------
def prepared(base: str, mods_: list[str], features: dict, corrupted: bool) -> dict:
    own = listings.own_mods(mods_)
    marked = [(mark, line) for mark, text, _ in map(listings.split_mod, mods_) for line in text.split(" / ")]
    enchants, fractured = ([t for m, t in marked if m == mark] for mark in "EF")
    return {**value_model.prepared(base, listings.bases()[base], own, features, corrupted, enchants, fractured), "words": {mods.shape(m): m for m in own}}


@lru_cache(None)
def mirror() -> float | None:
    """What a Mirror of Kalandra costs in divines at the newest saved price."""
    try:
        return prices.Book().price(MIRROR)
    except (KeyError, SystemExit, FileNotFoundError, ValueError):
        return None


@lru_cache(None)
def rolled() -> frozenset[str]:
    """The shape of every line a modifier table holds."""
    texts = [m["text"].replace(" (Local)", "") for m in value_model.db.rows(mods.MODS)]
    return frozenset(mods.shape(line) for t in texts for line in (t, *t.split("\n")))


def is_unique(own: list[str]) -> bool:
    """A unique saved among the rares: no tier on any line, and a line no modifier gives. Ten Constricting Commands, saved by their base
    Viper Cap, stood among the rare helmets at 170 to 259 divines. own: mods as saved, with their marks."""
    if any(re.search(r"\{[PS]\d", m) for m in own):
        return False
    return any(mods.shape(line) not in rolled() for m in listings.own_mods(own) for line in m.split(" / "))


def not_a_rare(text: str) -> str:
    """For a copied unique, what it is worth: its market price, its rolls, and the saved copies as good, since no line of it is a rare's. "" for anything else."""
    lines = [x.strip() for x in text.lstrip("\ufeff").strip().splitlines()]
    if not (at := next((i for i, x in enumerate(lines) if re.fullmatch(r"(?i)Rarity: unique", x)), None)) and at != 0 or at + 1 >= len(lines):
        return ""
    name = lines[at + 1]
    if unique_copies.legacies("\n".join(lines[at:])):
        div, how = unique_copies.ask("\n".join(lines[at:]))
        return f"{name} is a unique, and its Legacies decide what it is worth: " + (f"{div:g} div, {how}" if div else how)
    item, _ = listings.read_item("\n".join(lines[at:]))
    import obtainable
    asked = obtainable.dearest(prices.Book(), name, mine=False)
    return "\n".join([f"{name} is a unique, not a rare, so its market price and the saved copies say what it is worth",
                      *unique_copies.beside(name, item["base"].rpartition(", ")[2], listings.own_mods(item["mods"]), asked and asked[0])])


def aged(looks: list[dict]) -> bool:
    """Its price had stood for more than a day when it was last seen, so nobody had taken it at that."""
    last = next((o for o in reversed(looks) if o.get("listed")), None)
    return bool(last) and (last["time"] - prices.when(last["listed"])).total_seconds() > 86400


def at_a_floor(items: list[dict]) -> set[str]:
    """Ids of listings read in one minute that all ask the same dear price. A trade page shows only the cheapest results, so a search that starts
    at 200 divines shows 50 that ask exactly 200, whatever they are: they say where the search began, not what such an item is worth."""
    by: dict = {}
    for i in items:
        if i["div"] and i["div"] >= FLOOR[1]:
            by.setdefault((i["time"], i["search"], i["price"]), []).append(i["id"])
    return {n for ids in by.values() if len(ids) >= FLOOR[0] for n in ids}


def saved(max_age: float | None, found: list[dict] | None = None, without: tuple[str, ...] = ("tablet", "jewels")) -> list[dict]:
    """Every saved listing with a price, once, as the model reads it. found: these listings instead, such as those of an earlier day (tools/price_told.py).
    without: kinds of item left out; a craft prices jewels too (craft_market.every)."""
    out: dict = {}
    found = listings.saved(max_age) if found is None else found
    floor = at_a_floor(found)
    most = FANTASY * (mirror() or math.inf)
    for i in sorted((i for i in found if i["id"] not in floor), key=lambda i: i["time"]):
        pool = listings.bases().get(i["base"], "")
        if i["div"] and i["div"] <= most and pool and i["mods"].strip() and not pool.startswith(without) and not is_unique(i["mods"].split(" | ")):
            seen = listings.comparable(i)
            out[listings.looks_like(i)] = {**prepared(i["base"], i["mods"].split(" | "), seen["features"], seen["corrupted"]),
                                           "div": i["div"], "time": i["time"], "id": i["id"], "ilvl": i["ilvl"], "mods": i["mods"], "aged": aged(i["looks"])}
    return list(out.values())


def stamp() -> str:
    """Changes with everything saved() reads: the saves in the database, the owner's sales, what `reader` names."""
    kinds = "listings", "prices", "sales", "own-marks", "old-prices"
    saves = records.connect(*kinds).execute(f"select id, sha256, gone from save where kind in ({','.join('?' * len(kinds))}) order by id", kinds).fetchall()
    files = [p for pattern in ("sales/sold.*jsonl", "sales/history.*", "sales/own-looks.json", "prices/20*/INDEX.md") for p in sorted(paths.data_dir().glob(pattern))]
    beside = [(p.name, p.parent.name, (s := p.stat()).st_size, s.st_mtime_ns) for p in files]
    return hashlib.sha256(json.dumps([saves, beside, prices.LEAGUE, reader()]).encode()).hexdigest()[:20]


@lru_cache(None)
def code() -> str:
    """Changes with the game's tables and the tools an estimate is worked out by."""
    here = Path(__file__).resolve().parent
    text = b"".join((here / f"{n}.py").read_bytes() for n in ("item_value", "line_worth", "listings", "mods", "price_match", "prices", "linear", "value_model"))
    tables = value_model.db.game().execute("select file, size from built_from order by file").fetchall()
    return hashlib.sha256(text + repr([tuple(r) for r in tables]).encode()).hexdigest()


@lru_cache(None)
def reader() -> str:
    """Changes with the tables and the code that turn a saved listing into what the model reads, not with any other, nor with comments: every copy of the toolkit
    would otherwise read all the listings anew, half a minute, and push out what the others had kept."""
    here = Path(__file__).resolve().parent
    text = [metrics.fingerprint(compile((here / f"{n}.py").read_text(encoding="utf-8"), n, "exec", optimize=2)) for n in ("listings", "mods", "price_match", "value_model")]
    text += [metrics.fingerprint(f.__code__) for f in (saved, prepared, at_a_floor, aged, is_unique, rolled.__wrapped__, mirror.__wrapped__)] + [FLOOR, FANTASY]
    return hashlib.sha256(repr([text, taught()]).encode()).hexdigest()


def taught() -> list[tuple]:
    return [tuple(r) for r in value_model.db.game().execute(f"select file, size from built_from where {' or '.join(['file like ?'] * len(TAUGHT))} order by file", TAUGHT)]


TAUGHT = "%/item-mods/%", "%/item-bases/%", "%craftofexile-weights%"     # what the learning reads of the game: another table that grows changes no price


@lru_cache(None)
def learner() -> str:
    """Changes with the tools and tables that learn, not with comments, nor with a tool that only prepares what they learn from: that shows in the listings."""
    here = Path(__file__).resolve().parent
    text = [metrics.fingerprint(compile((here / f"{n}.py").read_text(encoding="utf-8"), n, "exec", optimize=2))
            for n in ("value_model", "line_worth", "linear", "mods", "mod_weights", "price_match")]
    return hashlib.sha256(repr([text, taught()]).encode()).hexdigest()[:10]


_learned: list = []   # which saved listings, and learned() of them, for a program that asks for several items
GREW = 10, 0.05       # new listings of one slot, and their share of it, from where the model is learned again
OTHERS = 0.1          # share of the listings that read differently now, from where an older model can't be used any more


def learned() -> tuple[list[dict], value_model.Model | None]:
    """(every saved listing as the model reads it, the model learned from them all; None with too few). Learning takes about a minute, so it is kept in the
    private folder's price-model/ for every process and copy, and nobody waits for the next one: once enough new listings are in, a process of its own learns
    them while this one answers from the last. The listings an item is held against are always today's."""
    folder = paths.data_dir() / "price-model"
    if not kept_here():
        others = saved(None)
        return others, value_model.Model(others) if len(others) >= LEARN_FROM[1] else None
    now = stamp()
    if _learned and _learned[0] == (folder, now):
        return _learned[1]
    known = folder / f"listings-{now}.json"
    try:
        others = [{**i, "time": datetime.fromisoformat(i["time"])} for i in json.loads(known.read_text(encoding="utf-8"))]
    except (OSError, ValueError):
        others = saved(None)
        paths.write_json(known, [{**i, "time": i["time"].isoformat()} for i in others], None)
    if len(others) < LEARN_FROM[1]:
        return others, None
    model = last_model(folder)
    grown = behind(model, others) if model else None
    if grown is None:
        print("item_value.py: learning the prices from the saved listings, which takes about a minute; the next answers take seconds", file=sys.stderr)
        model = learn(others)
    elif grown:
        print(f"item_value.py: {', '.join(f'{n} new {kind}' for kind, n in grown.items())} aren't in the learned prices yet. "
              "They are being learned beside this and count in about a minute", file=sys.stderr)
        learn_beside(folder)
    _learned[:] = [(folder, now), (others, model)]
    return others, model


def kept_here() -> bool:
    """What is learned belongs in the private folder, so not for a test with a market of its own."""
    return prices.PRICES == paths.prices() and paths.data_dir().is_dir()


def last_model(folder: Path) -> value_model.Model | None:
    """The newest model that these tools learned."""
    for file in reversed(oldest(folder, f"model-{learner()}-*.zip")):
        try:
            return value_model.Model.opened(file)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            continue
    return None


def behind(model: value_model.Model, others: list[dict]) -> dict[str, int] | None:
    """{slot: new listings} for each slot with enough of them to learn again. None when so many of the old ones read differently now that the model is of no use."""
    seen = {i["id"]: (i["features"], i["div"]) for i in model.items}
    both = [i for i in others if i["id"] in seen]
    if sum(seen[i["id"]] != (i["features"], i["div"]) for i in both) > OTHERS * len(both) or len(both) < (1 - OTHERS) * len(seen):
        return None
    new = Counter(value_model.slot(i["pool"]) for i in others if i["div"] and seen.get(i["id"]) != (i["features"], i["div"]))
    return {kind: n for kind, n in new.items() if n >= max(GREW[0], GREW[1] * len(model.group.get(kind, ())))}


def learn(others: list[dict]) -> value_model.Model:
    """Learns the prices from these listings and keeps them for everybody."""
    folder = paths.data_dir() / "price-model"
    got = value_model.Worth.learned(others)
    paths.write_json(folder / f"worth-{learner()}-{stamp()}.json", got.kept(), None)
    model = value_model.Model(others, got)
    model.save(folder / f"model-{learner()}-{stamp()}.zip")
    for pattern in ("listings-*.json", "model-*.zip", "worth-*.json"):   # made from the saved listings, so an old one is of no use
        for old in oldest(folder, pattern)[:-KEEP]:
            old.unlink(missing_ok=True)
    return model


def learn_beside(folder: Path) -> None:
    """learn() in a process of its own, unless one is at it already."""
    sign = folder / "learning"
    with contextlib.suppress(OSError):
        if sign.exists() and time.time() - sign.stat().st_mtime > LONGEST:
            sign.unlink()
        sign.touch(exist_ok=False)
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "learn"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)


def cmd_learn() -> None:
    """What learn_beside() starts."""
    folder = paths.data_dir() / "price-model"
    try:
        learn(saved(None))
    finally:
        (folder / "learning").unlink(missing_ok=True)


def oldest(folder: Path, pattern: str) -> list[Path]:
    """These files, the oldest first. Another process may take one away while we look."""
    found = []
    for file in folder.glob(pattern):
        try:
            found.append((file.stat().st_mtime, str(file)))
        except FileNotFoundError:
            pass
    return [Path(name) for _, name in sorted(found)]


_worth: list = []   # which saved listings, line_worth() of them, and when that was looked up
LONGEST = 600        # seconds after which a learning process is taken for dead
LOOK_AGAIN = 60      # seconds before a program that stays open looks whether something newer was learned


def line_worth() -> Worth:
    """What every line is worth by all saved listings (tools/line_worth.py), from the newest that was learned. Kept beside the models."""
    if not kept_here():
        now = str(prices.PRICES), len(listings.saved(None))
        if not _worth or _worth[0] != now:
            _worth[:] = [now, Worth.learned(saved(None))]
        return _worth[1]
    folder = paths.data_dir() / "price-model"
    if _worth and _worth[2:] and _worth[0].parent == folder and time.monotonic() - _worth[2] < LOOK_AGAIN:
        return _worth[1]
    now = next(reversed(oldest(folder, f"worth-{learner()}-*.json")), folder / f"worth-{learner()}-{stamp()}.json")
    if not _worth or _worth[0] != now:
        try:
            got = Worth.restored(json.loads(now.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            got = Worth.learned(saved(None))
            paths.write_json(now, got.kept(), None)
        _worth[:] = [now, got]
    _worth[2:] = [time.monotonic()]
    return _worth[1]


def main_line(item: dict) -> str | None:
    """The key line the item is searched by: its most skill levels, else the one worth most."""
    known = line_worth()
    keys = [k for k in item["features"] if known.key(item["pool"], k)]
    return min(keys, key=lambda k: (not price_match.LEVELS.search(k), -item["features"][k] if price_match.LEVELS.search(k) else -known.surely(item["pool"], k)), default=None)


def called(item: dict, line: str) -> str:
    """A line in the item's own words where it is one of its mods, else what the total is."""
    if line in item.get("words", {}):
        return item["words"][line]
    size, name = item["features"].get(line, 0), {"dps": "DPS", "res": "total resistance", "life": "maximum life", **price_match.DEFENCES}.get(line, line)
    return f"{size:,.0f} {name}" if size else name


def alike(item: dict, other: dict, line: str) -> bool:
    """The other listing is of the item's kind and has this line at a like roll."""
    a, b = item["features"][line], other["features"].get(line, 0)
    return item["pool"] == other["pool"] and (a == b if price_match.LEVELS.search(line) else price_match.ratio(a, b) >= price_match.ALIKE)


# --- the factors ---------------------------------------------------------------
def span(rows: list[dict]) -> list[str]:
    return [f"{t:%Y-%m-%dT%H:%MZ}" for t in (min(o["time"] for o in rows), max(o["time"] for o in rows))] if rows else []


def from_matches(item: dict, others: list[dict]) -> dict:
    kind = [o for o in others if o["pool"] == item["pool"]]
    got = price_match.match(item, kind, line_worth())
    near = [] if got["nowhere"] else got["near"]
    guess = price_match.estimate(near)
    apart = statistics.mean(o["distance"] for o in near) if near else None
    return {"estimate": guess, "rests_on": f"{len(near)} saved listings with the same key lines" + ("" if guess or not near else f"; {price_match.LEAST} are needed"),
            "seen": span(near), "apart": apart, "better": [o["div"] for o in got["better"][:2]],
            "listings": [{"divine": o["div"], "apart": round(o["distance"], 1), "base": o["base"], "mods": o["mods"], "seen": f"{o['time']:%Y-%m-%dT%H:%MZ}"} for o in near]}


def to_fracture(item: dict) -> dict | None:
    """The line somebody would buy a cheap item for, to lock it with a Fracturing Orb and craft the rest: a near-perfect roll of the best
    tier of a modifier only the Genesis Tree gives (the owner's explanation, 2026-12-25). It is a warning without a price of its own: ordinary
    best tiers (rarity, cast speed, +5 levels) asked no more than the estimate, 81 listings against 83 without one. Of 553 saved below
    2 divines none had a line like this, so it warns rarely."""
    pool, own = listings.bases()[item["base"]], [(mark, text) for mark, text, _ in map(listings.split_mod, item["mods"]) if mark not in listings.ADDED]
    if item["corrupted"] or len(own) < FRACTURE_FROM or any(mark == "F" for mark, _ in own):
        return None
    best = next(((t, size) for _, t in own if (size := value_model.top_roll(pool, t))), None)
    if not best:
        return None
    text, (low, high) = best
    number = re.search(r"\d+(?:\.\d+)?", text)[0]
    return {"line": text, "best_tier": f"{low:g} to {high:g}" if high > low else f"{high:g}", "one_in": len(own),
            "search": {"id": "fracture-bases", "decides": "what a crafting base with this roll asks", "item": item["base"], "category": "", "rarity": "rare",
                       "mods": [f"{text} :: {number}:"], "any": [], "any_min": 1, "filters": [], "sort": "cheapest", "take": 20}}


_kept_orbs: list = []      # for which market, orb_prices() of it, and when that was looked up


def orb_prices() -> tuple[float, float, str] | None:
    """(Chaos Orb, Fracturing Orb, when), in divines."""
    if not _kept_orbs or _kept_orbs[0] != prices.PRICES or time.monotonic() - _kept_orbs[2] > LOOK_AGAIN:
        _kept_orbs[:] = [prices.PRICES, _orb_prices(), time.monotonic()]
    return _kept_orbs[1]


def _orb_prices() -> tuple[float, float, str] | None:
    try:
        book = prices.Book()
        keys = "currency/chaos orb", "currency/fracturing orb"
        return *(book.price(k) for k in keys), f"{min(book.rows[k]['time'] for k in keys):%Y-%m-%dT%H:%MZ}"
    except (KeyError, SystemExit, FileNotFoundError, ValueError):
        return None


def from_cost(item: dict, orbs: tuple | None) -> dict:
    """Two Chaos Orbs for each roll on one side, line by line, and a Fracturing Orb for the hardest one. Rough on purpose."""
    known = line_worth()
    wanted = {k: r for k, r in item["rarity"].items() if known.pays(item["pool"], k) or re.search(r"damage$|armour|evasion|energy shield|life$|resistance", k)}   # those in a total too
    chances = {k: r["odds"] for k, r in wanted.items() if r and r["odds"]}
    unknown = [called(item, k) for k, r in wanted.items() if not (r and r["odds"])]
    rolls = [f"{called(item, k)} 1 in {1 / p:,.0f} rolls" for k, p in sorted(chances.items(), key=lambda x: x[1])[:4]]
    out = {"estimate": None, "rests_on": "; ".join(rolls + [f"no odds for {k}" for k in unknown]) or "no wanted lines", "seen": [], "no_odds_for": unknown}
    if chances and orbs:
        chaos, fracture, when = orbs
        cost = 2 * chaos * sum(1 / p for p in chances.values()) + 4 * fracture * (min(chances.values()) < HARD)
        out |= {"to_make": cost, "estimate": COST[0] * cost ** COST[1], "seen": [when, when]}
    return out


def trust(name: str, found: dict[str, dict], known: bool) -> str:
    """How far to trust one factor. known: listings of this kind have the item's main line, at another roll."""
    if not found[name]["estimate"]:
        return "none"
    if name == "similar":
        return {"HIGH": "high", "MEDIUM": "medium"}.get(miss(found)[2], "low")
    if name == "matches":
        return "high" if found[name]["apart"] <= price_match.CLOSE else "medium"
    return "low" if name == "cost" or not known else "medium"


def factors(item: dict, others: list[dict], model: value_model.Model | None, orbs: tuple | None) -> dict[str, dict]:
    kind = [o for o in others if o["pool"] == item["pool"]]
    out = {"matches": from_matches(item, others)}
    out["similar"] = {"estimate": model and model.estimate(item), "unsure": model and model.spread(item), "never_together": bool(missing(item, others)), "seen": span(others),
                      "rests_on": f"{len(others):,} saved listings, {len(kind)} of this kind"}
    by = model and model.by_damage(item)
    out["damage"] = {"estimate": by and by[0], "rests_on": f"{by[1]} saved listings of this kind" if by else "too few of this kind, or no damage lines",
                     "seen": span(kind) if by else []}
    out["cost"] = from_cost(item, orbs)
    return out


def lines(item: dict, others: list[dict], model: value_model.Model | None) -> list[dict]:
    """What each line multiplies the price by, against the middle listing of this kind, biggest first."""
    out, worth, on, here = [], model.against_usual(item) if model else {}, Counter(), Counter()
    for o in others:    # once through them all, not once a line: a search prices hundreds of items
        if found := worth.keys() & o["features"].keys():
            on.update(found)
            if o["pool"] == item["pool"]:
                here.update(found)
    for k, times in worth.items():
        out.append({"line": called(item, k), "times": times, "size": item["features"].get(k), "on_this_kind": here[k], "on_other_kinds": on[k] - here[k]})
    return sorted(out, key=lambda r: -abs(math.log(r["times"])))


def combined(found: dict[str, dict], yours: set[str] = frozenset()) -> tuple[float, dict[str, float]] | None:
    """(price, {factor: what it moved the price by}). "similar" and the matches decide, with whatever you set yourself; the
    craft cost only when there is nothing else."""
    have = {k: f["estimate"] for k, f in found.items() if f["estimate"]}
    use = {k: v for k, v in have.items() if k in ("similar", "matches") or k in yours} or have
    if not use:
        return None

    def mean(rows: dict[str, float]) -> float:
        by = {k: COUNTS[k] for k in rows}
        return math.exp(sum(by[k] * math.log(v) for k, v in rows.items()) / sum(by.values()))

    price = mean(use)
    return price, {k: price / mean({o: v for o, v in use.items() if o != k}) if len(use) > 1 else 1.0 for k in use}


def miss(found: dict[str, dict]) -> tuple[float, float, str]:
    """(half of such estimates were within this many times, 8 in 10 within this many, confidence)."""
    unsure = found["similar"].get("unsure")
    if unsure is None:
        return GUESS
    row = next(m[1:] for m in MISS if unsure <= m[0])
    return max(row, APART) if found["similar"].get("never_together") else row


def because(found: dict[str, dict]) -> str:
    if found["similar"]["estimate"] is None:
        return "matches only" if found["matches"]["estimate"] else "craft cost only"
    if miss(found) == APART:
        return "its best lines never seen together"
    return {"HIGH": "close listings saved", "MEDIUM": "some like it saved", "LOW": "few like it saved", "VERY LOW": "nothing like it saved"}[miss(found)[2]]


def top_of_kind(item: dict, others: list[dict]) -> dict | None:
    """None when something of its kind is saved that is as good, or it is nowhere near the top. Else {"times", "why"}: what its defence past anything its base can roll, and past
    the second best saved, multiplies an ordinary estimate by (1 for most), and why the price is rough. Damage past the most is in the estimate already."""
    known = line_worth()
    whole = lambda o: value_model.standing(o, known)[0]  # noqa: E731
    much, share = whole(item), value_model.total_share(item) or 0.0
    if much < NEAR_TOP and (item["share"] is None or share < WEAPON_FROM):
        return None
    kind = [o for o in others if o["pool"] == item["pool"]]
    if any(whole(o) >= much for o in kind) if much >= NEAR_TOP else any((o["share"] or 0) >= share and value_model.lacking(o) <= value_model.lacking(item) for o in kind):
        return None
    words = f"it has {share:.0%} of the most damage or defence its base can roll" if share else "its lines are near the best rolls there are"
    seen = max([1.0, *sorted((o["defence"] or 0.0 for o in kind), reverse=True)[1:2]]) if item["share"] is None else share
    past = min(max(share - seen, 0.0), PAST_MOST)
    return {"times": math.exp(PAST_GROWS * past), "why": f"{words}, and nothing of its kind is saved that is as good"
            + (f". Being {past:.0%} past the best raises it {math.exp(PAST_GROWS * past):.1f} times: a rule that rests on a dozen items" if past > 0.01 else "")}


def quick(item: dict, others: list[dict], model: value_model.Model) -> tuple[float, dict | None] | None:
    """(price, top_of_kind() of it: not None when nothing as good is saved, so the price is rough) of a prepared item, without the rest of the answer."""
    got = combined({"similar": {"estimate": model.estimate(item)}, "matches": from_matches(item, others)})
    top = got and top_of_kind(item, others)
    return got and (got[0] * (top["times"] if top else 1), top)


def missing(item: dict, others: list[dict]) -> list[str]:
    """What the data doesn't have, said plainly."""
    known = line_worth()
    own = [k for k in item["features"] if known.key(item["pool"], k)]
    out = [f"no {called(item, k)} on any item in the data, so it isn't in the price" for k in item["features"] if k not in own and k not in STATS and not known.of(item["pool"], k)]
    unpriced = len(out)
    for k in own:
        if not any(alike(item, o, k) for o in others):
            out.append(f"no {called(item, k)} on {item['pool']} in the data")
    if len(own) > 1 and len(out) == unpriced and not any(all(alike(item, o, k) for k in own) for o in others):
        out.append(f"no {item['pool']} with all {len(own)} key lines together in the data")
    return out


# --- the answer ----------------------------------------------------------------
def changes(sets: list[str], why: list[str]) -> list[tuple[str, str, str]]:
    if len(sets) != len(why) or not all(w.strip() for w in why):
        raise ValueError("every change needs its own reason, with the evidence")
    out = []
    for s, w in zip(sets, why):
        name, eq, value = s.rpartition("=")
        if not eq or not re.fullmatch(r"x?\d+(\.\d+)?", value) or float(value.lstrip("x")) <= 0:
            raise ValueError(f"{s!r} is not like damage=90, price=150 or \"melee skills=x3\"")
        out.append((name.strip().lower(), value, w.strip()))
    return out


def applied(found: dict[str, dict], parts: list[dict], wanted: list[tuple[str, str, str]]) -> tuple[list[dict], dict | None]:
    """Change factors and lines in place. Returns what was changed, and the verdict when the price itself was set."""
    done, verdict = [], None
    for name, value, why in wanted:
        if value.startswith("x"):
            hit = [r for r in parts if name in r["line"].lower()]
            if len(hit) != 1:
                raise ValueError(f"{name!r} fits {len(hit)} lines; the lines are: {'; '.join(r['line'] for r in parts)}")
            if not found["similar"]["estimate"]:
                raise ValueError("no saved listings to weigh lines by, so set a factor or the price")
            done.append({"what": hit[0]["line"], "from": hit[0]["times"], "to": float(value[1:]), "why": why})
            found["similar"]["estimate"] *= float(value[1:]) / hit[0]["times"]
            hit[0]["times"] = float(value[1:])
        elif name == "price":
            verdict = {"divine": float(value), "why": why}
        elif name in found:
            done.append({"what": name, "from": found[name]["estimate"], "to": float(value), "why": why})
            found[name]["estimate"] = float(value)
        else:
            raise ValueError(f"no factor {name!r}: use {', '.join(found)}, price, or a line with x, such as \"melee skills=x3\"")
    return done, verdict


def as_sold(r: dict) -> dict:
    """One of the owner's sales as an item to price."""
    return {**prepared(r["base"], r["mods"], r["features"], r["corrupted"]), "div": None}


def sold_at(pool: str, others: list[dict], model: value_model.Model | None) -> dict | None:
    """What the owner's sales fetched as a share of what this command says for them: of this kind when there are enough, else of all
    gear. Kinds without enough dear listings saved are left out, as nothing sensible can be said for them."""
    known = Counter(o["pool"] for o in others if o["div"] >= 1)
    rows = [r for r in _sales() if known[r["pool"]] >= LEARN_FROM[0] and not any(sales.twin(r, o) for o in others)] if model else []
    own = [r for r in rows if r["pool"] == pool]
    rows, of = (own, pool) if len(own) >= sales.ENOUGH else (rows, "all gear")
    if len(rows) < sales.ENOUGH:
        return None
    share = []
    for r in rows:
        item = as_sold(r)
        share.append(r["div"] / combined({"similar": {"estimate": model.estimate(item)}, "matches": from_matches(item, others)})[0])
    low, middle, high = statistics.quantiles(share, n=4)
    return {"middle_share": middle, "low_share": low, "high_share": high, "sales": len(rows), "of": of}


def buyers(base: str) -> dict | None:
    """Ladder characters wearing this base as a rare, when this copy has that capture."""
    import wearers
    of = wearers.of_base(base)
    return of and {"wear_it": of["n"], "wear_a_rare_of_its_kind": of["total"], "seen": of["day"]}


_fitted: list = []   # the saved listings of the last model, and the model: fitting takes most of a minute, and a program may ask for several items


def fitted(others: list[dict]) -> value_model.Model:
    if not _fitted or _fitted[0] != others:
        _fitted[:] = [others, value_model.Model(others)]
    return _fitted[1]


def value(item: dict, features: dict, max_age: float | None = None, sets: list[str] = (), why: list[str] = (), hide: bool = False) -> dict:
    """The whole answer. item: base, mods and corrupted, as listings.read_item gives them."""
    target = prepared(item["base"], item["mods"], features, item["corrupted"])
    others, model = learned() if max_age is None else (saved(max_age), None)
    line = main_line(target)
    if hide:
        others, model = [o for o in others if not (alike(target, o, line) if line else o["pool"] == target["pool"])], None
    own = sum(o["pool"] == target["pool"] for o in others)
    if not model and (own >= LEARN_FROM[0] or len(others) >= LEARN_FROM[1]):
        model = fitted(others)
    found = factors(target, others, model, orb_prices())
    parts = lines(target, others, model)
    changed, verdict = applied(found, parts, changes(list(sets), list(why)))
    got, how = combined(found, {c["what"] for c in changed}), because(found)
    out = {"item": {"base": item["base"], "kind": target["pool"], "mods": item["mods"], "corrupted": item["corrupted"], "sanctified": bool(item.get("sanctified")),
                    **{k: round(features[k]) for k in ("dps", *price_match.DEFENCES) if k in features}},
           "price": None, "factors": [], "lines": [{**r, "times": round(r["times"], 2)} for r in parts], "changed": changed, "verdict": verdict,
           "missing": missing(target, others), "buyers": buyers(item["base"]), "sales": None, "search": None,
           "to_fracture": to_fracture(item)}
    if got:
        half, most, confidence = miss(found)
        price, moved = got
        out["price"] = {"divine": price, "low": price / half, "high": price * half, "lowest": price / most, "highest": price * most,
                        "confidence": confidence, "because": how, "typically_off_by": half, "too_rough_to_list_by": half > ROUGH,
                        "as_good_ask": found["matches"]["better"]}
        if near := [o["divine"] for o in found["matches"]["listings"]]:   # what the closest ones ask is possible, however few they are
            out["price"] |= {"lowest": min(price / most, *near), "highest": max(price * most, *near)}
        top = top_of_kind(target, others)
        if top:
            half, most = map(max, PAST_OFF if top["times"] > 1.1 else BEYOND, (half, most))
            price *= top["times"]
            out["price"] |= {"divine": price, "low": price / half, "high": price * half, "lowest": price / most, "highest": price * most, "confidence": "VERY LOW" if top["times"] > 1.1 else "LOW",
                             "because": "better than everything saved of its kind", "typically_off_by": half, "too_rough_to_list_by": True, "best_of_its_kind": top}
        elif share := quick_sale.sells(target, price, line_worth()) if (quick_sale.saved() or {}).get("most") else sold_at(target["pool"], others, model):
            if share["middle_share"] >= quick_sale.LEAST:   # a talisman of 36 div was told to sell quickly at 1.4
                out["sales"] = {**share, "divine": price * share["middle_share"]}
    known = bool(line) and any(o["pool"] == target["pool"] and line in o["features"] for o in others)
    by_you = {c["what"] for c in changed}
    for name, f in found.items():
        half = OWN.get(name) or miss(found)[0]
        out["factors"].append({"name": name, "estimate": f["estimate"], "low": f["estimate"] and f["estimate"] / half, "high": f["estimate"] and f["estimate"] * half,
                               "trust": "yours" if name in by_you else trust(name, found, known), "used": bool(got and name in got[1]),
                               "moved_price_by": got[1].get(name) if got else None, **{k: v for k, v in f.items() if k not in ("estimate", "apart", "better", "unsure", "never_together")}})
    told = [f["estimate"] for k, f in found.items() if f["estimate"] and k != "cost"]
    out["clash"] = len(told) > 1 and max(told) / min(told) > CLASH
    if not got or out["price"]["confidence"] != "HIGH":
        out["search"] = listings.search_for({**item, "features": features}, line_worth())
    return out


def amount(x: float) -> str:
    return f"{x:,.0f}" if x >= 10 else f"{x:.1f}" if x >= 1 else f"{x:.2f}"


def based_on(f: dict) -> str:
    days = dict.fromkeys(x[5:16].replace("T", " ") for x in f["seen"])
    made = f"about {amount(f['to_make'])} div of orbs: " if f.get("to_make") else ""
    return made + f["rests_on"] + (f" (seen {' to '.join(days)} UTC)" if days else "")


def show(v: dict) -> None:
    i, p = v["item"], v["price"]
    size = "".join(f", {i[k]:,} {name} at 20% quality" for k, name in (("dps", "DPS"), *price_match.DEFENCES.items()) if k in i)
    print(f"{i['base']}{size}{', corrupted' if i['corrupted'] else ''}\n")
    if p:
        print(f"ESTIMATE {amount(p['divine'])} div, likely {amount(p['low'])} to {amount(p['high'])}, confidence {p['confidence']} ({p['because']}). "
              f"Such estimates are typically {p['typically_off_by']} times off, and 8 in 10 are inside {amount(p['lowest'])} to {amount(p['highest'])}")
        if top := p.get("best_of_its_kind"):
            print(f"WHY SO ROUGH: {top['why']}. Say the range with the price" + (". It is sanctified or corrupted, so it can't be copied with a mirror" if i["corrupted"] or i.get("sanctified") else ""))
        if s := v["sales"]:
            what = f"the owner's {s['sales']} sales of {s['of']}"
            if s["middle_share"] > 0.98:
                print(f"TO SELL QUICKLY: the estimate itself, no lower. {what[0].upper() + what[1:]} went at that or more")
            else:
                print(f"TO SELL QUICKLY, ABOUT {amount(s['divine'])} div: {what} went at {s['middle_share']:.0%} of such estimates in the middle (half at {s['low_share']:.0%} to {s['high_share']:.0%})")
        if p["too_rough_to_list_by"]:
            print("TOO ROUGH TO LIST BY: get listings like it first, with the search below")
        if p["as_good_ask"] and min(p["as_good_ask"]) < p["divine"]:
            print(f"AT LEAST AS GOOD, same base, asks {' and '.join(map(amount, p['as_good_ask']))} div: go below that to sell quickly")
    else:
        print("NO ESTIMATE: this copy has too few saved listings to learn from (tools/listings.py, governance/trade-access.md), and no craft cost: "
              "that needs `python tools/get.py prices` and `python tools/get.py weights` (the chances per roll)")
    if (b := v["to_fracture"]) and (not p or p["divine"] < SEARCH_FROM):
        print(f"DON'T LIST IT AT THAT: {b['line']} is a near-perfect roll of the best tier ({b['best_tier']}), and only the Genesis Tree gives it. Crafters buy "
              f"such an item to fracture that line (1 chance in {b['one_in']}), whatever the rest is. That isn't in the estimate. "
              f"Search first: {json.dumps(b['search'], ensure_ascii=False)}")
    if v["verdict"]:
        print(f"YOUR VERDICT {amount(v['verdict']['divine'])} div: {v['verdict']['why']}")
    print("\n| Factor | Suggests | Based on | Trust | Moved the price |\n|---|---|---|---|---|")
    for f in v["factors"]:
        own = f"{amount(f['low'])} to {amount(f['high'])} div" if f["estimate"] else "nothing"
        moved = f"x{f['moved_price_by']:.2f}" if f["used"] else "not by itself" if f["estimate"] else ""
        print(f"| {NAMES[f['name']]} | {own} | {based_on(f)} | {f['trust']} | {moved} |")
    for m in v["missing"]:
        print(f"| Missing | nothing | {m} | none | |")
    if v["missing"]:
        print(f"\n{DECIDE}")
    if p and p["because"] == "craft cost only":
        print("\nNo saved listings to learn from, so this is no better than a guess. One search for this kind of item, about 20 listings, "
              "makes a start: governance/trade-access.md, then tools/listings.py add")
    if v["clash"]:
        print("\nThe factors disagree by more than three times, so read what each rests on before you use the estimate.")
    for c in v["changed"]:
        print(f"\nCHANGED BY YOU: {c['what']} from {'nothing' if c['from'] is None else amount(c['from'])} to {amount(c['to'])}: {c['why']}")
    if near := v["factors"][0]["listings"]:
        print("\nMATCHES")
        for o in near:
            print(f"  {amount(o['divine']):>6} div  {o['apart']:.1f} apart  {o['base']}: {o['mods']}")
    if v["lines"]:
        print("\nLINES: what each one does to the price, against the middle listing of this kind")
        for r in v["lines"][:8]:
            print(f"  x{r['times']:<6.2f} {r['line']}" + (f": on {r['on_this_kind']} saved of this kind, {r['on_other_kinds']} of others" if r["size"] else ""))
    if b := v["buyers"]:
        print(f"\nBUYERS: {b['wear_it']:,} of {b['wear_a_rare_of_its_kind']:,} ladder characters with a rare of this kind wear this base ({b['seen']}). Not in the price")
    else:
        print("\nBUYERS: this copy has no ladder count for this base, and the price doesn't need one")
    if v["search"] and p and p["highest"] >= SEARCH_FROM:
        print(f"\nTO SETTLE IT, one search (about 7 requests): {json.dumps(v['search'], ensure_ascii=False)}")
    print("\nAsking prices, not sales. Disagree? --set <factor>=<div> --why \"<the evidence>\" gives the price again")


# --- keeping it for the sale ----------------------------------------------------
def record(v: dict) -> None:
    """Keep the estimate, and any changes, in the private folder: sold.py show puts it beside the sale."""
    path = paths.adding(prices.PRICES.parent / "sales" / "values.jsonl")
    row = {"time": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}", "base": v["item"]["base"], "mods": v["item"]["mods"],
           "estimate": v["price"] and v["price"]["divine"], "because": v["price"] and v["price"]["because"],
           "factors": {f["name"]: f["estimate"] for f in v["factors"] if f["estimate"]}, "changed": v["changed"], "verdict": v["verdict"]}
    same = lambda o: {k: v for k, v in o.items() if k != "time"} == json.loads(json.dumps({k: v for k, v in row.items() if k != "time"}))  # noqa: E731
    if any(map(same, recorded())):
        return   # task.py finish runs the command again
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def recorded() -> list[dict]:
    """Every answer somebody asked for, oldest first. Those told by themselves about the owner's items are tools/price_told.py's."""
    return sorted((r for rows in prices.saved("estimates").values() for r in rows if not r.get("item")), key=lambda r: r["time"])


# --- how good it is --------------------------------------------------------------
_rows: list[dict] = []
_orbs: tuple | None = None
_model: value_model.Model | None = None


def _load() -> None:
    global _rows, _orbs
    _rows, _orbs = saved(None), orb_prices()


def _one(n: int) -> dict:
    """One saved listing priced from all the others, and again with everything like it hidden."""
    global _model
    if _model is None:
        _load()
        _model = value_model.Model(_rows)
    item, line = _rows[n], main_line(_rows[n])
    price, unsure = _model.blind(n)
    hidden = _model.without({m for m, o in enumerate(_rows) if m == n or alike(item, o, line)})
    others = [o for o in _rows if o is not item]
    near = sorted(({**o, "distance": price_match.distance(line_worth(), item["pool"], item["features"], o["features"])} for o in others if o["pool"] == item["pool"]),
                  key=lambda o: o["distance"])[:5]
    by = hidden.by_damage(item)
    matches = from_matches(item, others)
    return {"row": n, "ask": item["div"], "line": line, "all": combined({"similar": {"estimate": price}, "matches": matches})[0], "similar": price, "unsure": unsure, "hidden": hidden.estimate(item), "lookalikes": price_match.estimate(near),
            "damage": by and by[0], "cost": from_cost(item, _orbs)["estimate"], "matches": matches["estimate"]}


def test(least: float, every: int) -> list[dict]:
    _load()
    ids = [n for n, i in enumerate(_rows) if i["div"] >= least and main_line(i)]
    ids.sort(key=lambda n: (_rows[n]["pool"], _rows[n]["div"]))
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1), initializer=metrics.worker) as pool:
        return list(pool.map(_one, ids[every // 2::every], chunksize=8))


def _sale(n: int) -> dict | None:
    """The owner's n-th sale priced from everything but the item itself, once with its matches and once without."""
    global _model
    if _model is None:
        _load()
        _model = value_model.Model(_rows)
    r = _sales()[n]
    item = as_sold(r)
    line, own = main_line(item), {m for m, o in enumerate(_rows) if sales.twin(r, o)}
    model = _model.without(own)
    found = {"similar": {"estimate": model.estimate(item)}, "matches": from_matches(item, [o for m, o in enumerate(_rows) if m not in own])}
    return {"ask": r["div"], "name": r["name"], "kind": r["pool"], "shown": combined(found)[0], "similar": model.estimate(item), "unsure": model.spread(item),
            "all": _model.without(own | {m for m, o in enumerate(_rows) if line and alike(item, o, line)}).estimate(item)}


@lru_cache(None)
def _sales() -> list[dict]:
    return [r for r in sales.rated() if (r["div"] or 0) >= 1 and not r["pool"].startswith(("tablet", "jewels"))]


LEVELS = (("low", 0, 5), ("middle", 5, 50), ("good", 50, 600), ("top", 600, math.inf))   # what an item of a kind asks, in divines


def unseen(folder: Path, half: str, learn: bool = False) -> list[dict]:
    """Every listing in the files of a folder, priced by what the saved ones say. They must not be saved in this copy. half: "a", "b" or "" for all, by listing id.
    learn: price half b after learning from half a as well, as if that had been saved: what reading such listings brings."""
    others, model = learned()
    if not model:
        raise SystemExit("too few saved listings to price anything")
    book, known, out, more = prices.Book(), {o["id"] for o in others}, {}, []
    todo = []
    for file in sorted(folder.glob("*.tsv")):
        rows = [r for ln in file.read_text(encoding="utf-8").splitlines() if ln.startswith("listed\t") for r in [dict(zip(listings.COLUMNS, ln.split("\t")))]]
        for r in rows:
            pool, own = listings.bases().get(r["base"], ""), r["mods"].split(" | ")
            if r["id"] in known or not pool or is_unique(own) or half and not learn and in_a(r) != (half == "a"):
                continue
            size, unit = r["price"].split(maxsplit=1)
            ask = float(size) * (1 if unit == "divine" else book.price(listings.CURRENCY.get(unit, unit).lower()))
            seen = listings.comparable({**r, "mods": r["mods"]})
            item = prepared(r["base"], own, seen["features"], seen["corrupted"])
            if learn and in_a(r):
                more.append(item | {"div": ask, "id": r["id"], "time": prices.when(r["time"]), "mods": r["mods"], "aged": False})
            else:
                todo.append((r, item, ask))
    if more:
        others = [*others, *more]
        model = value_model.Model(others)
    for r, item, ask in todo:
        got = combined({"similar": {"estimate": model.estimate(item)}, "matches": from_matches(item, others)})
        top = top_of_kind(item, others)
        got = (got[0] * (top["times"] if top else 1), got[1])
        much, lines = value_model.standing(item, line_worth())
        out[r["id"]] = {"id": r["id"], "pool": item["pool"], "base": r["base"], "ask": ask, "said": got[0], "unsure": model.spread(item), "best": bool(top), "standing": round(much, 2),
                        "beside": round(lines, 2), "share": value_model.total_share(item), "sanctified": bool(listings.stats_of(r).get("sanctified")), "mods": r["mods"]}
    return list(out.values())


def in_a(r: dict) -> bool:
    return int(hashlib.sha256(r["id"].encode()).hexdigest()[:8], 16) % 2 == 0


def cmd_unseen(a) -> None:
    rows = unseen(Path(a.unseen), a.half, a.learn)
    print(f"{len(rows)} listings this copy has not saved. Off: how many times above or below the ask, in the middle. Said: our price as a share of the ask. "
          "Far below: a price under a quarter of the ask\n\n| Kind | Level | Listings | Off | Said | Far below | Nothing as good saved |\n|---|---|---|---|---|---|---|")
    by: dict = {}
    for r in rows:
        level = next(name for name, low, high in LEVELS if low <= r["ask"] < high)
        for kind in (r["pool"], "all"):
            by.setdefault((kind == "all", kind, [x[0] for x in LEVELS].index(level)), []).append(r)
    for (_, kind, n), some in sorted(by.items()):
        off = f"{price_match.missed_by([(r['said'], r['ask']) for r in some])} | {statistics.median(r['said'] / r['ask'] for r in some):.0%}"
        print(f"| {kind} | {LEVELS[n][0]} | {len(some)} | {off} | {sum(r['said'] < r['ask'] / 4 for r in some)} | {sum(r['best'] for r in some)} |")
    if a.out:
        Path(a.out).write_text(json.dumps(rows), encoding="utf-8")


def cmd_test(a) -> None:
    if a.unseen:
        cmd_unseen(a)
        return
    if a.sales:
        with ProcessPoolExecutor(min(4, os.cpu_count() or 1), initializer=metrics.worker) as pool:
            rows = list(pool.map(_sale, range(len(_sales()))))
        for name, k in (("with everything like it hidden", "all"), ("with its matches shown", "shown")):
            pairs = [(r[k], r["ask"]) for r in rows if r[k]]
            sure = [(r[k], r["ask"]) for r in rows if r["unsure"] <= MISS[1][0]]
            print(f"{len(pairs)} of the owner's gear sales at 1 div or more, {name}: off by {price_match.missed_by(pairs)}, "
                  f"in the middle {statistics.median(g / d for g, d in pairs):.0%} of what it sold for" if pairs else f"no gear sales, {name}")
            for some, which in ((pairs, "all"), (sure, "with listings like them saved")):
                if len(some) > 5:
                    fair = [(g * statistics.median(d / g for m, (g, d) in enumerate(some) if m != n), d) for n, (g, d) in enumerate(some)]
                    print(f"  brought down to what the other sales fetched, {which} ({len(some)}): off by {price_match.missed_by(fair)}")
        if a.out:
            Path(a.out).write_text(json.dumps(rows), encoding="utf-8")
        return
    rows = test(a.least, a.every)
    if a.out:
        Path(a.out).write_text(json.dumps(rows), encoding="utf-8")

    def off(some: list[dict], k: str = "all") -> str:
        pairs = [(r[k], r["ask"]) for r in some if r[k]]
        return f"off by {price_match.missed_by(pairs)} ({len(pairs)})" if pairs else "none"
    print(f"{len(rows)} saved listings asking {a.least:g} div or more, each priced from all the others. Against their asks, not sales:")
    print(f"  the estimate: {off(rows)}")
    low = 0.0
    for high, half, most, name in MISS:
        print(f"  {name}, said to be off by {half}x and {most}x: {off([r for r in rows if low < r['unsure'] <= high])}")
        low = high
    for low, high in ((1, 20), (20, 100), (100, math.inf)):
        if some := [r for r in rows if low <= r["ask"] < high]:
            print(f"  asking {low} to {high:g}: {off(some)}, in the middle {statistics.median(r['all'] / r['ask'] for r in some):.0%} of the ask")
    with_ = [r for r in rows if r["matches"]]
    print(f"  with true matches saved: {off(with_)}; the matches alone {off(with_, 'matches')}; with them hidden {off(with_, 'hidden')}")
    print("Everything like it hidden:")
    for k, name in (("hidden", "the estimate"), ("damage", "equal damage"), ("cost", "cost to make"), ("lookalikes", "the five nearest look-alikes, not hidden")):
        print(f"  {name}: {off(rows, k)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("item", help="a file with the copied item, - for stdin, or test or learn")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--set", action="append", default=[], metavar="FACTOR=DIV")
    ap.add_argument("--why", action="append", default=[], metavar="REASON")
    ap.add_argument("--max-age", type=float, help="hours; older listings are left out")
    ap.add_argument("--hide-matches", action="store_true")
    ap.add_argument("--least", type=float, default=1, help="test: only listings asking this much")
    ap.add_argument("--every", type=int, default=8, help="test: one listing in this many")
    ap.add_argument("--sales", action="store_true", help="test: against what the owner's items sold for, instead of asks")
    ap.add_argument("--unseen", metavar="FOLDER", help="test: price the listings in this folder's .tsv files, which must not be saved here, and compare by kind and level")
    ap.add_argument("--half", choices=("a", "b"), default="", help="test --unseen: only this half of them, to look for faults in one and judge by the other")
    ap.add_argument("--learn", action="store_true", help="test --unseen: learn from half a as well, then price half b. About ten minutes")
    ap.add_argument("--out", help="test: write each listing's result to this file")
    a = ap.parse_args()
    if a.item == "learn":
        cmd_learn()
        return 0
    if a.item == "test":
        cmd_test(a)
        return 0
    text = sys.stdin.read() if a.item == "-" else Path(a.item).read_text(encoding="utf-8-sig")
    if said := not_a_rare(text):
        print(said)
        return 0
    item, notes = listings.read_item(text)
    if not listings.rolls(item["mods"]):
        sys.exit("no mods on this item to value")
    try:
        v = value(item, price_match.features(listings.own_mods(item["mods"]), listings.shown_stats(text)), a.max_age, a.set, a.why, a.hide_matches)
    except ValueError as e:
        sys.exit(str(e))
    if not a.hide_matches:
        record(v)
    if a.json:
        print(json.dumps(v | {"notes": notes, "decide": DECIDE if v["missing"] else None}, ensure_ascii=False, indent=1))
    else:
        for n in notes:
            print(f"note: {n}")
        if (v.get("price") or {}).get("low") and v["price"].get("high"):
            metrics.quality(high_over_low=round(v["price"]["high"] / v["price"]["low"], 2))
        metrics.quality(factors_missing=len(v["missing"]))
        show(v)
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
