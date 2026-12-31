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
from functools import lru_cache
from pathlib import Path

import accounts
import db
import listings
import paths
import price_match
import prices
import records
import trade_rows

ROOT = Path(__file__).resolve().parent.parent
AROUND = timedelta(days=2)   # listings read this close to a sale show what others asked then
ENOUGH = 10                  # sales of one kind before it gets its own share
FEWEST = 3                   # sales before any share is given


@lru_cache
def base_properties() -> dict[str, dict]:
    return {b["name"]: b["properties"] or {} for b in db.rows(ROOT / "data/item-bases/bases.jsonl")}


def worked_out(base: str, mods: list[str]) -> dict[str, float]:
    """Damage per second and defences at 20% quality from the base and the modifiers: the sales page doesn't show them."""
    p, lines = base_properties().get(base, {}), [ln.lower() for m in mods for ln in listings.split_mod(m)[1].split(" / ")]
    more = 1 + price_match.BASE_QUALITY / 100

    def total(pattern: str) -> float:
        found = [re.search(pattern, ln) for ln in lines]
        return sum(statistics.mean(float(x) for x in f.groups()) for f in found if f)

    out = {"quality": float(price_match.BASE_QUALITY)}
    if p.get("physical_damage_max"):
        speed = 1000 / p["attack_time"] * (1 + total(r"^([\d.]+)% increased attack speed$") / 100)
        own = price_match.base_hit(p)
        flat = own["physical"] + total(r"^adds ([\d.]+) to ([\d.]+) physical damage$")
        out["pdps"] = flat * more * (1 + total(r"^([\d.]+)% increased physical damage$") / 100) * speed
        out["edps"] = (own["elemental"] + total(r"^adds ([\d.]+) to ([\d.]+) (?:fire|cold|lightning) damage$")) * speed
    for key, name, field in (("es", "energy shield", "energy_shield"), ("ar", "armour", "armour"), ("ev", "evasion", "evasion")):
        if p.get(field):
            words = rf"(?=[a-z, ]*{name})(?:armour|evasion|energy shield)(?: rating)?(?:(?:,| and|, and) (?:evasion|energy shield)(?: rating)?)*$"
            out[key] = (p[field]["max"] + total(rf"^\+([\d.]+) to (?:maximum )?{name}(?: rating)?$")) * more * (1 + total(rf"^([\d.]+)% increased {words}") / 100)
    return {k: v for k, v in out.items() if v}


def from_history(reply: dict) -> list[dict]:
    """The rares of a sales page."""
    out = []
    for x in reply["result"]:
        item = x["item"]
        if x.get("league", prices.LEAGUE) != prices.LEAGUE or item.get("rarity", "").lower() != "rare" or item.get("baseType") not in listings.bases():
            continue
        shown = {k: float(v) for k, _, v in (s.partition("=") for s in item.get("stats", "").split()) if k in ("quality", "pdps", "edps", "es", "ar", "ev")}
        out.append({**({"stats": shown} if len(shown) > ("quality" in shown) else {}), "id": x["item_id"], "time": x["time"][:16] + "Z", "name": item.get("name", ""), "base": item["baseType"],
                    "mods": [mark + trade_rows.plain(m) for kind, mark in trade_rows.MOD_KINDS for m in item.get(f"{kind}Mods") or []],
                    "corrupted": bool(item.get("corrupted")), "account": accounts.of(x), "price": f"{x['price']['amount']:g} {x['price']['currency']}"})
    return out


def folder() -> Path:
    return prices.PRICES.parent / "sales"   # beside the prices, in the private folder


def kept(kind: str) -> dict[str, list[dict]]:
    """{file: its rows} of a kind of the records database that lies in sales/, or straight from the files when the prices are kept somewhere else."""
    if prices.PRICES == paths.prices():
        return {Path(save).name: rows for save, rows in records.by_save(kind).items()}
    return {path.name: rows for path, rows in records.read(kind, folder()).items()}


def every(visits: bool = False) -> list[dict]:
    """Every sale the owner's browsing saved, of any kind of item, as the sales page gives it, with its "account" (tools/accounts.py).
    visits: also those that booked visits read."""
    found = kept("own-sales")
    rows = [r for n in (("visits",) if visits else ()) + ("browsed",) for r in found.get(f"history.{n}.jsonl", ())]
    return sorted(accounts.settled(rows), key=lambda x: x["time"])


