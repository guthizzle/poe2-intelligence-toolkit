#!/usr/bin/env python3
"""What modifiers are worth, from the saved listings and, apart from them, the owner's own sales. Each number says how many listings it rests on and from when.

  python tools/market_report.py mods "Gold Amulet" [--tiers]          every modifier on this base
  python tools/market_report.py combos "Gold Amulet" [--size 3]       every combination of so many modifiers on this base
  python tools/market_report.py bases "Level of all Melee:5" "increased Attack Speed:20"      every base with these lines (written as in asking_prices.py)
  python tools/market_report.py tiers "Gold Ring" ["increased Attack Speed"]       every tier such an item can have, also those no saved listing has. A kind works too: rings
  python tools/market_report.py source breach                         every modifier the Genesis Tree gives, with its affix name for a loot filter, on each kind of item.
                                                                      Other sources: essence, desecrated, blood, corrupted, unlocked (by a rune)

For tools: `modifier_values(base)`, `combination_values(base, size)`, `base_values(lines)`, `tier_values(base, line)`, `source_values(source)`.

What the columns say. "second" is the second cheapest ask, which holds: the saved searches read the cheapest first. "middle" is too low for the same reason, and `cheapest_only`
counts the listings it is about. "times" is the fair comparison: within one search, what listings with the modifiers ask against those without, so what the search itself
asked for can't tilt it. It is empty when no search has at least 3 of each. A dear modifier often stands beside other good ones, so none of this proves that it alone makes the price.
In `tiers`, "alone" is a listing with no other wanted line near its best roll, so its ask says most about this one; "beside" has another. Where a tier says "none
saved", nothing here can price it: say so. "sold" is what the owner's own sales brought: never mixed with asks. Stdlib only.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import statistics
import sys
from collections import defaultdict

import asking_prices as asking
import db
import item_links
import mods
import prices
import records

LEAST = 3      # listings on each side before a comparison, and for a row to be shown
PLACES = 25    # rows shown


def _named() -> dict[str, tuple[str, str]]:
    """modifier id -> (its text, its family)."""
    return {i: (text.replace("\n", " / ").replace(" (Local)", ""), family or i) for i, text, family in db.game().execute("select id, text, family from modifier")}


def _mods(con, table: str, rows: list[dict], tiers: bool) -> None:
    """Gives each row "mods": its rolled modifiers, by id with tiers, by family without."""
    named = _named()
    for r in rows:
        found = con.execute(f"select distinct modifier_id from {table} where save = ? and line = ? and kind in {asking.ROLLED} and modifier_id is not null", (r["save"], r["line"]))
        r["mods"] = {i if tiers else named[i][1] for i, in found if i in named}


def _listed(where: str, args: list, days: float) -> list[dict]:
    from datetime import datetime, timedelta, timezone
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%MZ")
    return [r for r in asking.newest_looks(records.connect(*asking.KINDS), where, args) if r["state"] != "gone" and r["div"] and r["seen"] >= since]


def _sold(where: str, args: list) -> list[dict]:
    """The owner's rare and magic sales, each once."""
    con = records.connect("own-sales", "prices", "old-prices", "sales")
    found = con.execute(f"""select save, line, base_id, sold_at, price_amount, price_unit from own_sale s where {where} and rarity in ('rare', 'magic') and league = ?
                            group by item_id, substr(sold_at, 1, 16)""", [*args, prices.LEAGUE]).fetchall()
    out = [dict(zip(("save", "line", "base_id", "seen", "amount", "unit"), r)) for r in found]
    for r in out:
        r["div"] = asking.in_divines(r["amount"], r["unit"], r["seen"][:16] + "Z")
    return [r for r in out if r["div"]]


def _row(having: list[dict], others: list[dict], sold: list[dict]) -> dict:
    """One line of a report. others: listings of the same base without the modifiers."""
    asks = sorted(r["div"] for r in having)
    by: dict[tuple, tuple[list, list]] = defaultdict(lambda: ([], []))
    for side, rows in enumerate((having, others)):
        for r in rows:
            by[r["base"], r["search"], r["save"]][side].append(math.log(r["div"]))
    pairs = [(statistics.median(a) - statistics.median(b), min(len(a), len(b))) for a, b in by.values() if min(len(a), len(b)) >= LEAST]
    return {"listings": len(having), "second": asks[min(1, len(asks) - 1)] if asks else None, "middle": statistics.median(asks) if asks else None,
            "cheapest_only": sum(asking.cheapest_only(r["stats"]) for r in having), "times": math.exp(sum(d * n for d, n in pairs) / sum(n for _, n in pairs)) if pairs else None,
            "compared_in": len(pairs), "oldest": min((r["seen"] for r in having), default=None), "newest": max((r["seen"] for r in having), default=None),
            "sold": len(sold), "sold_middle": statistics.median(r["div"] for r in sold) if sold else None, "sold_last": max((r["seen"][:16] + "Z" for r in sold), default=None)}


