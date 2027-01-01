"""Trade searches for half-finished items to craft on: what is for sale today, for every kind of item on equal terms.

A start with three or four good lines is a lucky find, so one saved two days ago is mostly gone. For each kind of item (the trade site's categories) this makes one
search: rare, not corrupted, a free prefix or suffix, and 3 of the lines that raise asks most, each at the middle roll of the saved listings that have it.
A weapon is asked for its damage and its +levels instead of its damage lines. --magic asks for magic ones instead, with two of those lines at a high roll, +levels and a
prefix where the kind has +levels: most saved magic listings are of a few kinds, so the others had no such start to compare. Nothing here says that a craft on it pays: the finder decides that (craft.py sweep) once
the listings are saved.

  python tools/craft_starts.py --craft <id> ...    whether the starts of these crafts can be bought today
  python tools/craft_starts.py --worn 4000         bases many wear and that hardly any saved listing covers: starts and finished ones
  python tools/craft_starts.py [--take 40] [--kind weapon.spear ...] [--magic]     prints the list as the booked searches read it (governance/trade-access.md)

It never opens the trade site. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft_links  # noqa: E402
import craft_market as market  # noqa: E402
import item_value  # noqa: E402
import line_worth  # noqa: E402
import listings  # noqa: E402

SEEN = 8         # listings a line needs before its worth says something
LINES = 10       # lines asked for, of which NEED have to be there
NEED = 3
DEAR = 20        # what the owner wants a craft to bring, about
TOP = 0.6        # a start is as strong as the best 4 in 10 of the saved listings of its kind
ROOM = "# Empty Modifiers :: 1:"   # a place free on either side. Asked for as a field of its own until 2027-01-01, which no search read: what came back were mostly finished items
MAIN = "dps", "es", "ar", "ev"


def search(kind: str, rows: list[dict], magic: bool = False) -> dict:
    """One kind of item's search."""
    known, values, words, pools = item_value.line_worth(), defaultdict(list), {}, Counter(r["pool"] for r in rows)
    for r in rows:
        for line, value in r["features"].items():
            values[line].append(value)
        for line, text in r["words"].items():
            words.setdefault(line, text)
    worth = lambda line: sum(known.surely(p, line) * n for p, n in pools.items()) / len(rows)  # noqa: E731
    levels = [k for k in values if line_worth.LEVELS.search(k) and len(values[k]) >= SEEN and k in words]
    rest = sorted((k for k in values if k in words and k not in levels and k not in MAIN and len(values[k]) >= SEEN and worth(k) > line_worth.PAYS), key=worth, reverse=True)
    ask = lambda line, at: f"{words[line].replace(' / ', chr(10)).split(chr(10))[0]} :: {statistics.quantiles(values[line], n=10)[at] :.4g}:"  # noqa: E731
    if magic:
        side, hits, shape = {}, defaultdict(list), market.shape
        for r in rows:
            for m in filter(None, r["mods"].split(" | ")):
                text, _, tag = m.rpartition(" {")
                side.setdefault(shape(text), tag[:1])
                if market.HITS.search(text) and text[1:2] != ":":   # not the fractured, desecrated or crafted ones: a weapon's damage lines are in its damage, so the model has no line of its own for them
                    hits[shape(text)].append((statistics.fmean(float(n) for n in re.findall(r"[\d.]+", text)), text))
        damage = [f"{text} :: {statistics.quantiles([n for n, _ in seen], n=10)[6]:.4g}:" for seen in hits.values() if len(seen) >= SEEN for text in [seen[0][1]]] if len(values["dps"]) > len(rows) / 2 else []
        other = [ask(k, 6) for k in rest if not levels or side.get(shape(words[k])) == "P"]   # +levels are a suffix, so what goes with them is a prefix
        any_ = [*(ask(k, 4) for k in levels), *damage, *other][:LINES]
        return {"id": f"start-magic-{kind.replace('.', '-')}", "decides": "what can be bought to craft on", "item": "", "category": kind, "rarity": "magic", "mods": [], "any": any_, "any_min": min(2, len(any_)),
                "filters": ["corrupted=no", "sanctified=no", "ilvl=80:"], "sort": "cheapest"}
    any_, filters, need = [ask(k, 4) for k in [*levels, *rest][:LINES]], [], NEED
    if len(values["dps"]) > len(rows) / 2:   # its damage lines are in its damage
        strong = [r["features"]["dps"] for r in rows if r["features"].get("dps") and any(k in r["features"] for k in levels)] or values["dps"]
        filters, need = [f"dps={sorted(strong)[int(len(strong) * TOP)] // 10 * 10:.0f}:"], 1
        any_ = [ask(k, 4) for k in levels] or any_
    return {"id": f"start-{kind.replace('.', '-')}", "decides": "what can be bought to craft on", "item": "", "category": kind, "rarity": "rare", "mods": [ROOM], "any": any_,
            "any_min": min(need, len(any_)), "filters": [*filters, "corrupted=no", "sanctified=no", "ilvl=80:"], "sort": "cheapest"}


