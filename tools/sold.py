#!/usr/bin/env python3
"""What the owner's rares really sold for, with their modifiers, and how far below asking prices that was.

  python tools/sold.py add <history.json> [...]     the sales page as a booked visit saved it (trade_service.py result --out)
  python tools/sold.py add <item.txt> --price "18 divine" --time 2026-12-24T18:04Z [--asked "24 divine"]
        one item copied in game before it sold. Adding a sale twice is safe
  python tools/sold.py show
        each sale beside what the nearest listings asked at the time, the item_value.py answer given before it sold, and
        the middle share by kind of item

`python tools/item_value.py` and `listings.py value` use that share to say what an item sells for quickly. A sale is never guessed from a listing that
vanished: only the sales page or the owner says sold. The record stays in the private folder (sales/sold.jsonl), without buyers.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import timedelta
from pathlib import Path

import item_value
import listings
import paths
import price_match
import prices
import sales

AROUND = timedelta(days=2)   # listings read this close to a sale show what others asked then
FEWEST = 3                   # sales before any share is given


def compared() -> list[dict]:
    """Each sale with "div", its "pool", and "ask": the estimate of `listings.py value` from listings read around then, None when
    they can't tell."""
    known, bases, out = item_value.line_worth(), listings.bases(), []
    looks = [listings.comparable(i) for i in listings.saved(None) if i["div"] and i["base"] in bases]
    for r in sales.rated():
        at = prices.when(r["time"])
        near = price_match.match(r, [i for i in looks if bases[i["base"]] == r["pool"] and abs(i["time"] - at) <= AROUND and not sales.twin(r, i)], known)
        out.append({**r, "ask": None if near["nowhere"] else price_match.capped(price_match.estimate(near["near"]), near["better"])})
    return out


def shares(pool: str, rows: list[dict] | None = None) -> tuple[list[float], str] | None:
    """(what sales fetched as shares of the estimate, lowest first, and whose) for one kind of item, or for all gear together."""
    rows = [r for r in (compared() if rows is None else rows) if r["ask"] and r["div"]]
    own = [r for r in rows if r["pool"] == pool]
    of, whose = (own, f"of {pool}") if len(own) >= sales.ENOUGH else ([r for r in rows if not r["pool"].startswith("tablet")], "of all gear")
    return (sorted(r["div"] / r["ask"] for r in of), whose) if len(of) >= FEWEST else None


def cmd_add(a) -> None:
    have = {(r["id"], r["name"], r["time"]) for r in sales.saved()}
    new = []
    for file in map(Path, a.files):
        text = file.read_text(encoding="utf-8-sig")
        if file.suffix == ".json":
            new += sales.from_history(json.loads(text))
            continue
        if not (a.price and a.time):
            sys.exit("a copied item needs --price and --time")
        item, _ = listings.read_item(text)
        name = re.search(r"^Rarity: *Rare\s*\n(.+)", text, re.M)
        new.append({"id": "", "time": a.time, "name": name[1].strip() if name else "", "base": item["base"], "mods": item["mods"],
                    "stats": listings.shown_stats(text), "corrupted": item["corrupted"], "price": a.price, "asked": a.asked or ""})
    rows = {}
    for r in new:
        if not re.fullmatch(r"\d+(\.\d+)? [a-z][a-z-]*", r["price"]):
            sys.exit(f"price {r['price']!r} is not like '18 divine'")
        prices.when(r["time"])
        if (r["id"], r["name"], r["time"]) not in have:
            rows[r["id"], r["name"], r["time"]] = r
    if rows:
        path = paths.adding(sales.folder() / "sold.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values())
    print(f"{len(rows)} sales added, {len(new) - len(rows)} were already saved")


def told_before(sale: dict, values: list[dict]) -> str:
    """The last `item_value.py` answer for this item before it sold, with what the agent changed in it and why."""
    own = lambda m: sorted(listings.own_mods(m))  # noqa: E731
    got = [v for v in values if v["time"] <= sale["time"] and v["base"] == sale["base"] and own(v["mods"]) == own(sale["mods"])]
    if not got:
        return ""
    v = got[-1]
    said = [f"item_value.py said {v['estimate']:.1f}"] if v["estimate"] else []
    said += [f"{c['what']} set to {c['to']:g} ({c['why']})" for c in v["changed"]]
    said += [f"verdict {v['verdict']['divine']:g} ({v['verdict']['why']})"] if v["verdict"] else []
    return "; ".join(said)


def cmd_show(a) -> None:
    rows, values = compared(), item_value.recorded()
    for r in rows if a.all else [r for r in rows if r["ask"] or (r["div"] or 0) >= 1]:
        sold = "?" if r["div"] is None else f"{r['div']:.2f}"
        beside = f"like ones asked {r['ask']:.1f}, sold at {r['div'] / r['ask']:.0%}" if r["ask"] and r["div"] else "no like listings saved"
        print(f"{r['time'][5:16].replace('T', ' ')}  {sold:>6} div  {r['name']}, {r['base']}: {beside}")
        if before := told_before(r, values):
            print(f"{'':>13}{before}")
    told = [r for r in rows if r["ask"] and r["div"]]
    print(f"\n{len(rows)} rare sales, {len(told)} with like listings around then")
    for pool in sorted({r["pool"] for r in told}):
        found = [r["div"] / r["ask"] for r in told if r["pool"] == pool]
        print(f"  {pool}: {len(found)} sold at {min(found):.0%} to {max(found):.0%} of what like ones asked, middle {statistics.median(found):.0%}"
              + ("" if len(found) >= sales.ENOUGH else f" (under {sales.ENOUGH}, so not used alone)"))
    if got := shares("", rows):
        off = price_match.missed_by([(r["ask"], r["div"]) for r in told if not r["pool"].startswith("tablet")])
        print(f"  all gear: {len(got[0])}, middle {statistics.median(got[0]):.0%}; the estimate was off by {off}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("files", nargs="+")
    p.add_argument("--price"); p.add_argument("--time"); p.add_argument("--asked")
    p.set_defaults(run=cmd_add)
    p = sub.add_parser("show")
    p.add_argument("--all", action="store_true", help="also cheap sales without like listings")
    p.set_defaults(run=cmd_show)
    a = ap.parse_args()
    a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