def _on(base: str, tiers: bool, days: float) -> tuple[str, list[dict], list[dict]]:
    name, ids = asking.base_ids(base)
    listed, sold = _listed(*asking.at_base(name, ids), days), _sold(f"s.base_id in ({', '.join('?' * len(ids))})", ids)
    con = records.connect("listings", "own-sales")
    _mods(con, "listing_mod", listed, tiers)
    _mods(con, "own_sale_mod", sold, tiers)
    return name, listed, sold


def _sets(listed: list[dict], sold: list[dict], size: int, least: int) -> list[tuple[tuple[str, ...], dict]]:
    """Every combination on at least `least` listings, the dearest middle ask first."""
    having = defaultdict(list)
    for r in listed:
        for mods in itertools.combinations(sorted(r["mods"]), size):
            having[mods].append(r)
    out = [(mods, _row(rows, [r for r in listed if not r["mods"] >= set(mods)], [r for r in sold if r["mods"] >= set(mods)])) for mods, rows in having.items() if len(rows) >= least]
    return sorted(out, key=lambda x: -x[1]["middle"])


def _called(tiers: bool) -> dict[str, str]:
    """What a report calls a modifier: its text with tiers, else the text of its family's best tier."""
    named = _named()
    if tiers:
        return {i: text for i, (text, _) in named.items()}
    levels = dict(db.game().execute("select id, item_level from modifier"))
    return {family: text for i, (text, family) in sorted(named.items(), key=lambda x: levels[x[0]] or 0)}


def modifier_values(base: str, tiers: bool = False, days: float = asking.DAYS, least: int = LEAST) -> list[dict]:
    """Every modifier seen on at least `least` listings of the base, the dearest first: {"modifiers", "ids", "listings", "second", "middle", "cheapest_only", "times",
    "compared_in", "oldest", "newest", "sold", "sold_middle", "sold_last"}. tiers: each tier apart (ids are modifiers), else a family together."""
    return combination_values(base, 1, tiers, days, least)


def combination_values(base: str, size: int = 2, tiers: bool = False, days: float = asking.DAYS, least: int = LEAST) -> list[dict]:
    """The same for every combination of `size` modifiers."""
    if not 1 <= size <= 4:
        raise asking.Unknown("a combination has 1 to 4 modifiers")
    _, listed, sold = _on(base, tiers, days)
    called = _called(tiers)
    return [{"modifiers": [called[m] for m in mods], "ids": list(mods), **row} for mods, row in _sets(listed, sold, size, least)]


def base_values(lines: list[str], days: float = asking.DAYS, least: int = LEAST) -> list[dict]:
    """Every base with listings that have all these lines, the dearest first: the same numbers, with "base" and "base_id". `times` compares with listings of that base without them."""
    if not lines:
        raise asking.Unknown("give at least one line")
    con, joined, args = records.connect(*asking.KINDS), [], []
    for said in lines:
        fits, more = asking.line_filter(said)
        joined.append(f"exists (select 1 from {{}} m where m.save = s.save and m.line = s.line and m.kind in {asking.ROLLED} and {fits})")
        args += more
    has = lambda table: " and ".join(joined).format(*[table] * len(joined))   # noqa: E731
    ids = [i for i, in con.execute(f"select distinct s.base_id from listing_seen s where s.base_id is not null and {has('listing_mod')}", args)]
    marks = ", ".join("?" * len(ids))
    names = dict(db.game().execute(f"select id, name from item_base where id in ({marks})", ids))
    where_base = dict(con.execute(f"select listing_id, base_id from listing_seen where base_id in ({marks})", ids))
    groups: dict[str, tuple[list, list]] = {i: ([], []) for i in ids}
    fitting = {r["id"] for r in _listed(f"s.base_id in ({marks}) and {has('listing_mod')}", [*ids, *args], days)}
    for r in _listed(f"s.base_id in ({marks})", ids, days):
        groups[where_base[r["id"]]][r["id"] not in fitting].append(r)
    sold = _sold(f"s.base_id in ({marks}) and {has('own_sale_mod')}", [*ids, *args])
    out = [{"base": names.get(i, i), "base_id": i, **_row(a, b, [r for r in sold if r["base_id"] == i])} for i, (a, b) in groups.items() if len(a) >= least]
    return sorted(out, key=lambda r: -r["middle"])


