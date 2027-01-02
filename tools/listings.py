#!/usr/bin/env python3
"""Rare gear prices from saved trade listings, so the trade site is only asked what we don't already know.

  python tools/listings.py find "Ancestral Tiara" --mod "Energy Shield:90" --mod "Rarity" [--stat es:450] [--stat dps:600] [--sanctified yes|no]
        saved listings that match, with their price range. ALWAYS run this before planning a search. Damage and defences count and show
        at 20% quality, as the trade site's filters count them; dps is pdps and edps together
  python tools/listings.py value --item item.txt [--must "Level of all Projectile"]
  python tools/listings.py value "Ancestral Tiara" --mod "+90 to maximum Energy Shield" --mod "18% increased Rarity of Items found"
        what an item asks, from saved listings with the same mods and rolls, and how far to trust that. item.txt is the
        text the game copies with Ctrl+C or Ctrl+Alt+C ("-" reads stdin). No valuation is given when too few listings match
        A second estimate comes from the nearest listings that share the item's key lines. If no saved listing has them, it says so
        and writes the one search that would answer it (--spec <file>, for plan). Never price such an item from the others
  python tools/listings.py backtest
        how far off that estimate is: prices every saved listing from the others and compares it with its own ask
  python tools/listings.py trends ["Ancestral Tiara"] [--mod ...]
        what repeated looks saw: repriced listings, listings that disappeared, and an estimate of the market's movement
  python tools/listings.py turnover [<search id, or part of it>]
        how many of the cheapest listings of a search were gone when the same search ran again, from the saved looks. Gone, not sold
  python tools/listings.py seen item.txt "14 divine" [--at 2026-12-28T10:00Z]
        save an item somebody read or copied off the trade page, with what it asks. item.txt is its text as the game copies it
  python tools/listings.py plan specs.json --out queries.json
        drops searches that saved listings already answer and prices the rest in requests. Each is one visit to the trade page, booked with the trade service
  python tools/listings.py budget
        requests used, booked and free in the last 6 hours, and every stop (same as `python tools/trade_service.py status`)
  python tools/listings.py add dump.tsv --source R-0600
        save what `python tools/trade_service.py result` wrote to <day>/listings.tsv among the saved prices (data/prices, or your private folder); nothing is ever overwritten, rows already
        saved are skipped, and a row that contradicts a saved one stops the whole file

One request reads 10 full listings, so the cheap way to learn a slot is one broad search of the newest listings, split by
mod here, not one search per mod combination. "Gone" listings were not on the site at a later look. They may have been
sold, taken down, moved or relisted: nothing here can tell, so never report one as sold. How to run the searches: data/trade/README.md. Format: data/prices/README.md.

A spec: {"id": "helmet", "decides": "which Tiara to craft", "item": "Ancestral Tiara", "category": "", "rarity": "rare",
"mods": [], "any": [], "any_min": 1, "filters": ["es=400:"], "min_div": 3, "max_div": 60, "take": 40}. "take" is a
multiple of 10. "sort" is "newest" (default: a fair sample of every price) or "cheapest" (one exact item's lowest asks).
Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import sys
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import mods
import paths
import price_match
import prices
import toolkit
import trade_link
import trade_service
import trade_store
from price_match import bases

COLUMNS = ["state", "time", "search", "id", "price", "listed", "base", "ilvl", "stats", "mods", "league", "source"]
STATES = {"listed", "gone", "still"}
CURRENCY = {"chaos": "currency/Chaos Orb", "exalted": "currency/Exalted Orb", "mirror": "currency/Mirror of Kalandra"}
LIMITS = ("floor", "cap", "cheapest", "slice")  # stats that describe the search, not the item; slice: how many it found, when only the cheapest were read
PAGE = 50     # listings a trade page shows, however many it found
STUCK = 15    # browsed listings in a row at one price: they stand at the search's lowest price
ADDED = {"I": "implicit", "E": "enchant", "R": "rune"}  # mods that aren't rolled on the item
MARKS = {"fractured": "F", "desecrated": "D", "crafted": "C", **{v: k for k, v in ADDED.items()}}
RUN = 10  # listings needed on each side before two runs of one search are compared
FRESH = 12  # hours, as in tools/prices.py
ENOUGH = 15  # fresh saved listings that make a new search unnecessary


def now() -> datetime:
    return datetime.now(timezone.utc)


def rows_of(path: Path, columns: list[str]) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
        if reader.fieldnames != columns:
            sys.exit(f"{path}: columns must be {', '.join(columns)}")
        return list(reader)


def append(path: Path, columns: list[str], rows: list[dict]) -> None:
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as fh:
        if new:
            fh.write("\t".join(columns) + "\n")
        for r in rows:
            fh.write("\t".join(str(r.get(c, "")) for c in columns) + "\n")


def problems(row: dict) -> list[str]:
    out = []
    if row["state"] not in STATES:
        out.append(f"state {row['state']!r} is not one of {', '.join(sorted(STATES))}")
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\dZ", row["time"] or ""):
        out.append(f"time {row['time']!r} is not like 2026-12-22T16:42Z")
    if not (row["id"] and row["search"] and row["league"] and row["source"]):
        out.append("search, id, league and source can't be blank")
    if row["state"] == "listed" and not row["base"]:
        out.append("a listing needs its base")
    if len(row["id"]) < 20:
        out.append(f"id {row['id']!r} is cut short: the full listing id is what tells listings apart")
    if row["price"] and not re.fullmatch(r"\d+(\.\d+)? [a-z][a-z-]*", row["price"]):
        out.append(f"price {row['price']!r} is not like '5 divine'")
    if row["listed"] and not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\dZ", row["listed"]):
        out.append(f"listed {row['listed']!r} is not like 2026-12-22T16:42Z")
    if not all(re.fullmatch(r"[a-z]+=\d+(\.\d+)?", x) for x in row["stats"].split()):
        out.append(f"stats {row['stats']!r} are not like 'es=450 sockets=2'")
    return out


def saved_rows() -> list[dict]:
    """Every look at every listing, from the database (tools/records.py)."""
    found = sorted(prices.saved("listings").items())
    for path, rows in found:
        if rows and list(rows[0]) != COLUMNS:
            sys.exit(f"{path}: columns must be {', '.join(COLUMNS)}")
    return [r for _, rows in found for r in mark_cut(rows)]


def mark_cut(rows: list[dict]) -> list[dict]:
    """Browsed listings with what their search left out. The add-on doesn't save the search, so this reads it off the prices, which rise
    from page top to bottom: 15 in a row at one price stand at the search's lowest price ("floor"), and a rise of exactly the page's 50
    was cut off there ("slice"). Repeats of listings saved before are missing from a rise, so an unmarked one can still be cut off."""
    out = [dict(r) for r in rows]
    looks = [r for r in out if r["state"] == "listed" and r["source"] == "browsed" and r["price"]]
    size = lambda r: float(r["price"].split()[0])
    unit = lambda r: r["price"].split()[1]

    def runs(joined) -> list[list[dict]]:
        found = []
        for r in looks:
            if found and joined(found[-1][-1], r):
                found[-1].append(r)
            else:
                found.append([r])
        return found

    for run in runs(lambda a, b: a["price"] == b["price"]):
        if len(run) >= STUCK and unit(run[0]) == "divine":
            for r in run:
                r["stats"] += f" floor={size(r):g}"
    # Chaos and divine prices mix, so a change between them doesn't end a rise; from mirrors down to anything else does, and so does the
    # start of a stretch at a lowest price.
    stuck = lambda r: "floor=" in r["stats"]
    for run in runs(lambda a, b: stuck(a) >= stuck(b) and (size(b) >= size(a) if unit(a) == unit(b) else unit(a) != "mirror")):
        if len(run) == PAGE:
            for r in run:
                r["stats"] += f" slice={PAGE}"
    return out


def stats_of(row: dict) -> dict[str, float]:
    return {k: float(v) for k, _, v in (s.partition("=") for s in row["stats"].split())}


def clash(a: dict, b: dict) -> str:
    """What two rows for one listing at one minute disagree on; blank if they say the same."""
    if (a["state"] == "gone") != (b["state"] == "gone"):
        return "state"
    same = lambda r, k: {s: v for s, v in stats_of(r).items() if s not in LIMITS} if k == "stats" else r[k]
    for k in ("price", "listed", "base", "ilvl", "stats", "mods"):
        # A recheck leaves the item's columns blank when nothing changed.
        if same(a, k) != same(b, k) and (k in ("price", "listed") or (a["base"] and b["base"])):
            return k
    return ""


def unmarked(mods_: str) -> list[str]:
    """The item's own modifiers whatever their marks. Browsed listings saved before 2026-12-27 01:40Z lack F:, D: and C:, and a search on one
    base saves a magic item without the names of its modifiers: neither makes it another item."""
    return sorted(own_mods(mods_.split(" | ")))


@lru_cache(None)
def plain_base(name: str) -> str:
    """The base in a magic item's name. A page the owner looked at names it "Electrocuting Dreaming Quarterstaff of Battle", and all 502 of those were left out of every price and start (2026-12-31)."""
    if name in bases() or "," in name:   # a unique or rare: "Its Name, Its Base"
        return name
    return max((b for b in bases() if b in name and re.search(rf"(?<!\S){re.escape(b)}(?!\S)", name)), key=len, default=name)