def seen() -> list[dict]:
    """The rares that sold, as visits and that day's notes had them (`add`)."""
    return [r for _, rows in sorted(kept("sales-seen").items()) for r in rows]


def saved() -> list[dict]:
    """Every sale of a rare once, oldest first: the same item at the same minute is one sale, whether a visit or the owner's browsing
    (tools/browsed.py) read it. One can also come from a copy of the item: the page's row is kept."""
    out: dict = {}
    rows = seen()
    rows += from_history({"result": every()})
    for r in sorted(rows, key=lambda r: bool(r["id"])):
        same = next((k for k, o in out.items() if not o["id"] and (o["name"], o["base"], o["price"]) == (r["name"], r["base"], r["price"])
                     and abs(prices.when(o["time"]) - prices.when(r["time"])) <= timedelta(hours=1)), None)
        key = r["id"] or r["name"], r["time"]
        old = out.pop(same or key, {})
        out[key] = {**r, "account": accounts.of(r), "asked": r.get("asked") or old.get("asked", "")}
    return sorted(out.values(), key=lambda r: r["time"])


def in_divines(price: str, at, book: prices.Book) -> float | None:
    amount, _, currency = price.partition(" ")
    if currency == "divine":
        return float(amount)
    rate = book.rate_at(listings.CURRENCY[currency], at) if currency in listings.CURRENCY else None
    return float(amount) * rate if rate else None


def ids() -> set[str]:
    """Listing ids of the items the owner sold or has for sale, on any account: never evidence of what others ask."""
    return {r["id"] for rows in kept("own-listings").values() for r in rows} | {r["id"] for r in saved() if r["id"]} | {x["item_id"] for x in every()}


def twin(sale: dict, listing: dict) -> bool:
    """The listing is the sold item itself, seen while it was up under an id the sale didn't keep."""
    own = lambda mods_: sorted(text for text in listings.own_mods(mods_))  # noqa: E731
    return sale["base"] == listing["base"] and own(sale["mods"]) == own(listing["mods"].split(" | "))


def compared() -> list[dict]:
    """Each sale with "div", its "pool", and "ask": the estimate of `listings.py value` from listings read around then, None when
    they can't tell."""
    book, out = prices.Book(), []
    looks = [listings.comparable(i) for i in listings.saved(None) if i["div"] and i["base"] in listings.bases()]
    for r in saved():
        at = prices.when(r["time"])
        pool = listings.bases()[r["base"]]
        stats = r.get("stats") or worked_out(r["base"], r["mods"])
        item = {"base": r["base"], "corrupted": r["corrupted"], "features": price_match.features(listings.own_mods(r["mods"]), stats)}
        near = price_match.match(item, [i for i in looks if listings.bases()[i["base"]] == pool and abs(i["time"] - at) <= AROUND
                                        and not twin(r, i)])
        ask = None if near["nowhere"] else price_match.capped(price_match.estimate(near["near"]), near["better"])
        out.append({**r, "div": in_divines(r["price"], at, book), "pool": pool, "ask": ask, "features": item["features"]})
    return out


def shares(pool: str, rows: list[dict] | None = None) -> tuple[list[float], str] | None:
    """(what sales fetched as shares of the estimate, lowest first, and whose) for one kind of item, or for all gear together."""
    rows = [r for r in (compared() if rows is None else rows) if r["ask"] and r["div"]]
    own = [r for r in rows if r["pool"] == pool]
    of, whose = (own, f"of {pool}") if len(own) >= ENOUGH else ([r for r in rows if not r["pool"].startswith("tablet")], "of all gear")
    return (sorted(r["div"] / r["ask"] for r in of), whose) if len(of) >= FEWEST else None


def cmd_add(a) -> None:
    have = {(r["id"], r["name"], r["time"]) for r in saved()}
    new = []
    for file in map(Path, a.files):
        text = file.read_text(encoding="utf-8-sig")
        if file.suffix == ".json":
            new += from_history(json.loads(text))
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
        path = paths.adding(folder() / "sold.jsonl")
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
    import item_value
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
              + ("" if len(found) >= ENOUGH else f" (under {ENOUGH}, so not used alone)"))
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