def _good(pool: str, text: str) -> bool:
    """Is this a line somebody pays for, at three quarters of its best roll or more?"""
    import item_value
    import value_model
    key, size = mods.shape(text), value_model.numbers(text)
    if not (top := value_model.tops(pool).get(key)):   # what only the Genesis Tree gives: its first number
        top, size = (value_model.best_tiers().get(key) or (0, 0))[1], size[:1]
    return bool(top and item_value.line_worth().pays(pool, key) and sum(size) >= 0.75 * top)


def tier_values(base: str, line: str = "", days: float = asking.DAYS) -> list[dict]:
    """Every tier a base (or a kind: "rings") can have of the modifiers whose text holds `line`, all of them without one, best tier first:
    {"modifier", "id", "tier" (1 is best), "item_level", "genesis_tree" (only that tree gives it), "listings", "alone": {"listings", "second"}, "beside": the same for listings
    with another good line, "newest", "sold", "sold_middle"}. No listing: 0 and None, never a guess."""
    game = db.game()
    ids = [i for i, in game.execute("select id from item_base where pool = ? and release_state = 'released'", (base.lower(),))] or asking.base_ids(base)[1]
    marks = ", ".join("?" * len(ids))
    pools = [x for x, in game.execute(f"select distinct pool from item_base where id in ({marks})", ids)]
    in_pool = f"exists (select 1 from pool_modifier p where p.modifier_id = m.id and p.pool in ({', '.join('?' * len(pools))}))"
    tree = _labelled(item_links.BREACH)
    born = int(bool({"rings", "amulets", "belts"} & set(pools)))   # the Genesis Tree makes only these
    con = records.connect(*asking.KINDS)
    listed, sold = _listed(f"s.base_id in ({marks})", ids, days), _sold(f"s.base_id in ({marks})", ids)
    having, brought = defaultdict(list), defaultdict(list)
    for table, rows, into in (("listing_mod", listed, having), ("own_sale_mod", sold, brought)):
        for r in rows:
            own = con.execute(f"select modifier_id, text from {table} where save = ? and line = ? and kind in {asking.ROLLED}", (r["save"], r["line"])).fetchall()
            good = [i for i, text in own if any(_good(pool, x) for pool in pools for x in text.split(" / "))]
            for i in {i for i, _ in own if i}:
                into[i].append((r, any(g != i for g in good)))
    able = game.execute(f"""select m.id, m.text, m.family, m.item_level, {tree} and not {in_pool} from modifier m where m.kind in ('prefix', 'suffix')
                            and (m.domain in ('item', 'desecrated') and {in_pool} or {born} and {tree}
                                 or m.id in ({', '.join('?' * len(having))}))""", [*pools, *pools, *having]).fetchall()   # seen on one: from an essence or an alloy, which no pool lists
    out, tiers = [], defaultdict(int)
    second = lambda rows: {"listings": len(rows), "second": sorted(r["div"] for r in rows)[min(1, len(rows) - 1)] if rows else None}   # noqa: E731
    for i, text, family, level, only in sorted(able, key=lambda x: (x[2] or x[0], mods.shape(x[1]), -(x[3] or 0))):
        if line.lower() not in text.lower() and line.lower() not in re.sub(r"\([^)]*\)", "#", text).lower():
            continue
        tiers[family or i, mods.shape(text)] += 1
        seen, own = having[i], [r["div"] for r, _ in brought[i]]
        out.append({"modifier": text.replace("\n", " / ").replace(" (Local)", ""), "id": i, "tier": tiers[family or i, mods.shape(text)], "item_level": level, "genesis_tree": bool(only), "listings": len(seen),
                    "alone": second([r for r, other in seen if not other]), "beside": second([r for r, other in seen if other]), "newest": max((r["seen"] for r, _ in seen), default=None),
                    "sold": len(own), "sold_middle": statistics.median(own) if own else None})
    return out


def _labelled(labels: set[str]) -> str:
    words = ", ".join(f"'{x}'" for x in sorted(labels))
    return f"id in (select modifier_id from modifier_label where kind = 'rolls_on' and label in ({words}))"