def history() -> list[dict]:
    """Every listing in this league with all its looks, oldest first. Only the listing id makes two looks one listing:
    items that merely look the same stay separate (see alike).

    A look: time, state, price as listed, div at that moment's rates (None without a price or a rate), search, item.
    "item" counts up when the item itself changed, so a price change can be told from a new item under an old id.
    Listings marked as your own (tools/prices.py own) are left out: what you ask is no evidence of what others pay.
    """
    book, rates, items, mine = prices.Book(), {}, {}, prices.own_ids()
    rows = [(prices.when(r["time"]), r) for r in saved_rows() if r["league"] == prices.LEAGUE and r["id"] not in mine]
    for t, r in sorted(rows, key=lambda x: x[0]):
        i = items.setdefault(r["id"], {"id": r["id"], "looks": [], "version": 0})
        if r["base"]:
            now_is = {**{k: r[k] for k in ("ilvl", "stats", "mods")}, "base": plain_base(r["base"])}
            i["version"] += bool(i.get("base")) and (
                i["base"] not in r["base"] and r["base"] not in i["base"] or i["ilvl"] != r["ilvl"] or unmarked(i["mods"]) != unmarked(r["mods"]))
            i.update(now_is)
        amount, _, currency = r["price"].partition(" ")
        if currency in CURRENCY and (currency, t) not in rates:
            rates[currency, t] = book.rate_at(CURRENCY[currency], t)
        rate = 1.0 if currency == "divine" else rates.get((currency, t))
        i["looks"].append({"time": t, "state": r["state"], "price": r["price"], "listed": r["listed"], "search": r["search"],
                           "limits": {k: v for k, v in stats_of(r).items() if k in LIMITS} if r["base"] else None,
                           "div": float(amount) * rate or None if rate else None, "item": i["version"]})
    return [i for i in items.values() if i.get("base")]  # a recheck without its first look says nothing about the item