def searches(take: int, kinds: list[str] = (), magic: bool = False) -> list[dict]:
    by = defaultdict(list)
    for r in item_value.saved(None):
        if not r["corrupted"] and r["pool"]:
            try:
                kind = craft_links.category(r["base"])
            except StopIteration:   # a base the crafting data doesn't have
                continue
            if kind and (not kinds or kind in kinds):
                by[kind].append(r)
    return [search(k, rows, magic) | {"take": take} for k, rows in sorted(by.items()) if len(rows) >= market.ENOUGH]


def best_bases(take: int, kinds: list[str] = (), most: int = 1, rare: bool = False) -> list[dict]:
    """The magic searches once more (or the rare ones, with two lines that count instead of three: half-finished ones of a base people want), for the `most` bases of each kind with the most saved rares at DEAR divines or more: a search of the whole kind, cheapest first, is full of bases nobody wants finished."""
    dear = defaultdict(Counter)
    for r in item_value.saved(None):
        if r["div"] >= DEAR and r["base"]:
            try:
                dear[craft_links.category(r["base"])][r["base"]] += 1
            except StopIteration:
                continue
    return [s | {"id": f"{s['id']}-{base.lower().replace(' ', '-')}", "item": base, "any_min": min(2, s["any_min"])} for s in searches(take, kinds, not rare) for base, _ in dear[s["category"]].most_common(most)]


def worn_bases(take: int, least: int, few: int = 20, days: int = 3) -> list[dict]:
    """Half-finished and finished rares of every base that at least so many characters of the ladder wear and that fewer than `few` half-finished listings of the last days are saved of. Which bases have saved
    listings comes from what was searched before, so a list made from those never finds a new one (2027-01-01: body armours and boots worn by 6,000 to 10,000 had none of this week)."""
    import craft_buyers
    import top_gear
    since, by, fresh, seen, pools, worn = datetime.now(timezone.utc) - timedelta(days=days), defaultdict(list), Counter(), Counter(r["base"] for r in item_value.saved(None)), listings.bases(), {}
    for r in item_value.saved(None):
        if not r["corrupted"] and r["pool"]:
            by[r["pool"]].append(r)
            fresh[r["base"]] += r["time"] >= since and sum(x["side"] in ("prefix", "suffix") for x in market.lines(r)) < 6
    for row in top_gear.newest("worn", top_gear.captures())[1]:
        if not row["base"]:
            for base, n in row.get("bases") or []:
                worn[base] = max(n, worn.get(base, 0))
    out = []
    for base, n in sorted(worn.items(), key=lambda x: -x[1]):
        rows = by[pools.get(base, "")]
        if n < least or fresh[base] >= few or len(rows) < market.ENOUGH:
            continue
        s, name = search(craft_links.category(base), rows), base.lower().replace(" ", "-").replace("'", "")
        s |= {"item": base, "category": "", "take": take}
        out.append(s | {"id": f"worn-start-{name}", "any_min": min(2 if len(s["any"]) > 3 else 1, s["any_min"]), "min_div": 1, "decides": f"what of {base}, worn by {n:,}, can be bought to craft on"})
        if seen[base] < 3 * few:
            out.append(s | {"mods": [], "id": f"worn-finished-{name}", "min_div": 10, "decides": f"what finished {base} ask, worn by {n:,}"})
    return out


def of_crafts(names: list[str], take: int = 10) -> list[dict]:
    """The starts of these saved crafts: whether one can be bought today, and for what."""
    import craft
    import craft_page
    out = []
    for name in names:
        r = craft.route(name)
        craft_page.one_floor(r)
        ask = craft_page.asks(r)
        out.append({"id": f"start-of-{name}"[:90], "decides": "whether the start of this craft can be bought today", "item": ask["base"], **({} if ask["base"] else {"category": craft_links.category(r["base"])}), "rarity": r["start_rarity"],
                    "mods": ask["mods"], "no": ask["not"], "filters": [*(f if ":" in f or "=no" in f else f + ":" for f in ask["filters"]), *([] if "sanctified=no" in ask["filters"] else ["sanctified=no"])], "sort": "cheapest", "take": take})
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--take", type=int, default=40, help="listings to read of each")
    p.add_argument("--kind", nargs="+", default=[], help="only these of the trade site's categories")
    p.add_argument("--magic", action="store_true", help="magic items with two good lines instead of rare ones")
    p.add_argument("--best", type=int, metavar="N", help="magic items, but only of the N bases of each kind that most often ask 20 div or more finished")
    p.add_argument("--rare", action="store_true", help="with --best: rare ones with two lines that count, instead of magic ones")
    p.add_argument("--craft", nargs="+", default=[], help="only the starts of these saved crafts, 10 listings each")
    p.add_argument("--worn", type=int, metavar="N", help="starts and finished ones of every base at least N characters wear and that few listings of the last three days are saved of")
    a = p.parse_args()
    print(json.dumps(worn_bases(a.take, a.worn) if a.worn else of_crafts(a.craft) if a.craft else best_bases(a.take, a.kind, a.best, a.rare) if a.best else searches(a.take, a.kind, a.magic), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