SOURCES = {   # a way of item_links.WAYS -> the modifiers of the game that come that way
    "breach": _labelled(item_links.BREACH), "essence": "id in (select modifier_id from essence)", "desecrated": f"domain = 'desecrated' and not {_labelled(item_links.BREACH)}",
    "blood": "domain = 'conquerors'", "corrupted": "domain = 'item' and kind = 'corrupted'", "unlocked": _labelled(item_links.UNLOCKED)}


def source_values(source: str, days: float = asking.DAYS) -> list[dict]:
    """Every modifier that comes one way (a key of SOURCES), each tier apart, on each kind of item it was seen on, the dearest middle ask first: the numbers of modifier_values with
    "id", "affix" (the name a loot filter's HasExplicitMod matches), "side", "item_level" (its lowest) and "on" (the kind of item). One that no saved listing has comes last, with 0 listings."""
    if source not in SOURCES:
        raise asking.Unknown(f"no source {source!r}. Sources: {', '.join(f'{s} ({item_links.WAYS[s]})' for s in SOURCES)}")
    game, con = db.game(), records.connect("listings", "own-sales", *asking.KINDS)
    known = {r[0]: dict(zip(("id", "affix", "side", "item_level", "text"), r)) for r in game.execute(f"select id, affix, kind, item_level, text from modifier where {SOURCES[source]}")}
    ids = [i for i, in con.execute("select distinct s.base_id from listing_seen s join listing_mod m on m.save = s.save and m.line = s.line where m.came_from = ? and s.base_id is not null", (source,))]
    marks = ", ".join("?" * len(ids))
    kinds = dict(game.execute(f"select b.id, coalesce(c.name, b.class) from item_base b left join item_class c on c.class = b.class where b.id in ({marks})", ids))
    where_base = dict(con.execute(f"select listing_id, base_id from listing_seen where base_id in ({marks})", ids))
    listed, sold = _listed(f"s.base_id in ({marks})", ids, days), _sold(f"s.base_id in ({marks})", ids)
    seen: dict[tuple[str, str], tuple[list, list]] = defaultdict(lambda: ([], []))
    of_kind = defaultdict(list)
    for side, (table, rows) in enumerate((("listing_mod", listed), ("own_sale_mod", sold))):
        for r in rows:
            r["on"] = kinds[r["base_id"] if side else where_base[r["id"]]]
            r["mods"] = {i for i, in con.execute(f"select distinct modifier_id from {table} where save = ? and line = ? and came_from = ? and modifier_id is not null", (r["save"], r["line"], source))}
            for i in r["mods"] & set(known):
                seen[i, r["on"]][side].append(r)
            if not side:
                of_kind[r["on"]].append(r)
    out = [{**known[i], "on": on, "modifiers": [known[i]["text"]], **_row(having, [r for r in of_kind[on] if i not in r["mods"]], own)} for (i, on), (having, own) in seen.items()]
    out += [{**m, "on": None, "modifiers": [m["text"]], **_row([], [], [])} for i, m in known.items() if not any(i == j for j, _ in seen)]
    return sorted(out, key=lambda r: (-(r["middle"] or 0), r["listings"] == 0, r["affix"] or "", r["id"]))


# ---------------------------------------------------------------- the command
def show_tiers(rows: list[dict]) -> None:
    if not rows:
        print("no such modifier on this kind of item, in the tables or on a saved listing")
        return
    n = lambda x: "none saved" if not x["listings"] else f"{x['second']:,.2f} ({x['listings']})"   # noqa: E731
    print(f"{'alone':>16} {'beside others':>16} {'sold':>12}  tier")
    for r in rows:
        brought = f"{r['sold_middle']:,.2f} ({r['sold']})" if r["sold"] else ""
        print(f"{n(r['alone']):>16} {n(r['beside']):>16} {brought:>12}  {r['tier']}  {r['modifier']}{'  (Genesis Tree only)' if r['genesis_tree'] else ''}")
    print(f"Divines: the second cheapest ask, and on how many listings. Asks, not sales. {sum(not r['listings'] for r in rows)} of {len(rows)} tiers have no saved listing: nothing here prices those.")