def saved(max_age: float | None) -> list[dict]:
    """One entry per listing: its newest price, when that was seen, and whether it was gone at the last look."""
    out = []
    for i in history():
        up = [o for o in i["looks"] if o["state"] != "gone"]
        last = i["looks"][-1]
        out.append({**i, "time": up[-1]["time"], "price": up[-1]["price"], "div": up[-1]["div"],
                    "search": up[-1]["search"], "searches": {o["search"] for o in up},
                    "gone": last["time"] if last["state"] == "gone" else None,
                    "checked": last["time"] if len(i["looks"]) > 1 else None})
    return [i for i in out if max_age is None or now() - i["time"] <= timedelta(hours=max_age)]


def split_mod(mod: str) -> tuple[str, str, str]:
    """(mark, text, tier) of one saved mod: 'F:+45 to maximum Life {P1}' gives F, +45 to maximum Life, P1."""
    mark, text, tier = re.fullmatch(r"(?:([A-Z]):)?(.*?)(?: \{([^}]*)\})?", mod).groups()
    return mark or "", text, tier or ""


def best_roll(item: dict, text: str) -> float | None:
    """The highest first number among the item's own mods holding this text; 0 for a mod without a number."""
    own = [m for mark, m, _ in map(split_mod, item["mods"].split(" | ")) if mark not in ADDED]
    hits = [m for m in own if text.lower() in m.lower()]
    return max((float((re.findall(r"\d+(?:\.\d+)?", m) or [0])[0]) for m in hits), default=None)


def at_20(stats: dict[str, float]) -> dict[str, float]:
    """A listing's numbers as the trade site's filters count them: at 20% quality, and "dps" for all its damage per second."""
    up = (100 + price_match.BASE_QUALITY) / (100 + min(stats.get("quality", 0), price_match.BASE_QUALITY))
    out = {k: round(v * up) if k in ("pdps", *price_match.DEFENCES) else v for k, v in stats.items()}
    return out | ({"dps": out.get("pdps", 0) + out.get("edps", 0)} if "pdps" in out or "edps" in out else {})


def in_the_book(text: str) -> list[str]:
    """What the saved poe.ninja prices say of a unique or lineage support with this name: it can have a price without one saved listing."""
    book = prices.Book()
    return [f"The price book has {r['key'].partition('/')[2]}: {book.price(k):.3g} div, the cheapest copy at any roll" + (f", {int(r['listed']):,} for sale" if str(r["listed"]).isdigit() else "") + f" ({r['status']}, {r['time']:%Y-%m-%d})"
            for k, r in book.rows.items() if text and re.match("unique-|lineage-", k) and text.lower() in k.partition("/")[2]][:5]


def cmd_find(a) -> None:
    out, flags = [], {"yes": True, "no": False}
    for i in saved(a.max_age):
        if a.text.lower() not in f"{i['base']} {i['search']}".lower():
            continue
        stats = i["at_20"] = at_20(stats_of(i))
        good = a.sanctified is None or bool(stats.get("sanctified")) == flags[a.sanctified]
        for spec in a.mod:
            text, _, least = spec.partition(":")
            roll = best_roll(i, text)
            good &= roll is not None and roll >= float(least or 0)
        for spec in a.stat:
            key, _, least = spec.partition(":")
            good &= float(stats.get(key, 0)) >= float(least)
        if good and i["div"] is not None:
            out.append(i)
    if not prices.Book().rows:
        print(f"WARNING: {prices.Book().empty()}, so only prices in divines can be read: run python tools/prices_refresh.py", file=sys.stderr)
    if not out:
        print("no saved listing matches: loosen it, or plan a search")
        for line in in_the_book(a.text):
            print(line)
        return
    out.sort(key=lambda i: i["div"])
    for i in out[: a.show]:
        state = "gone" if i["gone"] else "still up" if i["checked"] else "not rechecked"
        print(f"{i['div']:7.2f} div  {state:13}  {i['base']} ilvl {i['ilvl']}  {' '.join(f'{k}={v:g}' for k, v in i['at_20'].items() if k != 'quality')}  {i['mods']}")
    asks = [i["div"] for i in out]
    checked, gone = [i for i in out if i["checked"]], [i["div"] for i in out if i["gone"]]
    oldest, newest = min(i["time"] for i in out), max(i["time"] for i in out)
    print(f"\n{len(out)} listings: lowest {asks[0]:.2f}, middle {statistics.median(asks):.2f}, highest {asks[-1]:.2f} div")
    if checked:
        print(f"{len(gone)} of {len(checked)} rechecked were gone (sold or not is unknown)"
              + (f", middle ask {statistics.median(gone):.2f} div" if gone else ""))
    print(f"taken {oldest:%Y-%m-%d %H:%M} to {newest:%Y-%m-%d %H:%M} UTC, newest {prices.age(newest, now())}")
    if len(out) < 5:
        print("WARNING: under 5 listings, so treat this as a hint, not a price")
    if now() - newest > timedelta(hours=FRESH):
        print("WARNING: old. Search again only if a purchase or a listing depends on it")


def rolls(texts: list[str]) -> dict[str, list[float]]:
    """{mod shape: its numbers} of an item's own mods. Lines of the same shape add up, as they do in game."""
    out: dict[str, list[float]] = {}
    for mod in texts:
        mark, text, _ = split_mod(mod)
        if mark in ADDED:
            continue
        for line in text.split(" / "):
            nums = [float(x) for x in re.findall(r"(?<![\d.])-?\d+(?:\.\d+)?", line)]
            shape = mods.shape(line)
            if re.search(r"\badds # to #", shape):  # one roll for pricing: the average, as the trade site searches it
                nums = [sum(nums) / 2]
            old = out.get(shape)
            out[shape] = [a + b for a, b in zip(old, nums)] if old else nums
    return out


@lru_cache(None)
def known_shapes() -> frozenset[str]:
    """Every line of the trade site's mod list, without its numbers."""
    return frozenset(mods.shape(line.replace(" (Local)", "")) for r in trade_link.read_tsv("stats.tsv") for line in r["text"].split("\\n"))


