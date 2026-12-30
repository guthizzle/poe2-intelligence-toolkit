#!/usr/bin/env python3
"""What listings of one base with these modifiers ask, each with the date it was seen. Reads only the rows it needs from the saved listings.

  python tools/asking_prices.py "Gold Amulet"
  python tools/asking_prices.py "Dreaming Quarterstaff" --mod "Level of all Melee:4" --mod "increased Attack Speed:20"
        part of a line, and the least number it must have
  python tools/asking_prices.py --slot Gloves --mod "Level of all Projectile:2" --mod "Adds # to # Cold:8"      every base of that kind of item together
  python tools/asking_prices.py "Absent Amulet" --mod "+4 to Level of all Spell Skills"      a whole line: at least that number
  python tools/asking_prices.py --craft <craft id>      the same for each finished item of a saved craft, from its base and its wanted lines

For tools: `asking_prices(base, lines)`, or with slot="Gloves" and no base, and `craft_asking_prices(craft)`.

These are asks, never sales. A listing that was gone at its last look is left out and counted, and nobody knows whether it sold. The owner's own listings
and uniques are left out; what the owner's own ones with these lines sold for is shown beside them. An item listed again under a new id counts once, at its
newest look. Most saved searches read only the cheapest listings they found, so the low asks are sound and the middle one is too low.
Stdlib only.
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import sqlite3
import statistics
import sys
from datetime import datetime, timedelta, timezone

import db
import mods
import prices
import records

ROLLED = ("own", "fractured", "desecrated", "crafted")   # kinds of line that count as the item's modifiers
CURRENCY = {"chaos": "Chaos Orb", "exalted": "Exalted Orb", "mirror": "Mirror of Kalandra"}   # as tools/listings.py
KINDS = ("listings", "own-listings", "own-marks", "own-sales", "prices", "old-prices", "sales")
DAYS = 7      # older looks aren't current any more
ALIKE = 3     # lines with the same numbers from which two looks at one base and level are taken for one item: with fewer, two items are easily the same
FRESH = 12    # hours, as in tools/listings.py
NUMBER = "case when m.stat like 'adds # to #%' then (m.value + m.value_2) / 2 else m.value end"   # "Adds 5 to 9" counts as 7, as the trade site searches it


class Unknown(ValueError):
    """The base, modifier or craft asked for isn't known."""


# ---------------------------------------------------------------- what is asked for
def base_ids(name: str) -> tuple[str, list[str]]:
    """(the base's name, its ids). Two bases may share a name; an id is taken too."""
    found = db.game().execute("select name, id, release_state from item_base where name = ? collate nocase or id = ?", (name, name)).fetchall()
    if not found:
        near = [n for n, in db.game().execute("select distinct name from item_base where name like ? and release_state = 'released' limit 8", (f"%{name}%",))]
        raise Unknown(f"no base named {name!r}." + (f" Close: {', '.join(near)}" if near else ""))
    real = [f for f in found if f[2] == "released"] or found
    return real[0][0], [f[1] for f in real]


SLOTS = {"quarterstaff": ("Warstaff",), "shield": ("TowerShield", "CrestShield", "Targe"), "mace": ("One Hand Mace",), "glove": ("Gloves",), "boot": ("Boots",), "chest": ("Body Armour",)}


def slot_bases(slot: str) -> tuple[str, list[str], list[str]]:
    """(the kind of item, the ids of its released bases, their names), from a word such as Gloves, Ring or Quarterstaff."""
    plain = lambda s: re.sub(r"[^a-z]", "", s.lower()).removesuffix("s")   # noqa: E731
    kinds = {k for k, in db.game().execute('select distinct "class" from item_base where release_state = \'released\'')}
    wanted = set(SLOTS.get(plain(slot), ())) & kinds or {k for k in kinds if plain(k) == plain(slot)}
    if not wanted:
        raise Unknown(f"no kind of item is called {slot!r}. There are {', '.join(sorted(kinds))}")
    found = db.game().execute(f"""select id, name from item_base where release_state = 'released' and "class" in ({', '.join('?' * len(wanted))})""", sorted(wanted)).fetchall()
    return f"any {' or '.join(sorted(wanted))}", [i for i, _ in found], sorted({n for _, n in found})


def _part(said: str) -> str:
    """The pattern for part of a line; a # stands for any number, as in the lines the site shows."""
    return f"%{said.strip().replace('#', '%')}%"


