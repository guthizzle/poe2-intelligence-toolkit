#!/usr/bin/env python3
"""The owner's sales history: merge new pulls without duplicates and show what sells.

  python projects/profit-crafting/sales.py merge <history.json> <new-pull.json>
  python projects/profit-crafting/sales.py summary <history.json>
  python projects/profit-crafting/sales.py trends <history.json>
        by day, by hour and by item in divines, each with its number of sales, and the last pull against the ones before

The history file lives in the workspace (workspace/profit-crafting/sales-history.json).
A new pull is the JSON the trade site's own history page receives, or a list of
rows already in the history's shape; see README.md. Only the sale time, the item
and the price are kept, so a pull that carries anything about a buyer loses it here.
Stdlib only.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import listings  # noqa: E402
import prices  # noqa: E402

RATES = {"divine": None, "chaos": "currency/Chaos Orb", "exalted": "currency/Exalted Orb"}
ENOUGH = 10  # fewer sales than this and a median says little

TAG = re.compile(r"\[([^\]|]*\|)?([^\]]*)\]")


def clean(mod) -> str:
    return TAG.sub(r"\2", mod["description"] if isinstance(mod, dict) else mod)


def row(x: dict) -> dict:
    if "sold" in x:
        return x
    it = x["item"]
    out = {"sold": x["time"].replace("+00:00", "Z"), "item_id": x["item_id"][:16], "rarity": it.get("rarity"),
           "base": it.get("baseType"), "ilvl": it.get("ilvl"), "price": x["price"]["amount"],
           "currency": x["price"]["currency"], "mods": [clean(m) for m in it.get("explicitMods", [])]}
    if it.get("rarity") == "Unique":
        out["name"] = it.get("name")
    if it.get("corrupted"):
        out["corrupted"] = True
    return out


def merge(path: Path, new: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    pull = json.loads(new.read_text(encoding="utf-8"))
    pull = pull.get("result") or pull.get("sales") if isinstance(pull, dict) else pull
    # One item can sell again later, so the sale time is part of the key.
    have = {(s["item_id"], s["sold"]) for s in data["sales"]}
    fresh = [r for r in map(row, pull) if (r["item_id"], r["sold"]) not in have]
    at = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}"
    for r in fresh:
        r["pull"] = at
    # The site shows the last 100 only: with no overlap, sales between the two pulls may be missing.
    if data["sales"] and pull and len(fresh) == len(pull):
        print("WARNING: no sale in common with the last pull, so some sales in between may be lost")
    data.setdefault("pulls", [data.get("pulled", "")]).append(at)
    data["sales"] = sorted(data["sales"] + fresh, key=lambda s: s["sold"], reverse=True)
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"{len(fresh)} new sales, {len(data['sales'])} in all")


def summary(path: Path) -> None:
    groups: dict[tuple, list] = defaultdict(list)
    for s in json.loads(path.read_text(encoding="utf-8"))["sales"]:
        mods = " ".join(s["mods"])
        kind = ("additional random Modifier" if "additional random Modifier" in mods
                else "Effectiveness" if "increased Effectiveness" in mods else "other")
        groups[(s["base"], kind if "Tablet" in s["base"] else "", s["currency"])].append(s["price"])
    for (base, kind, cur), p in sorted(groups.items(), key=lambda g: -sum(g[1])):
        print(f"{base:20}{kind:28}{len(p):4} sold  median {statistics.median(p):g}  mean {statistics.mean(p):.1f}  best {max(p):g} {cur}")


def kind(s: dict) -> str:
    """What a buyer was after, as far as the item shows it."""
    mods = " ".join(s["mods"])
    if "Tablet" in s["base"]:
        return s["base"] + (", random modifier" if "additional random Modifier" in mods
                            else ", effectiveness" if "increased Effectiveness" in mods else ", other")
    return s.get("name") or f"{s['base']} ({s['rarity']})"


def line(name: str, worth: list[float]) -> str:
    few = "" if len(worth) >= ENOUGH else "  few sales"
    return (f"  {name:42}{len(worth):4} sold  middle {statistics.median(worth):7.3f}  best {max(worth):7.2f}"
            f"  total {sum(worth):7.2f} div{few}")


def trends(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    sales, books, left_out = [], {}, Counter()
    for s in data["sales"]:
        if s["currency"] not in RATES:
            left_out[s["currency"]] += 1
            continue
        at = datetime.fromisoformat(s["sold"])
        # The rate of that day; before the first snapshot, the oldest there is.
        book = books.setdefault(at.date(), prices.Book(max(at.replace(hour=23, minute=59), OLDEST)))
        key = RATES[s["currency"]]
        sales.append({**s, "at": at, "div": s["price"] * (book.price(key) if key else 1)})
    if not sales:
        sys.exit("no sales")
    print(f"{len(sales)} sales, {sales[-1]['sold']} to {sales[0]['sold']}, in divines at each day's rate")
    if left_out:
        print(f"left out, no rate: {dict(left_out)}")
    for title, of in (("day", lambda s: s["sold"][:10]), ("hour of the day (UTC)", lambda s: s["sold"][11:13]), ("item", kind)):
        groups = defaultdict(list)
        for s in sales:
            groups[of(s)].append(s["div"])
        order = sorted(groups, key=lambda k: -sum(groups[k])) if title == "item" else sorted(groups)
        print(f"\nby {title}")
        print("\n".join(line(k, groups[k]) for k in order))
    last = max((s.get("pull", "") for s in sales), default="")
    if last:
        print("\nthe last pull against everything before it")
        for k in sorted({kind(s) for s in sales if s.get("pull") == last}):
            new = [s["div"] for s in sales if kind(s) == k and s.get("pull") == last]
            old = [s["div"] for s in sales if kind(s) == k and s.get("pull") != last]
            print(line(k, new) + (f"  before: middle {statistics.median(old):.3f} from {len(old)}" if old else "  first seen"))
    # The history has no listing time. A sold item can have been read on the market first, and then it is known.
    listed = {r["id"][:16]: r["listed"] for r in listings.saved_rows() if r["listed"]}
    known = [(s, listed[s["item_id"]]) for s in sales if s["item_id"] in listed]
    print(f"\ntime from listing to sale: known for {len(known)} of {len(sales)} sales")
    for s, up in known:
        print(f"  {kind(s)}: {(s['at'] - datetime.fromisoformat(up)) / timedelta(hours=1):.1f} hours at {s['div']:.2f} div")


OLDEST = min(prices.captured(p) for p in prices.PRICES.glob("20*") if (p / "prices.tsv").exists())

if __name__ == "__main__":
    import toolkit
    with toolkit.logged():
        if len(sys.argv) == 4 and sys.argv[1] == "merge":
            merge(Path(sys.argv[2]), Path(sys.argv[3]))
        elif len(sys.argv) == 3 and sys.argv[1] == "summary":
            summary(Path(sys.argv[2]))
        elif len(sys.argv) == 3 and sys.argv[1] == "trends":
            trends(Path(sys.argv[2]))
        else:
            sys.exit(__doc__)