def read_item(text: str) -> tuple[dict, list[str]]:
    """An item copied in game as {base, mods, corrupted}, and notes on lines the trade site's mod list doesn't have.

    A line that reads like a mod is kept, so it has to match: a missing mod must never make a match look stronger."""
    known = known_shapes()
    parts = [[ln.strip() for ln in p.splitlines() if ln.strip()] for p in re.split(r"^-{4,}\s*$", text, flags=re.M)]
    names = [ln for ln in parts[0] if ":" not in ln]
    base = max((b for b in bases() if any(b in n and re.search(rf"\b{re.escape(b)}\b", n) for n in names)), key=len, default="")
    if not base:
        sys.exit(f"no known base in the item's first lines: {' / '.join(names) or 'empty'}")
    item = {"base": base, "mods": [], "corrupted": False, "sanctified": False}
    notes, kind, inside = [], "", False
    for line in (ln for p in parts[1:] for ln in [("rune",) if any(x.startswith("Bonded:") for x in p) else (), *p]):
        if isinstance(line, tuple):   # a new part. Only runes have a "Bonded:" line, so the untagged lines beside it are the runes' too, not the item's own
            kind, inside = "".join(line), False
        elif line == "Corrupted":
            item["corrupted"] = True
        elif line == "Sanctified":
            item["sanctified"] = True
        elif line.startswith("{"):  # Ctrl+Alt+C puts the kind and tier of a mod on its own line above it
            kind, inside = next((k for k in MARKS if k in line.split('"')[0].lower()), ""), True
        elif not line.startswith("("):  # reminder text
            line = line.removesuffix(" \u2014 Unscalable Value")
            tag = re.search(r"\s*\((" + "|".join(MARKS) + r")\)$", line)
            plain = re.sub(r"(?<=\d)\(-?[\d.]+--?[\d.]+\)", "", line[: tag.start()] if tag else line)
            if mods.shape(plain) in known or tag or inside or (re.search(r"\d", line) and ":" not in line):
                mark = MARKS.get(tag[1] if tag else kind, "")
                item["mods"].append(f"{mark}:{plain}" if mark else plain)
                if mods.shape(plain) not in known:
                    notes.append(f"kept as a mod, but not in the trade site's list: {line}")
            elif ":" not in line:
                notes.append(f"left out, as it doesn't read like a mod: {line}")
    return item, notes


def shown_stats(text: str) -> dict[str, float]:
    """Quality, damage per second and defences as the copied item shows them, under the names saved listings use. Worked out from its mods when it shows none."""
    def number(name: str) -> float:
        got = re.search(rf"^{name}: \+?([\d.,]+)", text, re.M)
        return float(got[1].replace(",", "")) if got else 0.0

    def hit(kinds: str) -> float:
        lines = re.findall(rf"^(?:{kinds}) Damage: (.+)$", text, re.M)
        return sum((float(a) + float(b)) / 2 for ln in lines for a, b in re.findall(r"(\d+)-(\d+)", ln.replace(",", "")))

    speed = number("Attacks per Second")
    out = {"quality": number("Quality"), "pdps": speed * hit("Physical"), "edps": speed * hit("Fire|Cold|Lightning|Elemental"),
           "es": number("Energy Shield"), "ar": number("Armour"), "ev": number("Evasion Rating")}
    if not any(v for k, v in out.items() if k != "quality"):   # typed in or cut short: gloves without their defence line were priced at 291 divines instead of about 50
        import value_model
        item, _ = read_item(text)
        runes = [text for mark, text, _ in map(split_mod, item["mods"]) if mark == "R" and not text.startswith("Bonded:")]   # saved listings show their damage with runes
        out |= value_model.unshown(item["base"], own_mods(item["mods"]) + runes)
    return {k: v for k, v in out.items() if v}


def corruption_seen(row: dict) -> dict:
    """The row, marked corrupted when its mods prove it: only corruption puts an enchantment on an item, other than a passive allocated on an amulet
    (all 165 such listings the add-on saved say corrupted, none says not). The reader of the trade page missed that word on some until 2026-12-31."""
    proof = any(mark == "E" and not text.startswith("Allocates ") for mark, text, _ in map(split_mod, row["mods"].split(" | ")))
    return {**row, "stats": re.sub(r"\bcorrupted=0\b", "corrupted=1", row["stats"])} if proof else row


LOCKED = {"F": "{fractured}", "D": "{desecrated}", "C": "{crafted}", "E": "{enchant}"}


def as_typed(ident: str) -> str:
    """A saved rare as Path of Building takes it, with its fractured, desecrated and crafted lines marked, so that a search offers only what can still be done to it.
    ident: its id or the start of it. Its sockets are empty: a listing shows what its runes give and not their names."""
    found = {r["id"]: r for r in sorted(saved_rows(), key=lambda r: r["time"]) if ident and r["id"].startswith(ident) and r["state"] != "gone"}
    if len(found) != 1:
        raise LookupError(f"{len(found)} saved listings have an id that starts with {ident!r}" + ("" if found else ": python tools/listings.py find lists those saved"))
    r = next(iter(found.values()))
    if r["base"] not in bases():
        raise LookupError(f"{r['base']} isn't a rare's base: name a unique by its name")
    return typed(r)


def typed(r: dict) -> str:
    """A row or an entry of saved() as Path of Building takes it: as_typed without looking it up."""
    size, lines = stats_of(r), [split_mod(m)[:2] for m in r["mods"].split(" | ") if m]
    top, own = [(k, t) for k, t in lines if k in ("I", "E")], [(k, t) for k, t in lines if k not in ("I", "E", "R")]
    sockets = int(size.get("sockets", 0))
    return "\n".join(["Rarity: RARE", f"Listed {r['id'][:8]}", r["base"], f"Item Level: {r['ilvl']}", *([f"Quality: {size['quality']:g}"] if size.get("quality") else []),
                      *(["Sockets: " + " ".join("S" * sockets), *["Rune: None"] * sockets] if sockets else []), f"Implicits: {len(top)}",
                      *(LOCKED.get(k, "") + part for k, t in top + own for part in t.split(" / ")), *(["Corrupted"] if size.get("corrupted") else [])])


