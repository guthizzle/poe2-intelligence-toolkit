#!/usr/bin/env python3
"""What everything in a loadout costs: every item, jewel, rune, anoint and support gem, each with a price or "unknown", and the sum.

  python tools/set_price.py <build.xml> [--loadout "<name>"]          the whole set; what the player owns counts as 0
  python tools/set_price.py <build.xml> --not-owned                   what somebody without any of it would pay
  python tools/set_price.py <build.xml> --price "Ring 1=40" [--json]  a price you know better, in divines

A rare's price is item_value.py's, which reads asks: the range beside it says how far off ones like it were. Uniques, runes and gems have the saved
market price, a unique's for any roll. Gem levels, quality, corruptions on uniques and skill gems themselves aren't priced, and it says so. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_build  # noqa: E402
import obtainable  # noqa: E402
import prices  # noqa: E402
import try_out  # noqa: E402
import unique_copies  # noqa: E402
import upgrades  # noqa: E402
from pob_headless import Pob  # noqa: E402

ANOINT = re.compile(r"Allocates (.+?)(?: \(enchant\))?$")


def rare(raw: str, pob: Pob | None) -> dict:
    """item_value.py's price of a rare or magic item, without its runes and anoint: they have a price of their own."""
    head, implicits, body = upgrades.split(raw)
    plain = upgrades.join([x for x in head if not x.startswith("Rune:")], [x for x in implicits if "{rune}" not in x and not ANOINT.search(x)], body)
    got = upgrades.reckon(plain, tuple(pob.weapon_damage(plain)) if pob else ())
    return {"div": got["divine"], "low": got["low"], "high": got["high"]} if got else {"div": None}


def parts(slot: str, raw: str, book: upgrades.Upgrades, pob: Pob | None, mine: bool = True) -> list[dict]:
    """What one worn item is made of, each {"slot", "what", "div": None when unknown, "low" and "high" of a rare}."""
    head, implicits, _ = upgrades.split(raw)
    step = upgrades.item_step(slot, raw)
    if step.kind == "unique":
        paid = obtainable.dearest(book.book, step.name, mine=mine, raw=raw)
        first = {"div": 0.0, "owned": True} if paid and paid[1].startswith("owned") else {"div": paid[0] if paid else None}
        if not paid and unique_copies.legacies(raw):
            first["why"] = unique_copies.ask(raw)[1]
    elif step.kind == "rare":
        first = rare(raw, pob)
    else:   # a plain flask, a magic charm, a socketed coin: item_value.py knows rares only
        key = next((k for k in book.book.rows if k.endswith("/" + step.name.lower())), None)
        first = {"div": book.book.price(key)} if key else {"div": None, "plain": True}
    out = [{"slot": slot, "what": upgrades.called(raw), **first}]
    asked = [upgrades.Step("rune", slot, x[6:], name=x[6:]) for x in head if x.startswith("Rune: ") and x != "Rune: None"]
    asked += [upgrades.Step("anoint", slot, m[0], name=m[1]) for x in implicits if (m := ANOINT.search(upgrades.plain(x)))]
    return out + [{"slot": slot, "what": s.says, "div": 0.0 if first.get("owned") else book.cost(s)[0]} for s in asked]


def whole(x: dict, told: list[tuple[str, float]] = (), mine: bool = True) -> list[dict]:
    """Every part of a loadout as make_build.plan_of() gives it, with its price."""
    book = upgrades.Upgrades.__new__(upgrades.Upgrades)
    book.told_prices, book.book = [], prices.Book()
    worn = {**x["items"], **{f"Jewel {n}": raw for n, raw in x["jewels"].items()}}
    out: list[dict] = []
    with Pob() as pob:
        for slot, raw in worn.items():
            if raw.strip():
                out += parts(slot, raw, book, pob if slot.startswith("Weapon") else None, mine)
    for g in x["skills"]:
        main, *supports = [upgrades.gem_name({"gems": [m]}) for m in g["gems"]]
        out += [{"slot": main, "what": n, "div": book.cost(upgrades.Step("support", main, n, name=n))[0]} for n in supports]
    for words, div in told:
        if not (hit := [r for r in out if words in f"{r['slot']}: {r['what']}".lower()]):
            raise make_build.BadPlan(f"--price: nothing here is called {words!r}")
        hit[0] |= {"div": div, "told": True}
        hit[0].pop("low", None)
    return out


def words(r: dict) -> str:
    if r["div"] is None:
        return "unknown, but it is no rare or unique" if r.get("plain") else f"unknown: {r['why']}" if "why" in r else "unknown"
    said = f"{r['div']:.3g} div"
    return said + (f" ({r['low']:.3g} to {r['high']:.3g})" if "low" in r else " (yours to say)" if r.get("told") else " (owned)" if r.get("owned") else "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", help="can be left out when the file has only one")
    ap.add_argument("--not-owned", action="store_true", help="price what the player owns as well")
    ap.add_argument("--price", action="append", default=[], help='"words of the piece=divines", for one you know better')
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if odd := [p for p in a.price if not re.fullmatch(r".+=\s*\d+(\.\d+)?\s*", p)]:
        ap.error(f'--price takes words of a piece, "=" and divines: {odd[0]}')
    try:
        x = try_out.one_loadout(a.build, a.loadout)["loadouts"][0]
        rows = whole(x, [(w.strip().lower(), float(n)) for w, _, n in (p.rpartition("=") for p in a.price)], not a.not_owned)
    except (make_build.BadPlan, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    known = sum(r["div"] for r in rows if r["div"] is not None)
    low, high = (sum(r.get(k, r["div"]) for r in rows if r["div"] is not None) for k in ("low", "high"))
    missing = [r for r in rows if r["div"] is None]
    if a.json:
        print(json.dumps({"loadout": x["name"], "divines": round(known, 2), "low": round(low, 2), "high": round(high, 2), "unknown": len(missing), "parts": rows}, indent=1))
        return 0
    print(f"{x['name']}: {known:,.0f} div for what has a price ({low:,.0f} to {high:,.0f})" + (f", {len(missing)} without one" if missing else ""))
    shown = [r for r in rows if r["div"] is None or r["div"] >= 0.1 or "low" in r or r.get("owned")]
    for r in sorted(shown, key=lambda r: -(r["div"] if r["div"] is not None else float("inf"))):
        print(f"  {r['slot']}: {r['what']}: {words(r)}")
    if left := len(rows) - len(shown):
        print(f"  {left} more under 0.1 div each")
    print("Asks, not sales. Not in it: skill gems, their levels and quality, and what a unique's corruption or good roll adds.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