def line_filter(said: str) -> tuple[str, list]:
    """The condition on listing_mod (as m) for one asked line: "part of a line:least", a whole line with its number, or a modifier's id."""
    if db.game().execute("select 1 from modifier where id = ?", (said,)).fetchone():
        return "m.modifier_id = ?", [said]
    part, colon, least = said.rpartition(":")
    if colon and re.fullmatch(r"\s*-?\d+(\.\d+)?\s*", least):
        return f"m.text like ? and {NUMBER} >= ?", [_part(part), float(least)]
    numbers = [float(x) for x in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", said)]
    if not numbers:
        return "m.text like ?", [_part(said)]
    least = sum(numbers[:2]) / 2 if mods.shape(said).startswith("adds # to #") else numbers[0]
    return f"m.stat = ? and {NUMBER} >= ?", [mods.shape(said), least]


# ---------------------------------------------------------------- reading
@functools.lru_cache(16)
def _rates(unit: str) -> list[tuple[datetime, float]]:
    """Every saved price of a currency in divines. A day before the first capture has the day's average; the exchange's own hours are among `sale`."""
    con, name = records.connect("prices", "old-prices", "sales"), CURRENCY[unit]
    real = con.execute("select taken_at, divine from price where name = ? collate nocase and page = 'currency' and league = ? and divine is not null", (name, prices.LEAGUE)).fetchall()
    for at, asks in con.execute("select time, price from sale where thing = ? collate nocase and league = ?", (f"currency/{name}", prices.LEAGUE)):
        found = sorted(float(x[:-1]) for x in (asks or "").split() if x.endswith("d"))
        if found:
            real.append((at, found[len(found) // 2]))
    first = min((at[:10] for at, _ in real), default="9")
    real += [r for r in con.execute("select time, divine from old_price where thing = ? collate nocase and league = ?", (f"currency/{name}", prices.LEAGUE)) if r[0][:10] < first]
    return [(prices.when(at), divine) for at, divine in real]


def in_divines(amount: float | None, unit: str | None, at: str) -> float | None:
    """At the saved rate nearest to that moment; None without a price, or in a currency nobody prices rares in."""
    if amount is None or unit == "divine":
        return amount
    known = _rates(unit) if unit in CURRENCY else []
    return amount * min(known, key=lambda r: abs(r[0] - prices.when(at)))[1] if known else None


def newest_looks(con: sqlite3.Connection, where: str, args: list) -> list[dict]:
    """Every listing that fits `where` (listing_seen as s) once, as it was last seen: no uniques, not the owner's. div: what it asks, at that day's rate."""
    found = con.execute(f"""
        with fits as (select s.*, row_number() over (partition by listing_id order by time desc, save desc, line desc) as nth from listing_seen s
                      where {where} and s.league = ? and s.base is not null and s.unique_name is null
                        and not exists (select 1 from unmatched_word u where u.save = s.save and u.line = s.line and u.why = 'a unique''s own line'))
        select f.save, f.line, f.listing_id, f.base, f.item_level, (select group_concat(name || '=' || printf('%g', value), ' ') from listing_stat x where x.save = f.save and x.line = f.line), f.search, l.state, coalesce(l.time, f.time), coalesce(l.price_amount, f.price_amount), coalesce(l.price_unit, f.price_unit)
        from fits f left join listing_seen l on l.rowid = (select rowid from listing_seen where listing_id = f.listing_id order by time desc, save desc, line desc limit 1)
        where nth = 1 and not exists (select 1 from own_sale where item_id = f.listing_id) and not exists (select 1 from own_mark where listing_id = f.listing_id)
          and not exists (select 1 from own_listing where listing_id = f.listing_id)""", [*args, prices.LEAGUE]).fetchall()
    out = [dict(zip(("save", "line", "id", "base", "item_level", "stats", "search", "state", "seen", "amount", "unit"), r)) for r in found]
    for r in out:
        r["div"] = in_divines(r["amount"], r["unit"], r["seen"])
    return out


def at_base(name: str | list[str], ids: list[str]) -> tuple[str, list]:
    """The condition on listing_seen (as s) for a base (or the bases with these names), with listings that only have a name several bases share."""
    names = [name] if isinstance(name, str) else name
    return (f"s.rowid in (select rowid from listing_seen where base_id in ({', '.join('?' * len(ids))}) union all "
            f"select rowid from listing_seen where base_id is null and base collate nocase in ({', '.join('?' * len(names))}))"), [*ids, *names]   # two searches, as with "or" SQLite would read the whole table


# ---------------------------------------------------------------- the answers
def own_sales(ids: list[str], lines: list[str] | tuple[str, ...] = (), show: int = 10) -> list[dict]:
    """What the owner's own rares of these bases with all these lines sold for, the newest first: {"div", "sold", "base", "lines"}."""
    con, where, args = records.connect("own-sales", "prices", "old-prices", "sales"), "", []
    for said in lines:
        fits, more = line_filter(said)
        where += f" and exists (select 1 from own_sale_mod m where m.save = s.save and m.line = s.line and m.kind in {ROLLED} and {fits})"
        args += more
    found = con.execute(f"""select s.save, s.line, s.sold_at, s.base, s.price_amount, s.price_unit from own_sale s where s.base_id in ({', '.join('?' * len(ids))}) and s.unique_name is null
                            and s.league = ?{where} order by s.sold_at desc""", [*ids, prices.LEAGUE, *args]).fetchall()
    out = [{"div": in_divines(amount, unit, at), "sold": at, "base": base, "key": (save, line)} for save, line, at, base, amount, unit in found]
    out = [r for r in out if r["div"] is not None][:show]
    return [{"div": round(r["div"], 3), "sold": r["sold"], "base": r["base"], "lines": [t for t, in con.execute("select text from own_sale_mod where save = ? and line = ? order by n", r["key"])]} for r in out]


def once(con: sqlite3.Connection, found: list[dict]) -> list[dict]:
    """The same item under several listing ids (its seller put it up again) counts once, as last seen. adds "lines" to each."""
    newest: dict[tuple, dict] = {}
    for r in sorted(found, key=lambda r: r["seen"]):
        r["lines"] = [t for t, in con.execute("select text from listing_mod where save = ? and line = ? order by n", (r["save"], r["line"]))]
        newest[(r["base"], r["item_level"], tuple(sorted(r["lines"]))) if len(r["lines"]) >= ALIKE else (r["id"],)] = r
    return list(newest.values())


def asking_prices(base: str = "", lines: list[str] | tuple[str, ...] = (), days: float = DAYS, show: int = 10, slot: str = "") -> dict:
    """What listings of this base (or of every base of a kind of item, `slot`) ask that have all these lines and were seen in the last `days`.

    {"base", "lines", "asks": the cheapest `show`, each {"div", "asked", "seen", "item_level", "corrupted", "lines"}, "listings", "lowest", "second", "middle", "oldest", "newest",
    "listed_again": looks at the same item under another id, "own_sales": see own_sales, "gone": left out because the last look didn't find them, "unpriced": no price, or in a currency without a rate, "cheapest_only": how many come from searches that read
    only the cheapest, "same_name": how many could be another base of this name}. second: the usual price to go by, as the very cheapest is often bait."""
    name, ids, names = slot_bases(slot) if slot else (*base_ids(base), None)
    con = records.connect(*KINDS)
    where, args = at_base(names or name, ids)
    for said in lines:
        fits, more = line_filter(said)
        where += f" and exists (select 1 from listing_mod m where m.save = s.save and m.line = s.line and m.kind in {ROLLED} and {fits})"
        args += more
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%MZ")
    found = [r for r in newest_looks(con, where, args) if r["seen"] >= since]
    priced = [r for r in found if r["state"] != "gone" and r["div"] is not None]
    up = sorted(once(con, priced), key=lambda r: r["div"])
    asks = [r["div"] for r in up]
    out = {"base": name, "lines": list(lines), "listings": len(up), "lowest": asks[0] if asks else None, "second": asks[min(1, len(asks) - 1)] if asks else None,
           "middle": statistics.median(asks) if asks else None, "oldest": min((r["seen"] for r in up), default=None), "newest": max((r["seen"] for r in up), default=None),
           "gone": sum(r["state"] == "gone" for r in found), "unpriced": sum(r["state"] != "gone" and r["div"] is None for r in found),
           "cheapest_only": sum(cheapest_only(r["stats"]) for r in up), "same_name": 0 if slot else sum(1 for r in up if len(ids) > 1),
           "listed_again": len(priced) - len(up), "own_sales": own_sales(ids, lines, show)}
    out["asks"] = [{"div": round(r["div"], 3), "asked": f"{r['amount']:g} {r['unit']}", "seen": r["seen"], "item_level": r["item_level"], "corrupted": "corrupted=1" in (r["stats"] or ""),
                    **({"base": r["base"]} if slot else {}), "lines": r["lines"]} for r in up[:show]]
    return out


def cheapest_only(stats: str | None) -> bool:
    """The search behind this look read only the cheapest it found, or had a highest price."""
    return bool(re.search(r"\b(?:cheapest|cap)=", stats or ""))


def craft_asking_prices(craft: str = "", days: float = DAYS, show: int = 5) -> list[dict]:
    """asking_prices for each kind of finished item that the newest run of a saved craft sells (without a craft: of the newest craft): its base with the lines the run counts
    as good. Dearest first by what the run itself counted for one, "counted"."""
    con = records.connect("craft-runs")
    run = con.execute("select id, base_id, base, craft from craft_run where ? in (craft, id, '') order by at desc limit 1", (craft,)).fetchone()
    if not run:
        raise Unknown(f"no saved craft {craft!r}: python tools/craft.py lists them")
    kinds: dict[tuple, float] = {}
    for n, worth in con.execute("select n, worth from craft_place where run = ? and role = 'sell'", (run[0],)).fetchall():
        wanted = tuple(sorted({w for good, text in con.execute("select good, text from craft_place_line where run = ? and n = ? and good != ''", (run[0], n)) for w in _wanted(good, text)}))
        if wanted:
            kinds[wanted] = max(worth or 0, kinds.get(wanted, 0))
    return [{**asking_prices(run[1] or run[2], lines, days, show), "craft": run[3], "counted": worth} for lines, worth in sorted(kinds.items(), key=lambda k: -k[1])]


def _wanted(good: str, text: str) -> list[str]:
    """The lines to ask for: a run says "# to spirit, 43 or more", "+(38-42) to Spirit or better", or only that the line is good."""
    if m := re.fullmatch(r"(.*), (-?[\d.]+) or more", good):
        return [re.sub(r"^\D*?-?\d+(?:\.\d+)?", lambda x: re.sub(r"-?\d+(?:\.\d+)?$", m[2], x[0]), text.split("\n")[0])]
    said = good.removesuffix(" or better") if good.endswith(" or better") else text
    return [re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", x) for x in re.split(r"\n| / ", said)]


# ---------------------------------------------------------------- the command
def show(a: dict) -> None:
    print(f"{a['base']}{' with ' + ' and '.join(a['lines']) if a['lines'] else ''}")
    if own := a["own_sales"]:
        print(f"  Own ones with these lines sold for {min(r['div'] for r in own):.2f} to {max(r['div'] for r in own):.2f} div, the last {len(own)}: " + ", ".join(f"{r['div']:g} ({r['sold'][:10]})" for r in own))
    if not a["listings"]:
        print("  no saved listing" + (f" up; {a['gone']} were gone at the last look" if a["gone"] else ""))
        return
    for r in a["asks"]:
        print(f"{r['div']:9.2f} div  seen {r['seen']}  ilvl {r['item_level']}{'  corrupted' if r['corrupted'] else ''}  {r['base'] + ': ' if 'base' in r else ''}{' | '.join(r['lines'])}")
    print(f"  {a['listings']} listings ask: second cheapest {a['second']:.2f}, middle {a['middle']:.2f} div. Seen {a['oldest']} to {a['newest']}")
    if a["cheapest_only"]:
        print(f"  {a['cheapest_only']} of them come from searches that read only the cheapest, so the middle is too low")
    for n, what in ((a["gone"], "gone at the last look, left out (sold or not is unknown)"), (a["unpriced"], "without a price in a known currency, left out"), (a["listed_again"], "were the same item put up again, counted once"), (a["same_name"], "may be another base of the same name")):
        if n:
            print(f"  {n} {what}")
    if datetime.now(timezone.utc) - prices.when(a["newest"]) > timedelta(hours=FRESH):
        print(f"WARNING: the newest was seen over {FRESH} hours ago")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("base", nargs="?", help="the base's name or id")
    p.add_argument("--slot", help="every base of a kind of item instead of one: Gloves, Ring, Bow, Quarterstaff")
    p.add_argument("--mod", action="append", default=[], help='"part of a line:least number", a whole line, or a modifier id; may be given again')
    p.add_argument("--craft", help="a saved craft's id, instead of a base")
    p.add_argument("--days", type=float, default=DAYS, help=f"leave out looks older than this (default {DAYS})")
    p.add_argument("--show", type=int, default=10, help="listings shown (default 10)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if sum(map(bool, (a.base, a.craft, a.slot))) != 1:
        p.error("give a base, --slot or --craft")
    try:
        found = craft_asking_prices(a.craft, a.days, a.show) if a.craft else [asking_prices(a.base or "", a.mod, a.days, a.show, a.slot or "")]
    except Unknown as e:
        raise SystemExit(str(e)) from None
    if a.json:
        print(json.dumps(found, ensure_ascii=False, indent=1))
    else:
        for x in found:
            show(x)
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