def own_mods(mods_: list[str]) -> list[str]:
    return [text for mark, text, _ in map(split_mod, mods_) if mark not in ADDED]


def comparable(i: dict) -> dict:
    """A saved listing as price_match compares it."""
    stats = stats_of(i)
    return {**i, "corrupted": bool(stats.get("corrupted")), "features": price_match.features(own_mods(i["mods"].split(" | ")), stats)}


def looks_like(i: dict) -> tuple:
    """What the item is, whatever its listing id, runes and tier labels. Equal for two items that can't be told apart,
    which is not proof that they are one item."""
    own = sorted(f"{mark}:{text}" for mark, text, _ in map(split_mod, i["mods"].split(" | ")) if mark != "R")
    return i["base"], i["ilvl"], stats_of(i).get("corrupted"), tuple(own)


def maybe_relisted(a: dict, b: dict) -> bool:
    """Two listing ids with the same-looking item that were never seen up at the same time, so b may be a relisted or the
    other way round. Listings up at once are certainly two listings."""
    span = lambda i: [f([o["time"] for o in i["looks"] if o["state"] != "gone"]) for f in (min, max)]
    (a0, a1), (b0, b1) = span(a), span(b)
    return a["id"] != b["id"] and looks_like(a) == looks_like(b) and (a1 < b0 or b1 < a0)


def search_for(item: dict, known) -> dict:
    """The spec of the search for an item's true matches: its base, its key lines and four fifths of its damage or defence. known: item_value.line_worth()"""
    f = item["features"]
    pool = bases().get(item["base"], "")
    line = lambda m: next(iter(k for k in price_match.features([m], {}) if k in f), mods.shape(m))  # noqa: E731
    keys = sorted((m for m in own_mods(item["mods"]) if known.key(pool, line(m))), key=lambda m: -known.weight(pool, line(m)))
    levels = [m for m in keys if price_match.LEVELS.search(m.lower())]
    least = lambda m: f"{m} :: {float(re.findall(r'[0-9.]+', m)[0]) * (1 if m in levels else 0.8):g}:"
    return {"id": "true-matches", "decides": "the list price of one item", "item": item["base"], "category": "", "rarity": "rare",
            "mods": [least(m) for m in (levels or keys)[:2]], "any": [], "any_min": 1,
            "filters": [f"{k}={0.8 * f[k]:.0f}:" for k in ("dps", *price_match.DEFENCES) if k in f][:1], "sort": "cheapest", "take": 20}


def trail(i: dict) -> list[dict]:
    """The listing's looks with a price, leaving out repeats of the same price on the same item."""
    out = []
    for o in i["looks"]:
        if o["state"] != "gone" and o["price"] and (not out or (o["price"], o["item"]) != (out[-1]["price"], out[-1]["item"])):
            out.append(o)
    return out


def change(a: dict, b: dict) -> float | None:
    """Relative change between two asks: exact within one currency, else at each moment's rates."""
    (x, _, cx), (y, _, cy) = a["price"].partition(" "), b["price"].partition(" ")
    if cx == cy:
        return float(y) / float(x) - 1 if float(x) else None
    return b["div"] / a["div"] - 1 if a["div"] and b["div"] else None


def movements(items: list[dict]) -> list[dict]:
    """First against last run of each search, by median ask. Only runs with the same price limits can be compared."""
    runs: dict[str, dict[datetime, dict]] = {}
    for i in items:
        for o in i["looks"]:
            if o["state"] == "listed" and o["search"] != "browsed" and o["div"] is not None:  # browsing is no search that ran twice
                run = runs.setdefault(o["search"], {}).setdefault(o["time"], {"limits": o["limits"], "asks": {}})
                run["asks"][i["id"]] = o["div"]
    out = []
    for search, by_time in sorted(runs.items()):
        if len(by_time) < 2:
            continue
        (t0, old), (t1, new) = min(by_time.items(), key=lambda x: x[0]), max(by_time.items(), key=lambda x: x[0])
        a, b = list(old["asks"].values()), list(new["asks"].values())
        row = {"search": search, "from": t0, "to": t1, "n": (len(a), len(b)), "change": None, "why": ""}
        if old["limits"] != new["limits"]:
            row["why"] = "the two runs had different price limits"
        elif min(row["n"]) < RUN:
            row["why"] = f"{len(a)} and {len(b)} listings; {RUN} each are needed"
        else:
            (la, ma, ha), (lb, mb, hb) = (statistics.quantiles(x, n=4, method="inclusive") for x in (a, b))
            row.update(medians=(ma, mb), change=mb / ma - 1)
            if la <= mb <= ha and lb <= ma <= hb:
                row["why"] = "within the normal spread of asks, so no clear movement"
        out.append(row)
    return out