def show_source(rows: list[dict], most: int) -> None:
    n = lambda x: "" if x is None else f"{x:,.2f}" if x < 100 else f"{x:,.0f}"   # noqa: E731
    priced = [r for r in rows if r["listings"]]
    print(f"{'listings':>8} {'second':>8} {'middle':>8} {'times':>6}  {'on':<14} {'affix':<24} {'level':>5}  what")
    for r in rows[:most]:
        print(f"{r['listings'] or '':>8} {n(r['second']):>8} {n(r['middle']):>8} {n(r['times']):>6}  {r['on'] or '':<14} {r['affix'] or '':<24} {r['item_level'] or '':>5}  {r['text'].replace(chr(10), ' / ')}")
    if len(rows) > most:
        print(f"... and {len(rows) - most} more (--show)")
    if priced:
        cheap = sum(r["cheapest_only"] for r in priced) / sum(r["listings"] for r in priced)
        print(f"{cheap:.0%} come from searches that read only the cheapest: go by \"second\"; \"middle\" is too low.")
        print(f"Asks in divines, never sales, seen {min(r['oldest'] for r in priced)} to {max(r['newest'] for r in priced)}. An item's other lines are in its price too; \"times\" compares with listings without the modifier in the same search.")
    print(f"{sum(not r['listings'] for r in rows)} modifiers are on no saved listing, which says nothing about their price.")


def show(rows: list[dict], most: int) -> None:
    if not rows:
        print(f"nothing on {LEAST} listings or more")
        return
    n = lambda x: "" if x is None else f"{x:,.2f}" if x < 100 else f"{x:,.0f}"   # noqa: E731
    print(f"{'listings':>8} {'second':>8} {'middle':>8} {'times':>6} {'in':>3}  {'sold':>4} {'brought':>8}  what")
    for r in rows[:most]:
        what = r["base"] if "base" in r else " + ".join(r["modifiers"])
        print(f"{r['listings']:>8} {n(r['second']):>8} {n(r['middle']):>8} {n(r['times']):>6} {r['compared_in'] or '':>3}  {r['sold'] or '':>4} {n(r['sold_middle']):>8}  {what}")
    if len(rows) > most:
        print(f"... and {len(rows) - most} more (--show)")
    cheap, total = sum(r["cheapest_only"] for r in rows), sum(r["listings"] for r in rows)
    print(f"Divines, seen {min(r['oldest'] for r in rows)} to {max(r['newest'] for r in rows)}. Asks, not sales; only \"sold\" and \"brought\" (the middle) are the owner's own sales.")
    print(f"{cheap / total:.0%} come from searches that read only the cheapest: go by \"second\", and by \"times\" (against listings without it in the same search; \"in\": how many searches). \"middle\" is too low.")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, said in (("mods", "every modifier on a base"), ("combos", "every combination on a base"), ("bases", "every base with these lines")):
        s = sub.add_parser(name, help=said)
        s.add_argument("lines" if name == "bases" else "base", nargs="+" if name == "bases" else None)
        if name != "bases":
            s.add_argument("--tiers", action="store_true", help="each tier apart")
        if name == "combos":
            s.add_argument("--size", type=int, default=2, help="modifiers in a combination, 1 to 4 (default 2)")
        s.add_argument("--least", type=int, default=LEAST, help=f"leave out what fewer listings have (default {LEAST})")
        s.add_argument("--days", type=float, default=asking.DAYS, help=f"leave out looks older than this (default {asking.DAYS})")
        s.add_argument("--show", type=int, default=PLACES, help=f"rows shown (default {PLACES})")
        s.add_argument("--json", action="store_true")
    s = sub.add_parser("tiers", help="every tier of a base's modifiers, also those without a listing")
    s.add_argument("base", help="a base, or a kind such as rings")
    s.add_argument("line", nargs="?", default="", help="part of the modifier's text")
    s.add_argument("--days", type=float, default=asking.DAYS, help=f"leave out looks older than this (default {asking.DAYS})")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("source", help="every modifier that comes one way, with its affix name")
    s.add_argument("source", choices=sorted(SOURCES))
    s.add_argument("--days", type=float, default=asking.DAYS, help=f"leave out looks older than this (default {asking.DAYS})")
    s.add_argument("--show", type=int, default=60, help="rows shown (default 60)")
    s.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        rows = tier_values(a.base, a.line, a.days) if a.cmd == "tiers" else source_values(a.source, a.days) if a.cmd == "source" else (
                base_values(a.lines, a.days, a.least) if a.cmd == "bases" else modifier_values(a.base, a.tiers, a.days, a.least) if a.cmd == "mods"
                else combination_values(a.base, a.size, a.tiers, a.days, a.least))
    except asking.Unknown as e:
        raise SystemExit(str(e)) from None
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    elif a.cmd == "tiers":
        show_tiers(rows)
    else:
        (show_source if a.cmd == "source" else show)(rows, a.show)
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