def cmd_trends(a) -> None:
    items = [i for i in history() if a.text.lower() in f"{i['base']} {' '.join(o['search'] for o in i['looks'])}".lower()]
    for spec in a.mod:
        text, _, least = spec.partition(":")
        items = [i for i in items if (roll := best_roll(i, text)) is not None and roll >= float(least or 0)]
    again = [i for i in items if len({o["time"] for o in i["looks"]}) > 1]
    print(f"{len(items)} listings saved, {len(again)} seen more than once")
    if not items:
        return

    print("\nOBSERVED PRICE CHANGES: the same listing with a new asking price")
    moved = []
    for i in again:
        steps = trail(i)
        for x, y in zip(steps, steps[1:]):
            if x["item"] == y["item"] and x["price"] != y["price"]:
                moved.append((y["time"], x, y, i))
    for _, x, y, i in sorted(moved, key=lambda m: m[0], reverse=True)[: a.show]:
        c = change(x, y)
        converted = ", converted" if x["price"].split()[1] != y["price"].split()[1] else ""
        print(f"  {x['price']} to {y['price']} ({'change unknown' if c is None else f'{c:+.0%}{converted}'}), "
              f"{x['time']:%d %b %H:%M} to {y['time']:%d %b %H:%M}  {i['base']}  {i['mods']}")
    ids = {i["id"] for *_, i in moved}
    changes = [c for _, x, y, _ in moved if (c := change(x, y)) is not None]
    print(f"{len(moved)} changes on {len(ids)} listings: {sum(c > 0 for c in changes)} up, {sum(c < 0 for c in changes)} down")
    altered = sum(i["version"] > 0 for i in again)
    if altered:
        print(f"{altered} listings had the item itself changed between looks; prices before and after are not compared")

    print("\nDISAPPEARED: on the site at one look, not at the last. Sold, taken down, moved or relisted: unknown")
    gone = [i for i in again if i["looks"][-1]["state"] == "gone"]
    for i in sorted(gone, key=lambda i: i["looks"][-1]["time"], reverse=True)[: a.show]:
        last = [o for o in i["looks"] if o["state"] != "gone"][-1]
        first_missing = next(o["time"] for o in i["looks"] if o["time"] >= last["time"] and o["state"] == "gone")
        twin = any(maybe_relisted(i, o) and o["looks"][-1]["state"] != "gone" and o["looks"][0]["time"] > last["time"] for o in items)
        print(f"  last asked {last['price'] or 'no price'}, left between {last['time']:%d %b %H:%M} and {first_missing:%d %b %H:%M}"
              f"{', an identical-looking item is now up under another id, perhaps relisted' if twin else ''}  {i['base']}  {i['mods']}")
    back = sum(any(o["state"] == "gone" for o in i["looks"]) and i["looks"][-1]["state"] != "gone" for i in again)
    print(f"{len(gone)} of {len(again)} listings looked at again" + (f"; {back} others were missing once and came back" if back else ""))
    print("Only a look at the listing itself says so here. What a search no longer shows when it runs again: python tools/listings.py turnover")

    print("\nESTIMATED MARKET MOVEMENT: medians of different listings from two runs of one search, so an estimate")
    rows = movements(items)
    for m in rows:
        head = f"  {m['search']}, {m['from']:%d %b %H:%M} to {m['to']:%d %b %H:%M}: "
        if m["change"] is None:
            print(f"{head}no estimate, {m['why']}")
        else:
            print(f"{head}{m['change']:+.0%} (median ask {m['medians'][0]:.2f} to {m['medians'][1]:.2f} div, "
                  f"{m['n'][0]} and {m['n'][1]} listings){'; ' + m['why'] if m['why'] else ''}")
    if not rows:
        print("  none: no search has been run twice yet")


def get_listing_turnover(search: str = "") -> list[dict]:
    """For every search whose id holds `search` and that ran more than once, each run against the next:
    {"search", "from", "to", "hours", "watched", "still_up", "repriced", "gone", "gone_asks", "new"}. asks are in divines at the later run's rates.

    A run reads the cheapest first and stops, so only listings that asked less than the dearest one the later run read are watched: were they still up at that
    price, it would have shown them. One seen anywhere later isn't gone. Gone can mean sold, taken down, moved or its owner away: never call it sold."""
    import asking_prices as asking
    import records
    con, mine = records.connect(*asking.KINDS), prices.own_ids()
    runs: dict[str, dict[str, dict[str, tuple]]] = {}
    limits: dict[tuple[str, str], tuple] = {}
    for name, at, i, amount, unit, limit in con.execute(f"""
            select s.search, s.time, s.listing_id, s.price_amount, s.price_unit,
                   (select group_concat(name || '=' || value) from (select name, value from listing_stat x where x.save = s.save and x.line = s.line and name in ('floor', 'cap') order by name))
            from listing_seen s where s.league = ? and s.search like ? and s.search != 'browsed' and s.state = 'listed' and s.price_amount is not null
              and exists (select 1 from listing_stat x where x.save = s.save and x.line = s.line and x.name = 'cheapest')""", (prices.LEAGUE, f"%{search}%")):
        if i not in mine:
            runs.setdefault(name, {}).setdefault(at, {})[i] = amount, unit
            limits[name, at] = (limit,)
    last = dict(con.execute("select listing_id, max(time) from listing_seen where state != 'gone' group by 1"))
    out = []
    for name, by_time in sorted(runs.items()):
        times = sorted(by_time)
        for t0, t1 in zip(times, times[1:]):
            if limits[name, t0] != limits[name, t1]:
                continue   # another lowest or highest price: another search
            old, new = by_time[t0], by_time[t1]
            top = max((d for a, u in new.values() if (d := asking.in_divines(a, u, t1)) is not None), default=0)
            asked = {i: asking.in_divines(a, u, t1) for i, (a, u) in old.items()}
            watched = {i: d for i, d in asked.items() if d is not None and (i in new or d < top)}
            gone = {i: d for i, d in watched.items() if i not in new and last[i] < t1}
            out.append({"search": name, "from": t0, "to": t1, "hours": round((prices.when(t1) - prices.when(t0)).total_seconds() / 3600, 1), "watched": len(watched), "still_up": len(watched) - len(gone),
                        "repriced": sum(i in new and new[i] != old[i] for i in old), "gone": len(gone), "gone_asks": sorted(round(d, 2) for d in gone.values()), "new": len(set(new) - set(old))})
    return out


def cmd_turnover(a) -> None:
    rows = get_listing_turnover(a.search)
    if not rows:
        print("no such search ran twice from the cheapest on, so nothing says how long such listings stay up")
        return
    for r in rows:
        asks = f", asking {r['gone_asks'][0]:g} to {r['gone_asks'][-1]:g} div" if r["gone"] else ""
        print(f"{r['search']}: {r['gone']} of the {r['watched']} cheapest gone after {r['hours']:g} hours{asks}; {r['repriced']} repriced, {r['new']} new  ({r['from']} to {r['to']})")
    print("Gone from the search: sold, taken down, moved or the seller away. Nothing here can tell, so never report one as sold. Your own: python tools/money.py sells")


def cmd_budget(a) -> None:
    try:
        trade_service.cmd_status(a)
    except trade_store.Refused as e:
        sys.exit(f"REFUSED: {e}")


def query(s: dict) -> dict:
    args = argparse.Namespace(
        item=s.get("item") or None, category=s.get("category") or None, rarity=s.get("rarity", "rare"), mod=s.get("mods", []),
        any=s.get("any", []), any_min=s.get("any_min", 1), no=s.get("no", []), filter=s.get("filters", []), max_price=None,
        status="securable", league=prices.LEAGUE, base=None)
    search, _ = trade_link.build(args)
    price = {k: s[f"{k}_div"] for k in ("min", "max") if f"{k}_div" in s}
    if price:
        filters = search["query"].setdefault("filters", {}).setdefault("trade_filters", {"filters": {}})
        # a currency in the filter shows only what is priced in it; none counts every price in exalted [items/item-value]
        each = prices.Book().price("currency/exalted orb")
        filters["filters"]["price"] = {k: round(v / each) for k, v in price.items()} if each else {"option": "divine", **price}
    if s.get("sort", "newest") == "newest":
        search["sort"] = {"indexed": "desc"}
    return search


SPEC = {"id", "decides", "item", "category", "rarity", "mods", "any", "any_min", "no", "filters", "min_div", "max_div", "take", "sort"}   # a field nobody reads would be left out without a word


def cmd_plan(a) -> None:
    specs = json.loads(Path(a.specs).read_text(encoding="utf-8"))
    have = saved(FRESH)
    todo, cost = [], 0
    for s in specs:
        if not s.get("decides"):
            sys.exit(f"{s['id']}: say in \"decides\" what the answer would change. If nothing, don't search")
        if odd := set(s) - SPEC:
            sys.exit(f"{s['id']}: no search knows {', '.join(sorted(odd))}. It can say: {', '.join(sorted(SPEC))}")
        if s["take"] % 10 or not 10 <= s["take"] <= 100:
            sys.exit(f"{s['id']}: take must be 10, 20 ... 100")
        n = sum(s["id"] in i["searches"] for i in have)
        if n >= min(ENOUGH, s["take"]):
            print(f"  skip  {s['id']}: {n} saved listings under {FRESH} hours old")
            continue
        spend = trade_store.visit_cost(s["take"], s.get("sort", "newest") == "newest")
        cost += spend
        print(f"  {spend:4}  {s['id']}: {s['decides']}")
        try:
            todo.append({"id": s["id"], "take": s["take"], "query": query(s)})
        except trade_link.NotFound as e:
            sys.exit(f"{s['id']}: {e}")
    Path(a.out).write_text(json.dumps(todo, separators=(",", ":")), encoding="utf-8")
    print(f"{cost} requests for {len(todo)} searches; wrote {a.out}. Nothing is booked yet: governance/trade-access.md")
    if cost > trade_store.SHARE:
        sys.exit(f"over {trade_store.SHARE}, the most for everyone together in 6 hours: cut searches")


def add_seen_listing(text: str, price: str, at: str = "", by: str = "a person") -> dict:
    """Save one item read off the trade page, in the text the game copies, with what it asks ("14 divine"). It has no listing id, so it gets one made
    from the item and the price: the same one read twice is one listing. Its source says that a person read it. Returns the saved row."""
    item, notes = read_item(text)
    stats, level = shown_stats(text), re.search(r"^Item Level: (\d+)", text, re.M)
    names = [ln.strip() for ln in re.split(r"^-{4,}\s*$", text, flags=re.M)[0].splitlines() if ln.strip() and ":" not in ln]
    unique = re.search(r"^Rarity: Unique", text, re.M | re.I) and names and names[0] != item["base"]
    row = {"state": "listed", "time": at or f"{now():%Y-%m-%dT%H:%MZ}", "search": "read-by-hand", "price": price.strip().lower(), "listed": "",
           "base": f"{names[0]}, {item['base']}" if unique else item["base"], "ilvl": level[1] if level else "",
           "stats": " ".join(f"{k}={round(v, 1):g}" for k, v in (stats | ({"corrupted": 1} if item["corrupted"] else {})).items()),
           "mods": " | ".join(item["mods"]), "league": prices.LEAGUE, "source": f"read by {by}"}
    row["id"] = "seen-" + hashlib.sha256("\t".join(row[k] for k in ("price", "base", "ilvl", "mods")).encode()).hexdigest()[:40]
    if bad := problems(row) + ([] if row["price"] else ["no price"]) + ([] if item["mods"] else ["no modifiers in that text"]):
        raise ValueError("; ".join(bad))
    if not any((r["time"], r["id"]) == (row["time"], row["id"]) for r in saved_rows()):
        save_rows([row])
    return row | {"notes": notes}


def cmd_seen(a) -> None:
    text = sys.stdin.read() if a.item == "-" else Path(a.item).read_text(encoding="utf-8-sig")
    try:
        row = add_seen_listing(text, a.price, a.at)
    except ValueError as e:
        sys.exit(f"nothing was saved: {e}")
    print(f"saved as {row['id'][:12]}: {row['base']} asking {row['price']}, seen {row['time']}, {row['source']}")
    for note in row["notes"]:
        print(f"  {note}")


def save_rows(rows: list[dict]) -> None:
    """Adds rows to the listings of their day; nothing is overwritten."""
    days: dict[str, list[dict]] = {}
    for r in rows:
        days.setdefault(r["time"][:10], []).append(r)
    for day, own in days.items():
        folder = prices.PRICES / day
        folder.mkdir(parents=True, exist_ok=True)
        file = paths.adding(folder / "listings.tsv")
        append(file, COLUMNS, own)
        print(f"{len(own)} rows added to {paths.shown(file)}")


def cmd_add(a) -> None:
    known = {(r["time"], r["id"]): r for r in saved_rows()}
    fresh: list[dict] = []
    skipped = 0
    for n, line in enumerate(Path(a.dump).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        row = corruption_seen(dict(zip(COLUMNS, cells + [""] * (10 - len(cells)))) | {"league": prices.LEAGUE, "source": a.source})
        bad = problems(row) if len(cells) in (4, 10) else [f"{len(cells)} columns, expected 10, or 4 for a recheck"]
        if bad:
            sys.exit(f"{a.dump} line {n}: {'; '.join(bad)}. Nothing was saved")
        key = row["time"], row["id"]
        if key in known:
            differs = known[key]["source"] != "browsed" and clash(known[key], row)  # tools/browsed.py saw it in the same minute
            if differs:
                sys.exit(f"{a.dump} line {n}: {row['id'][:12]} at {row['time']} already has another {differs}. Nothing was saved")
            skipped += 1
            continue
        known[key] = row
        fresh.append(row)
    save_rows(fresh)
    print(f"{skipped} rows were already saved")


def own_problems(new: list[dict] = ()) -> list[str]:
    """Marks that hit no saved ask or listing, so that a typo can't pass for a mark. new: marks that aren't saved yet."""
    asks: dict[tuple, list[str]] = {}
    for rows in prices.saved("sales").values():
        for r in rows:
            asks[r["time"], r["key"].lower()] = r["asks"].split()
    ids, out = {r["id"] for r in saved_rows()}, []
    for n, r in enumerate([*prices.own_marks(), *new], 1):
        if set(r) != set(prices.OWN) or None in r.values():
            out.append(f"mark {n}: needs exactly these columns: {', '.join(prices.OWN)}")
        elif bool(r["id"]) == bool(r["key"]):
            out.append(f"mark {n}: give either a listing id or a key with its time and ask")
        elif r["id"] and r["id"] not in ids:
            out.append(f"mark {n}: no saved listing has the id {r['id'][:16]}")
        elif r["key"]:
            left = asks.get((r["time"], r["key"].lower()), [])
            if r["ask"] not in left:
                out.append(f"mark {n}: {r['key']!r} at {r['time']} has no ask {r['ask'] or '(blank)'} left to mark")
            else:
                left.remove(r["ask"])
    return out


def cmd_own(a) -> None:
    row = {"time": a.time or "", "key": a.key or "", "ask": a.ask or "", "id": a.id or "", "note": a.note or ""}
    if len(bad := own_problems([row])) > len(own_problems()):
        sys.exit(bad[-1])
    path = paths.adding(prices.PRICES / "own.tsv")
    first = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, prices.OWN, delimiter="\t", lineterminator="\n")
        if first:
            w.writeheader()
        w.writerow(row)
    print(f"marked as your own in {paths.shown(path)}: {row['id'] or row['ask'] + ' in ' + row['key']}")


def own_command(sub) -> None:
    """Adds `own` to the commands of tools/prices.py."""
    p = sub.add_parser("own")
    for name in ("--time", "--ask", "--id", "--note"):
        p.add_argument(name)
    p.add_argument("key", nargs="?")
    p.set_defaults(f=cmd_own)


def main(more=()) -> None:
    """more: functions that add commands of tools above this one (tools/listing_value.py)."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("find")
    p.add_argument("text", help="base or search id, or part of one")
    p.add_argument("--mod", action="append", default=[], help='text in a mod, with an optional least roll: "Fire Resistance:30"')
    p.add_argument("--stat", action="append", default=[], help="dps, pdps, edps, es, ev, ar (at 20%% quality) or sockets: es:450")
    p.add_argument("--sanctified", choices=("yes", "no"), help="only sanctified items, or none. Listings a visit saved before 2026-12-29 don't say")
    p.add_argument("--max-age", type=float, help="hours")
    p.add_argument("--show", type=int, default=15)
    p.set_defaults(run=cmd_find)
    p = sub.add_parser("trends")
    p.add_argument("text", nargs="?", default="", help="base or search id, or part of one")
    p.add_argument("--mod", action="append", default=[], help='as in find: "Fire Resistance:30"')
    p.add_argument("--show", type=int, default=15)
    p.set_defaults(run=cmd_trends)
    p = sub.add_parser("turnover")
    p.add_argument("search", nargs="?", default="", help="search id, or part of one")
    p.set_defaults(run=cmd_turnover)
    p = sub.add_parser("seen")
    p.add_argument("item", help="file with the item's text as the game copies it, or - for stdin")
    p.add_argument("price", help='what it asks: "14 divine"')
    p.add_argument("--at", default="", help="when it was read, like 2026-12-28T10:00Z (default now)")
    p.set_defaults(run=cmd_seen)
    p = sub.add_parser("plan")
    p.add_argument("specs")
    p.add_argument("--out", required=True)
    p.set_defaults(run=cmd_plan)
    p = sub.add_parser("budget")
    p.add_argument("--json", action="store_true")
    p.set_defaults(run=cmd_budget)
    p = sub.add_parser("add")
    p.add_argument("dump")
    p.add_argument("--source", required=True)
    p.set_defaults(run=cmd_add)
    for add in more:
        add(sub)
    a = ap.parse_args()
    a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        import listing_value  # it reads this module
        main([listing_value.commands])
