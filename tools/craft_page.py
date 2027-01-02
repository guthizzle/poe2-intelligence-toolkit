#!/usr/bin/env python3
"""Writes the saved crafts out for the Crafts section of the owner's app, because a page can't open a database itself.

  python tools/craft_page.py       write app/crafts.json.gz again (tools/craft.py find and tried do it too)
  python tools/craft_page.py --preview <craft id> ... --out <file.json.gz>    the same for crafts nobody has passed yet, for those who read the page before it is shown

The file is made from craft_run and the tables beside it, and from craft_try. Nothing is written there by hand, and nothing reads it back: an agent asks
tools/craft.py or get_crafts. A line of a place is [text, side, how it was made, locked, the least it may be to count, or empty when it doesn't help, and what it counts as]. Fields: `crafts` (as `craft.py best` ranks them, each with `buy`, `places` and `rests`) and `tries` (what real ones brought).
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import re
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft  # noqa: E402
import craft_batch  # noqa: E402
import craft_buyers  # noqa: E402
import craft_links  # noqa: E402
import craft_plan  # noqa: E402
import craft_rules
import craft_weapon  # noqa: E402
import craft_market as market  # noqa: E402
import craft_sim  # noqa: E402
import db  # noqa: E402
import listings  # noqa: E402
import metrics  # noqa: E402
import paths  # noqa: E402
import prices  # noqa: E402
import records  # noqa: E402
import route_finder  # noqa: E402
import trade_link  # noqa: E402
import value_model  # noqa: E402

FILE = "app", "crafts.json.gz"
MOST = 60          # crafts in the file
SAFE = 0.5         # the most to pay leaves this much of the profit, by the average and by the typical item
KEEP = {"id": "craft", "name": "name", "base": "base", "rarity": "start_rarity", "level": "item_level", "cost": "start_cost", "listed": "start_listed", "seen": "start_seen", "profit": "profit", "sure": "sure", "middle": "typical",
        "loses": "loses", "spent": "spent", "bad": "spent_bad", "worst": "spent_worst", "runs": "tries", "lost": "lost_bad", "pool": "buyers_pool", "sells": "sells_day", "day": "sure_day", "proof": "proof", "priced": "priced_at", "at": "at"}


def asked(div: float, chaos: float) -> dict:
    """A price as the game takes it: a whole number of one currency, never more than div."""
    return {"amount": math.floor(div), "unit": "divine"} if div >= 3 else {"amount": max(math.floor(div / chaos), 1), "unit": "chaos"} if div >= chaos else {"amount": 1, "unit": "exalted"}


def also(good: str) -> list[str]:
    """The lines that count as one good line at a place, each with the lowest numbers of its lowest tier."""
    return [re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", t) for t in good.partition(": ")[2].split(" | ")] if good.startswith(route_finder.ALSO + ": ") else []


def least(line: dict) -> str:
    """The line as a search asks for it: nine tenths of the example's roll, as the price was worked out for rolls like these, but never less than what still counts as good."""
    if line.get("floor"):
        return line["floor"]
    if "to Level of" in line["text"]:   # a level more or less is another item
        return line["text"]
    if line["good"].startswith(route_finder.ALSO + ": "):
        return next((t for t in also(line["good"]) if market.shape(t) == market.shape(line["text"].replace("\n", " / "))), line["text"])
    if line["good"].endswith(" or better"):
        return re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", line["good"][:-len(" or better")])
    rolls = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", line["text"])]
    if (enough := re.search(r", ([\d.]+) or more$", line["good"])) and rolls:   # two rolls count as their middle, here and on the trade site
        share = min(1.0, max(0.9, float(enough[1]) * len(rolls) / (sum(rolls) or 1)))
        return re.sub(r"\d+(?:\.\d+)?", lambda m: f"{math.floor(float(m[0]) * share) if share == 0.9 and '.' not in m[0] else min(float(m[0]), math.ceil(float(m[0]) * share * 10) / 10 if '.' in m[0] else math.ceil(float(m[0]) * share - 1e-6)):g}", line["text"])
    return re.sub(r"\d+(?:\.\d+)?", lambda m: str(math.floor(float(m[0]) * 0.9)), line["text"])


STRONG = {"dps": "damage per second", "es": "Energy Shield", "ar": "Armour", "ev": "Evasion"}
ENOUGH = 0.97      # of the example's damage or defence: what an item has to have to be bought or sold at the price shown


def strong(p: dict) -> dict[str, int]:
    """The least damage or defences the item has at a place, in round numbers."""
    return {k: math.floor(p[k] * ENOUGH / 5) * 5 for k in STRONG if p.get(k) and p[k] >= 20}


def rune(r: dict) -> str:
    """What goes into a finished item's free sockets before it is listed: its price counts on it. Nothing where the plan's own runes fill them: a focus with Astrid's Creativity in its one socket was told
    to take an iron rune too (2027-01-01)."""
    return route_finder.RUNE if quality(r) and len({p["use"] for p in r["places"] if p.get("use")} & openers()) < market.sockets(r["base"]) else ""


def quality(r: dict) -> str:
    """What brings a finished item to the 20% quality its price counts on."""
    if not any(p.get(k) for p in r["places"] for k in STRONG):
        return ""
    of = craft_sim.bases()[r["base"].lower()]["kind"]
    return "Arcanist's Etcher" if of in craft_rules.CASTER else "Blacksmith's Whetstone" if of in craft_rules.classes("weapon") else "Armourer's Scrap"


def weapon(r: dict) -> dict | None:
    """What the page needs to work out a weapon's damage from its lines, as the finder does: its own hit and attack rate, and what runes in all its sockets add."""
    base = craft_sim.bases().get(r["base"].lower()) or {}   # not base_property: its physical damage of a base that also hits with an element holds both together
    if not base.get("hit") or not base.get("rate") or not rune(r):
        return None
    adds, sockets = db.game().execute("select (select grants from socketable where name = ? and target = 'Martial Weapon'), c.sockets from item_base b join craft_class c on c.class = b.class where b.name = ?", (route_finder.RUNE, r["base"])).fetchone()
    return {"hit": base["hit"], "rate": round(base["rate"], 2), "runes": sum(map(float, re.findall(r"([\d.]+)% increased Physical Damage", adds or ""))) * sockets}


def an(name: str) -> str:
    return f"{'an' if name[0] in 'AEIOU' else 'a'} {name}"


def other(r: dict) -> str:
    """What desecrating, fracturing and other first steps would have made, for the page."""
    says = next((b["says"] for b in r["basis"] if b["what"] == craft.OTHER), "")
    return "With another first step, the profit per craft in div would be: " + says.partition(": ")[2].replace("anything else (", "others (the best of them: ") if says else ""


POLISH = re.compile(r"; then (?:about )?(\d+) (.+?)s (?:\(a guess\) )?to (\d+)% quality, so that \+3 counts as \+4 \(([\d.]+) div\)")


def polishing(r: dict) -> None:
    """The catalysts a finished item still needs, put on each place it is sold at: {"use", "times", "quality", "cost"}, and its price told before their cost. The page once left them out and
    called an amulet with +3 finished that sells as +4 (2027-01-01)."""
    price = {n: v + market.gold().get(n, 0) for n, v in craft_sim.material_prices()["div"].items()}
    for p in r["places"]:
        if not p["use"] and (m := POLISH.search(p["looks"] or "")):
            p["polish"] = {"use": m[2], "times": int(m[1]), "quality": int(m[3]), "cost": round(price[m[2]] * int(m[1]), 4) if m[2] in price else float(m[4])}
            p["sells"] += p["polish"]["cost"]


def quick(r: dict) -> str:
    """The side no step touches, where an essence on a full side is the only step: then nothing on that side matters, nor the item's level. Else ""."""
    first, *ends = r["places"]
    added = {x["side"] for p in ends for x in p["lines"] if x["made"] == "craft" and x["locked"]}
    if len(added) != 1 or any(p["use"] for p in ends) or not (first["use"] or "").startswith("Essence") or first["omens"]:
        return ""
    side = added.pop()
    return {"prefix": "suffix", "suffix": "prefix"}[side] if sum(x["side"] == side for x in first["lines"]) == 3 and not any(x["good"] and x["side"] == side for x in first["lines"]) else ""


HANDFUL = 5
SAME = 0.95   # of this base's price: less, and another base is another craft


@lru_cache(None)
def plain_bases(pool: str) -> tuple[str, ...]:
    """Bases of the slot without an implicit that changes how many modifiers they hold, and with enough saved listings to price them."""
    rows, shown = market.kept(pool), market.kept_shown()
    odd = {r["base"] for r in rows if "Modifier allowed" in shown.get(str(r["id"]), {}).get("mods", "")}
    return tuple(b for b, n in Counter(r["base"] for r in rows).items() if n >= market.THIN and b not in odd)


def bases(r: dict) -> list[str]:
    """The bases a quick craft works on alike: what comes out is worth at least as much there."""
    if not quick(r):
        return []
    model = market.learned(market.kept(r["pool"]))
    ends = [[x["text"].replace("\n", " / ") for x in p["lines"]] for p in r["places"] if not p["use"]]
    worth = lambda b: sum(model.estimate(market.item_value.prepared(b, l, market.price_match.features(l, {"quality": 20}), False)) for l in ends)  # noqa: E731
    own = worth(r["base"])
    return sorted(b for b in plain_bases(r["pool"]) if b != r["base"] and worth(b) >= SAME * own)


def on_sale(r: dict, names: list[str], most: float) -> list[float]:
    """What the starts of a quick craft asked in the last day, cheapest first, on any of its bases. None with a fractured line: makers disagree whether the essence works on those
    (crafting/crafting-methods), and most on sale have none."""
    other = quick(r)
    side = {"suffix": "P", "prefix": "S"}[other]
    want = [x["text"] for x in r["places"][0]["lines"] if x["good"]]
    rows = [x for x in market.kept_shown().values() if x["base"] in names and x["div"] and not x["gone"] and datetime.now(timezone.utc) - x["time"] < timedelta(days=1)]
    fits = lambda x: all(w in x["mods"] for w in want) and len(l := [m for m in x["mods"].split(" | ") if re.search(rf"\{{{side}\d+\}}$", m)]) == 3 and not re.search(r"(^|\| )[FC]:", x["mods"])  # noqa: E731
    return sorted(x["div"] for x in rows if fits(x) and x["div"] <= most)


def asks(r: dict) -> dict:
    """The start as a search asks for it: {"base" (empty: any of its slot), "mods", "not", "filters", "want": its lines, "strong"}."""
    first = r["places"][0]
    want = [x for x in first["lines"] if x["good"]]
    mods = [("fractured: " if x["locked"] else "") + text for x in want for text in re.split(r" / |\n", least(x))]
    least_ = strong(first) if r["start_rarity"] == "rare" else {}
    if r["start_rarity"] == "rare":   # how many lines of each side it holds decides what every step can hit
        for side in ("prefix", "suffix"):
            if side == quick(r):
                continue
            n = sum(x["side"] == side for x in first["lines"])
            mods.append(f"# {side.title()} Modifiers :: {n}:{n}")
    free = craft.free_of(r)
    return {"base": "" if anywhere(r) or r.get("bases") else r["base"], "mods": mods, "not": [x[1:-1] for x in free if x[0] == "“"], "want": want, "strong": least_, "filters": ["corrupted=no", "sanctified=no", *([] if quick(r) else [f"ilvl={r['item_level']}"]), *(f"{k}={v}:" for k, v in least_.items()),
            *(f"{name}=no" for word, name in (("fractured", "fractured_item"), ("desecrated", "desecrated"), ("crafted", "crafted")) if word in free or quick(r) and word != "desecrated")]}


def buy(r: dict, chaos: float) -> dict:
    """What to look for, the most to pay, and the search with both filled in. link is None where the trade site has no such line."""
    most, ask = asked(r["start_cost"] + SAFE * max(min(r["sure"], r["typical"]), 0), chaos), asks(r)
    args = [*([ask["base"]] if ask["base"] else ["--category", craft_links.category(r["base"])]), "--rarity", r["start_rarity"], "--max-price", f"{most['amount']} {most['unit']}"]
    for word, values in (("--filter", ask["filters"]), ("--mod", ask["mods"]), ("--not", ask["not"])):
        for v in values:
            args += [word, v]
    try:
        a = trade_link.parser().parse_args(args)
        a.league = trade_link.default_league()
        link = trade_link.link(trade_link.build(a)[0], a.league)
    except (trade_link.NotFound, OSError):
        link = None
    return {"most": most, "want": [least(x).replace("\n", " / ") + (" (locked)" if x["locked"] else "") for x in ask["want"]], "rest": craft.rest_of(r), "also": r.get("bases") or [], "free": quick(r), "none": craft.free_of(r), "any": anywhere(r), "link": link, "strong": [[v, STRONG[k]] for k, v in ask["strong"].items()]}


def one_floor(r: dict) -> None:
    """A line that was on the item from the start counts from the roll it was bought by, at every place. The places' own examples differ in rolls, and each made another low end:
    an item bought by the page's words then fitted none of the later places."""
    size = lambda t: sum(map(float, re.findall(r"\d+(?:\.\d+)?", t)))  # noqa: E731
    first = [x for x in r["places"][0]["lines"] if x["good"] and "to Level of" not in x["text"]]
    low = {(market.shape(x["text"]), x["good"]): re.sub(r"\d+", lambda m: str(max(min(1, int(m[0])), math.floor(int(m[0]) * ENOUGH))), x["text"]) if market.HITS.search(x["text"]) else least(x) for x in first if market.HITS.search(x["text"]) or not x["good"].endswith(" or better")}
    ranges = tiers(r["pool"])
    for x in (x for p in r["places"] for x in p["lines"]):
        floor = low.get((market.shape(x["text"]), x["good"]))
        if floor and size(x["text"]) >= size(floor):   # a line of that kind rolled later can be a lower one
            x["floor"], x["bought"] = floor, True   # and in no other words: "or Adds 77 to 115" beside it read like another base
        elif (x["good"] == route_finder.ALSO or x["good"] and x["made"] == "craft") and "to Level of" not in x["text"] and (tier := tier_floor(ranges, x["text"])):
            x["floor"] = tier


def tiers(pool: str) -> dict[str, list[tuple[list, str]]]:
    """The tiers each line can roll at: {its shape: [([(lowest, highest) of each number], the text with its lowest numbers)]}."""
    out: dict[str, list] = {}
    for m in craft_sim.pool(pool)["mods"]:
        low = re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", m["text"])
        out.setdefault(market.shape(low), []).append((market.spans(m["text"]), low))
    return out


def tier_floor(ranges: dict, text: str) -> str:
    """A line with the lowest numbers of the tier it rolled at. By nine tenths of an example's roll, two results of one step overlapped: "28 to 44 or better (under 29 to 44)"."""
    rolls = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]
    fit = [low for spans, low in ranges.get(market.shape(text), ()) if len(spans) == len(rolls) and all(a <= n <= b for n, (a, b) in zip(rolls, spans))]
    return max(fit, key=lambda t: sum(map(float, re.findall(r"\d+(?:\.\d+)?", t))), default="")


def give_up(r: dict, blocks: list[list[str]]) -> None:
    """Places with a fractured line that keeps the craft's own line off for good end there: the item is sold."""
    never = {shape for shape, off, _ in blocks if off in goal(r)}
    for p in r["places"][1:]:
        if p["use"] and (bad := next((x["text"] for x in p["lines"] if x["locked"] and {market.shape(x["text"]), market.shape(x["text"]).lstrip("+")} & never), None)):
            p |= {"dead": bad, "use": None, "omens": [], "marks": None, "to": [], "role": "miss", "worth": p["sells"]}


def good(p: dict) -> list[str]:
    return sorted(least(x).replace("\n", " / ") for x in p["lines"] if x["good"])


def sold(r: dict) -> dict | None:
    """The finished item most of the money comes from."""
    return max((p for p in r["places"] if not p["use"] and p["role"] == "sell"), key=lambda p: p["met"] * p["sells"], default=None)


def goal(r: dict) -> list[str]:
    """The lines the craft adds to what was bought, or all that count where it only rolls better ones."""
    end = sold(r)
    if not end:
        return []
    had = [x["good"] for x in r["places"][0]["lines"] if x["good"]]
    new = [x for x in end["lines"] if x["good"] and x["good"] not in had]
    return [least(x).replace("\n", " / ") for x in new] or good(end)


def title(r: dict) -> list[str]:
    """What at least half of the items sold have, +levels first. By the lines of the one dearest result a page promised what 4 items in 100 get."""
    ends = [p for p in r["places"] if not p["use"] and p["role"] == "sell"]
    met, line = Counter(), {}
    for p in sorted(ends, key=lambda p: -p["met"]):
        for x in {x["good"]: x for x in p["lines"] if x["good"] and not x["good"].startswith(route_finder.ALSO)}.values():
            met[x["good"]] += p["met"]
            line.setdefault(x["good"], least(x).replace("\n", " / "))
    out = sorted((line[g] for g, n in met.items() if 2 * n >= sum(p["met"] for p in ends)), key=lambda t: "to Level of" not in t)
    return [t.replace("+3 to Level", "+4 to Level") for t in out if "Maximum Quality" not in t] if ends and all(p.get("polish") for p in ends) else out


def each(p: dict) -> int:
    """How many of its material a step uses: one for each line it marks."""
    marks = p["marks"] or ""
    return max(1, marks.count("“") + sum(1 if n == "any" else int(n) for n in re.findall(r"(\d+|any) (?:prefix|suffix)", marks)))


def needs(r: dict, runs: int = 20000) -> dict:
    """The page's sums, all from the places it shows, so that they add up: "middle", "loses", "spent", "bad" and "brings", and what to have ready: {"list": [[material, how many on average, how many are enough 9 times out of 10, what one costs, how many 99 times out of 100]], "rounds": the same for reveals}. The chances of the plan, played out."""
    dice, at, seen = random.Random(1), {p["n"]: p for p in r["places"]}, []
    paid, brought = [], []
    for _ in range(runs):
        used, p, cost, end = {}, r["places"][0], r["start_cost"], 0.0
        while p and p["use"] and sum(used.values()) < 20_000:
            for name in (p["use"], *p["omens"]):
                used[name] = used.get(name, 0) + (each(p) if name == p["use"] else 1)
            cost += p["cost"] or 0
            to, end = [x for x in p["to"] if x[1] > 0], p["worth"]   # a result too rare to be saved counts as what the item was worth before
            p = at.get(dice.choices([n for n, _ in to], [c for _, c in to])[0]) if to else None
        if p and p.get("polish"):
            used[p["polish"]["use"]] = used.get(p["polish"]["use"], 0) + p["polish"]["times"]
            cost += p["polish"]["cost"]
        seen.append(used)
        paid.append(cost)
        brought.append(p["sells"] if p and not p["use"] else max(end, 0))
    net, paid_ = sorted(b - c for b, c in zip(brought, paid)), sorted(paid)
    money = {"middle": net[runs // 2], "loses": sum(x < 0 for x in net) / runs, "spent": statistics.fmean(paid), "bad": max(paid_[9 * runs // 10], r.get("spent_bad") or 0), "worst": paid_[99 * runs // 100], "lost": net[runs // 10], "brings": statistics.fmean(brought)}
    names = list(dict.fromkeys(n for u in seen for n in u))
    price = costs(r)
    rows = [[n, round(statistics.fmean(l := sorted(u.get(n, 0) for u in seen)), 1), l[9 * runs // 10], l[99 * runs // 100]] for n in names]
    return {"money": money, "list": [[*x[:3], price.get(x[0]), x[3]] for x in rows if x[0] != "Reveal" and x[1] >= 0.05], "rare": [[x[0], price.get(x[0])] for x in rows if x[0] != "Reveal" and x[1] < 0.05], "rounds": next((x[1:] for x in rows if x[0] == "Reveal"), None)}


def sums(r: dict, shown: dict) -> dict:
    """The figures at the top of the page. How often it loses and what is typical come from the crafts played with every single item: the page's places are averages of many
    items, and by them a craft that lost 18% of the time seemed to lose 8%. What it brings is the profit shown and what is spent: craft.brought_down makes the places come to that."""
    return shown | {"middle": r["typical"], "loses": r["loses"], "brings": r["sure"] + shown["spent"]}


def blocks(r: dict) -> list[list]:
    """[a line as its shape, the line it keeps off the item, whether only a fractured one does]: an essence or alloy takes the place of a loose line of its own group (crafting/essences, likely), a slam can't. for what the craft is after and what its alloys and essences add. An item can't have two lines of one group."""
    pool = craft_sim.pool(r["pool"])
    first = next((p for p in r["places"] if p["marks"]), None)   # before the rune is in, a reforge can't lock one of its lines
    runes = first and "socketed" not in (first["looks"] or "")
    groups: dict[str, set] = {}
    for m in pool["mods"]:
        groups.setdefault(market.shape(m["text"]), set()).update(m["groups"])
    rolled = {market.shape(m["text"]) for m in pool["mods"] if m["src"] == "roll"}
    after = [x["text"] for p in r["places"] for x in p["lines"] if x["made"] == "craft" and not x["good"]]
    out = {}
    for text in [*after, *(g.replace(" / ", "\n") for g in goal(r))]:
        mine = groups.get(market.shape(text), set())
        for shape, theirs in groups.items():
            if (shape in rolled or not runes) and shape != market.shape(text) and mine & theirs:
                out[shape.replace("\n", " / ")] = text.replace("\n", " / ")
    crafted = lambda t: all(x["made"] == "craft" for p in r["places"] for x in p["lines"] if market.shape(x["text"]) == market.shape(t.replace(" / ", "\n")))  # noqa: E731
    return [[shape, text, crafted(text)] for shape, text in out.items()]


def costs(r: dict) -> dict[str, float]:
    """What one of each material counted for in this run."""
    index = craft_sim.material_prices()["div"]
    now, out = {n: v + market.gold().get(n, 0) for n, v in index.items()}, {}
    for p in r["places"]:
        if p["use"] and p["cost"]:
            parts = {p["use"]: now.get(p["use"], 0) * each(p), **{o: now.get(o, 0) for o in p["omens"]}}
            for n in parts:
                out.setdefault(n, now.get(n, 0) * p["cost"] / (sum(parts.values()) or 1))
        elif p.get("polish"):
            out.setdefault(p["polish"]["use"], p["polish"]["cost"] / p["polish"]["times"])
    return out


FIXED = "Adds its own fixed line. A magic item becomes rare and keeps what it has; a rare one that is full first loses a line, of the same side when that side is full"


def wanted_by(r: dict) -> list[tuple[str, int]]:
    """Each line most of the sold items have, and how many characters of level 95 and more wear a rare of this kind with it."""
    row = craft_buyers.wearers(r["base"], r["pool"])
    if not row:
        return []
    worn, bare = {market.shape(records.plain(k)).lstrip("+"): n for k, n in row["lines"]}, lambda t: market.shape(t).lstrip("+")  # noqa: E731
    return [(re.sub(r"^\+?[\d.]+%? (to )?", "", re.sub(r"^Adds [\d.]+ to [\d.]+ ", "added ", t)), n) for t in title(r) if (n := worn.get(bare(t)))]


def on_ladder(r: dict) -> str:
    """How many characters of level 95 and more wear a rare of this kind, on this base, and with each line most of the sold items have: they are who may want a better one."""
    row = craft_buyers.wearers(r["base"], r["pool"])
    if not row:
        return ""
    has = wanted_by(r)
    base, a = row["base"], "" if row["kind"].endswith("s") else "a "
    return f"{row['all']:,} characters of level {row['level']} and more wear {a}rare {row['kind'].lower()} ({row['day']})" + (f", {base} of them {an(r['base'])}" if base else "") + (". Of all these, " + ", ".join(f"{n} have {t}" for t, n in has[:3]) + ", at any roll" if has else "") + "."


def on_base(r: dict) -> str:
    """The same for the top of the page: this base first, as the wearers of any other one aren't its buyers."""
    row = craft_buyers.wearers(r["base"], r["pool"])
    if not row:
        return ""
    a, names = "" if row["kind"].endswith("s") else "a ", {market.shape(records.plain(k)).lstrip("+"): n for k, n in row["lines"]}
    levels = next(((n, x) for x in title(r) if "to Level of" in x and (n := names.get(market.shape(x).lstrip("+")))), None)
    of = [*([f"{levels[0]:,} have {re.sub(r'^.*?to Level', '+levels', levels[1])}"] if levels else []), *([f"{row['base']:,} wear {an(r['base'])}"] if row["base"] else [])]
    return f"{row['all']:,} characters of level {row['level']} and more wear {a}rare {row['kind'].lower()}" + (": " + " and ".join(of) if of else "") + "."


def buyer(r: dict, short: bool = True) -> str:
    """Who would wear what it ends as, in one sentence for the top of the page."""
    slot, end = value_model.slot(r["pool"]), sold(r)
    if not end:
        return ""
    own = [re.sub(r"(% increased .*)\n.*Accuracy.*", r"\1", x["text"]) for x in end["lines"] if x["good"]]   # the accuracy beside it isn't what is paid for: with it the wearer of the very item missed the mark by a line
    want, read = craft_buyers.kinds(own), craft_buyers.worn(slot)
    like = [i for i in read if len(want & i["kinds"]) == len(want)] or [i for i in read if 3 * len(want & i["kinds"]) >= 2 * len(want) and not any("to level" in k for k in want - i["kinds"])]   # without the +levels it is another buyer's item
    if not like:
        said = "No top player whose gear was read wears one with all of these lines or most of them, so count on buyers below the top."
    else:
        import top_gear   # it reads craft.py
        players, some = len({(i["who"], i["ascendancy"], i["skill"]) for i in top_gear.top_player_gear()}), any(want - i["kinds"] for i in like)
        lacks = lambda i: " or ".join(sorted(re.sub(r"^adds # to # ", "added ", k).replace("# to level", "+ levels").replace("#% ", "").replace("# ", "") for k in want - i["kinds"]))  # noqa: E731
        said = f"of the {players} top players whose gear was read, {len(like)} wear{'s' if len(like) == 1 else ''} a rare one with {'most' if some else 'all'} of these lines: " + "; ".join(f"{i['who']} ({i['ascendancy']}, {i['skill'] or 'main skill not shown'}, {an(i['base'])}" + (f", without {lacks(i)}" if lacks(i) else "") + ")" for i in like[:3]) + (f"; and {len(like) - 3} more" if len(like) > 3 else "") + "."
        said = said[0].upper() + said[1:]
    if short:   # only what decides about the craft: the counts by line stand with where the numbers come from
        said = "No top player read wears one: count on buyers below the top." if not like else said
    said = " ".join(filter(None, (on_base(r) if short else on_ladder(r), said)))
    mine = next((b["says"] for b in r["basis"] if b["what"] == "own sales of what is aimed at"), "")
    if got := re.match(r"(\d+), on any base.*?: ([\d.]+) to ([\d.]+) divines, ([\d.]+) in the middle", mine):
        found = re.search(r"\((.*?)\)", mine)
        here = re.search(rf"(\d+) {re.escape(r['base'])}[,)]", mine)
        said += f" You sold {got[1]} like it for {got[2]} to {got[3]} div, {got[4]} in the middle ({found[1] if found else ''})."
    return said


def anywhere(r: dict) -> bool:
    """Whether the start was priced from other bases of its slot: then any of them will do, and the search asks for the slot."""
    return any(b["what"] == "start price" and "on other bases" in b["says"] for b in r["basis"])


def tells() -> dict[str, str]:
    """What each material and omen does, in the words of the crafting tables."""
    con = craft_rules.tables()
    return {n: t for n, t in [*con.execute("select name, effect from craft_material"), *con.execute("select name, effect from craft_omen"),
                              *((n, f"Goes into the item's rune socket. A rune already there is lost; an item without a socket needs an Artificer's Orb first. Only with it in can new lines be {o} ones too") for n, o in con.execute("select rune, opens from craft_opener"))]}


def opened(r: dict) -> str:
    """The line the craft is after that only comes with a rune in the socket."""
    if not any(p["use"] in openers() for p in r["places"]):
        return ""
    picks = craft_links.picks(r["base"])
    only = {market.shape(words.replace(" / ", "\n").replace("#", "1")) for side in ("prefix", "suffix") for words, source, _ in picks[side] if source == "rune"}
    return next((g for g in goal(r) if market.shape(g.replace(" / ", "\n")) in only), "")


def openers() -> set[str]:
    """Runes a plan puts in: an item without a socket needs one first."""
    return {n for n, in craft_rules.tables().execute("select rune from craft_opener")} | set(market.CHANGES.values())


def place(p: dict) -> dict:
    out = {"n": p["n"], "lines": [[x["text"].replace("\n", " / "), x["side"], x["made"], x["locked"], least(x).replace("\n", " / ") if x["good"] else "", "damage" if x.get("hit") else x["good"], [] if x.get("bought") else [t for t in also(x["good"]) if t != least(x)]] for x in p["lines"]], "role": p["role"], "others": p.get("others", []), "met": p["met"], "worth": p["worth"], "sells": p["sells"], "strong": [[v, STRONG[k]] for k, v in strong(p).items()], "power": [[round(p[k] / 5) * 5, STRONG[k]] for k in strong(p)]} | ({"dead": p["dead"].replace("\n", " / ")} if p.get("dead") else {}) | ({"rolled": p["rolled"]} if p.get("rolled") else {}) | ({"polish": p["polish"]} if p.get("polish") else {})
    return out | ({"use": p["use"], "omens": p["omens"], "marks": p["marks"] and p["marks"].replace("\n", " / "), "cost": p["cost"], "each": each(p), "to": p["to"], "times": round(p.get("times", 1), 1), **{k: p[k] for k in ("beside", "order") if p.get(k)}} if p["use"] else {})


def size(text: str) -> float:
    return sum(float(n) for n in re.findall(r"\d+(?:\.\d+)?", text))


def covers(f: dict, g: dict, over: bool = False) -> bool:
    """Whether an item at place f has all that one at place g has, each line as good or better, and as many lines on each side that count for nothing. A line with Accuracy counts as the same without.
    As many crafted ones too: a focus with its crafted line was sent on to an alloy, which needs that place, and one without the rune for a second to where it was in (2027-01-01).
    `over`: a line that f has beside g's good ones may be worth something too. It takes the room of a worthless one."""
    wanted = {market.shape(least(x).split("\n")[0].split(" / ")[0]) for x in g["lines"] if x["good"]}
    def sides(p: dict) -> dict:
        out: dict = {}
        for x in p["lines"]:
            words = least(x).split("\n")[0].split(" / ")[0] if x["good"] else ""
            words = "" if over and p is f and market.shape(words) not in wanted else words
            out.setdefault((x["side"], bool(x["locked"]), market.shape(words)), []).append(size(words))
        return {k: sorted(v) for k, v in out.items()}
    a, b = sides(f), sides(g)
    made = lambda p: sum(x["made"] == "craft" for x in p["lines"])  # noqa: E731
    rune = lambda p: (p.get("looks") or "").partition("socketed: ")[2]  # noqa: E731
    return made(f) == made(g) and rune(f) == rune(g) and a.keys() == b.keys() and all(len(a[k]) == len(b[k]) and (a[k] == b[k] if "to level of" in k[2].lower() else all(x >= y * 0.995 for x, y in zip(a[k], b[k]))) for k in b)


def chain(n: int, now: dict[int, int]):
    """The places one leads to by now, one after another. Worth rises at every step, so it ends."""
    while n in now:
        n = now[n]
        yield n


def joined(r: dict) -> None:
    """One next step for one item, however it came about. The finder meets a seldom item too few times to look further: a staff with a good line and a dud was "finished" at 12 div
    when the line came first, and worth 25 by one more step when the dud did. Such an end goes on as its twin does, and an end is never priced under a weaker one."""
    at = {p["n"]: p for p in r["places"]}
    ends, goes = [p for p in r["places"] if not p.get("use") and not p.get("dead")], [p for p in r["places"] if p.get("use") and p["use"] != "Reveal"]

    def later(p: dict) -> set[str]:
        seen, todo, used = set(), [p["n"]], set()
        while todo:
            if (n := todo.pop()) in at and n not in seen:
                seen.add(n)
                if at[n].get("use"):
                    used |= {at[n]["use"], *at[n]["omens"]}
                    todo += [m for m, _ in at[n]["to"]]
        return used

    bone = lambda p: any(x["made"] == "abyss" for x in p["lines"])   # noqa: E731
    now: dict[int, int] = {}
    priced = bool(r.get("pool")) and not r.get("weapon") and not any(p.get("rolled") for p in r["places"])
    shut = {shape.split(" / ")[0] for shape, _, locked in blocks(r) if not locked} if priced else set()
    for f in ends:
        # A seldom good line too: 20% more Spell Damage ended a focus at 2.5 div where a worthless line went on to 8.5, as the finder met it in one craft of sixty.
        over = priced and not any(market.shape(least(x).split("\n")[0].split(" / ")[0]) in shut for x in f["lines"] if x["good"])
        fit = [g for g in goes if g["worth"] > f["sells"] * 1.05 and (covers(f, g) or over and covers(f, g, True)) and not ((used := later(g)) & {"Reveal", "Omen of Light"} and bone(f) != bone(g))]
        if fit:
            now[f["n"]] = max(fit, key=lambda g: g["worth"])["n"]
    for f in goes[1:] if goes and goes[0] is r["places"][0] else goes:   # a better roll goes the way of the weaker one: 57 Spirit was to be annulled where 47 was kept, as the finder met it in one craft of a hundred (2027-01-01)
        fit = [g for g in goes if g is not f and g["worth"] > f["worth"] + 0.3 and covers(f, g) and not covers(g, f) and bone(f) == bone(g)]
        if fit:
            now[f["n"]] = max(fit, key=lambda g: g["worth"])["n"]
    now = {n: next(m for m in chain(n, now) if m not in now) for n in now}
    if not now:
        return
    for p in r["places"]:
        if p.get("use"):
            to: dict = {}
            for n, q in p["to"]:
                to[now.get(n, n)] = to.get(now.get(n, n), 0) + q
            p["to"] = sorted(([n, q] for n, q in to.items()), key=lambda x: -x[1])
    r["places"] = [p for p in r["places"] if p["n"] not in now]
    first, steps = r["places"][0]["n"], [p for p in r["places"] if p.get("use")]
    met = {p["n"]: float(p["n"] == first) for p in r["places"]}
    for _ in range(2000):
        new = {n: float(n == first) for n in met}
        for p in steps:
            for n, q in p["to"]:
                if n in new:
                    new[n] += met[p["n"]] * q
        if max(abs(new[n] - met[n]) for n in new) < 1e-7:
            break
        met = new
    for p in r["places"]:
        p["met"] = round(met[p["n"]], 4)


def either_side(r: dict) -> None:
    """A bone without an omen lands on a prefix or a suffix, and the item doesn't say which until it's revealed: two reveals of one item for whoever holds it. They become one, with one list in order of worth.
    The page followed the prefix's way for both, and then added a suffix to three (2027-01-01)."""
    at, seen = {p["n"]: p for p in r["places"]}, lambda p: sorted((x["text"], x["made"], x["locked"]) for x in p["lines"] if x["made"] != "abyss" or x["good"])   # noqa: E731
    for p in r["places"]:
        if not p.get("use") or p["use"] == "Reveal" or p.get("marks") or len(hidden := [[n, q] for n, q in p["to"] if n in at and at[n].get("use") == "Reveal" and at[n].get("order")]) < 2:
            continue
        kind = lambda n: [re.sub(r"[\d.]+", "#", str(x)) for x in seen(at[n])]   # noqa: E731
        (first, _), *rest = hidden
        for n, _ in rest:
            one, two = at[first], at[n]
            if n == first or kind(n) != kind(first) or any(n in [m for m, _ in x["to"]] for x in r["places"] if x.get("use") and x is not p):
                continue
            share = two["met"] / ((one["met"] + two["met"]) or 1)
            to: dict = {}
            for m, q, part in [(m, q, 1 - share) for m, q in one["to"]] + [(m, q, share) for m, q in two["to"]]:
                to[m] = to.get(m, 0) + q * part
            one["to"] = sorted(([m, q] for m, q in to.items()), key=lambda x: -x[1])
            one["worth"], one["met"] = one["worth"] * (1 - share) + two["worth"] * share, round(one["met"] + two["met"], 4)
            have = {x[0] for x in one["order"]}
            one["order"] = sorted(one["order"] + [x for x in two["order"] if x[0] not in have], key=lambda x: -max(v for _, v in x[1]))
            p["to"] = sorted([[m, sum(q for k, q in p["to"] if (first if k == n else k) == m)] for m in {first if k == n else k for k, _ in p["to"]}], key=lambda x: -x[1])
            r["places"] = [x for x in r["places"] if x is not two]


def rising(points: list[tuple[float, float, float]]) -> list[tuple[float, float]]:
    """[(damage, price, how often)] as one curve that never falls: neighbours the wrong way round come to their average."""
    runs: list[list[float]] = []   # damage, price, weight, all as averages of the run
    for d, v, w in sorted(points):
        runs.append([d, v, w])
        while len(runs) > 1 and runs[-2][1] >= runs[-1][1]:
            d2, v2, w2 = runs.pop()
            d1, v1, w1 = runs.pop()
            runs.append([(d1 * w1 + d2 * w2) / (w1 + w2), (v1 * w1 + v2 * w2) / (w1 + w2), w1 + w2])
    return [(d, v) for d, v, _ in runs]


def one_price(r: dict) -> None:
    """Every finished weapon at what its own damage brings, by one curve through all ends with the same +levels. Each end was priced by three examples: 735 damage per second stood at 31 div
    where 750 stood at 11. What it all brings stays what the played crafts brought, so the prices move together until the start is worth the same."""
    at, ends = {p["n"]: p for p in r["places"]}, [p for p in r["places"] if not p.get("use")]
    groups: dict = {}
    for p in ends:
        if p.get("dps") and not p.get("dead"):
            groups.setdefault(tuple(sorted(least(x) for x in p["lines"] if x["good"] and "to Level of" in x["text"])), []).append(p)
    first, was = r["places"][0], r["places"][0]["worth"]
    held = {market.shape(x["text"]): x for x in first["lines"] if x["good"] and re.match(r"Adds .* (Fire|Cold|Lightning) Damage$", x["text"])}
    for p in ends:   # an end met by another way too can have a low roll of the very line this item started with: no step here swaps it
        for x in p["lines"]:
            own = held.get(market.shape(x["text"]))
            if own and p.get("dps") and size(x["text"]) < size(least(own)) * 0.9:
                speed = sum(float(m[1]) for y in p["lines"] if (m := re.match(r"([\d.]+)% increased Attack Speed$", y["text"])))
                p["dps"] += (size(own["text"]) - size(x["text"])) / 2 * (1 + speed / 100) * weapon(r)["rate"]
                x.update({k: own[k] for k in ("text", "good", "floor", "bought") if k in own})
    at_ = {p["n"]: p for p in r["places"]}
    rest = {}   # what the results too rare to be saved bring, as the finder had it: counted as nothing, a step with a third of them was worth 17 div on the page and 27 in its own list of a reveal (2027-01-01)
    for p in r["places"]:
        if p.get("use") and (left := sum(q for n, q in p["to"] if n not in at_)) > 0.001:
            rest[p["n"]] = left, max((p["worth"] + (p["cost"] or 0) - sum(q * (at_[n]["worth"] if at_[n].get("use") else at_[n]["sells"]) for n, q in p["to"] if n in at_)) / left, 0.0)
    for l in groups.values():
        points = [(d, v, p["met"] / len(rolls) + 1e-6) for p in l for rolls in [p.get("rolled") or [(p["dps"], p["sells"])]] for d, v in rolls]
        if len(points) < 6:
            continue
        line = rising(points)

        def worth(d: float) -> float:
            i = next((i for i, (x, _) in enumerate(line) if x > d), len(line))
            if not 0 < i < len(line):
                return line[0][1] if not i else line[-1][1]
            (x, v), (x2, v2) = line[i - 1], line[i]
            return v + (v2 - v) * (d - x) / (x2 - x)
        for p in l:
            if p.get("rolled"):
                p["rolled"] = [[d, worth(d)] for d, _ in p["rolled"]]
                p["sells"] = sum(v for _, v in p["rolled"]) / len(p["rolled"])
            else:
                p["sells"] = worth(p["dps"])
            p["worth"] = p["sells"]
    steps, sold = [p for p in r["places"] if p.get("use")], [(p, p["sells"], p.get("rolled")) for p in ends]

    def settle() -> float:
        for _ in range(400):
            most = 0.0
            for p in reversed(steps):
                new = sum(q * (at[n]["worth"] if at[n].get("use") else at[n]["sells"]) for n, q in p["to"] if n in at) + rest.get(p["n"], (0, 0))[0] * rest.get(p["n"], (0, 0))[1] * share - (p["cost"] or 0)
                most, p["worth"] = max(most, abs(new - p["worth"])), new
            if most < 1e-6:
                break
        return first["worth"]

    cost, share = sum(p["cost"] * p["met"] for p in steps if p["cost"]), 1.0
    for _ in range(4):
        if (now := settle()) + cost > 0 and was + cost > 0:
            share *= (was + cost) / (now + cost)
        for p, v, rolls in sold:
            p["worth"] = p["sells"] = round(v * share, 4)
            if rolls:
                p["rolled"] = [[d, round(x * share, 2)] for d, x in rolls]
    settle()


def page(rows: list[dict], tries: list[dict], chaos: float) -> dict:
    crafts, left = [], []
    for r in rows:
        r = craft.route(r["id"]) | {k: r[k] for k in ("sure", "sure_day")}
        often = craft.rounds(r["places"])
        for p in r["places"]:
            p["times"] = often.get(p["n"], 1)
        one_floor(r)
        joined(r)
        others = craft.as_strong(r)
        for p in r["places"]:
            p["others"] = others.get(p["n"], [])
        said = {int(b["what"].rsplit(" ", 1)[1]): b["says"] for b in r["basis"] if b["what"].startswith(craft.BESIDE)}
        for p in r["places"]:
            if p.get("use") and p["n"] in said:
                p["beside"] = re.sub(r"brings about the same\.$", "brings about the same after its cost, so either will do: the one that costs less puts less at risk.", said[p["n"]])   # how runs of before 15:12 UTC, 2026-12-30 say it
        hits = {int(b["what"].rsplit(" ", 1)[1]): [[int(d), float(v)] for d, v in re.findall(r"(\d+) damage per second: ([\d.e+]+) div", b["says"])] for b in r["basis"] if b["what"].startswith(craft.ROLLED)}
        for p in r["places"]:
            if not p.get("use") and p["n"] in hits:
                fair = p["sells"] / (sum(v for _, v in hits[p["n"]]) / len(hits[p["n"]]))   # the page's own prices are brought down to the lower of two sums, or up to a weaker one's
                p["rolled"] = [[d, round(v * fair, 2)] for d, v in hits[p["n"]]]
        top = {p["n"]: p["rolled"][-1][1] for p in r["places"] if p.get("rolled")}
        one_price(r)
        polishing(r)
        r["bases"] = bases(r)
        if quick(r):   # bought without a fractured line, so the example has none either
            for x in (x for p in r["places"] for x in p["lines"] if not x["good"]):
                x["locked"] = 0
        listed = {int(b["what"].rsplit(" ", 1)[1]): b["says"].split(" | ") for b in r["basis"] if b["what"].startswith(craft.ORDER)}
        # The list of a reveal was saved at the finder's own prices, and every price of the page is brought down from those. A line you go on with is worth what its place is worth here: left
        # as it was saved, worthless lines stood above Spirit on a robe (2027-01-01).
        saved, now = {x["n"]: x for x in craft.asked("select n, use, worth, sells from craft_place where run = ?", (r["id"],))}, {p["n"]: p for p in r["places"]}
        ends = [now[n]["sells"] / x["sells"] for n, x in saved.items() if n in now and not x["use"] and not now[n].get("use") and x["sells"] > 0]
        brought = statistics.median([top[p["n"]] / hits[p["n"]][-1][1] for p in r["places"] if p.get("rolled")] or ends or [1.0])
        for p in r["places"]:
            if p["n"] in listed:
                onward = {} if r.get("weapon") or hits else {craft.plain(saved[n]["worth"]): now[n]["worth"] for n, _ in p["to"] if n in saved and saved[n]["use"] and now[n].get("use")}   # only where this reveal leads
                p["order"] = [[m[2], [[int(d), round(onward.get(v, float(v) * brought), 1)] for d, v in re.findall(r"(\d+)=([\d.e+]+)", m[3])], bool(m[1])] for x in listed[p["n"]] if (m := re.match(r"(~?)(.*): ((?:\d+=[\d.e+]+ ?)+)$", x))]
        if not (r.get("weapon") or hits):
            kept_out = {shape for shape, _, locked in blocks(r) if not locked}
            for p in r["places"]:   # a line that adds something comes before one that adds nothing: the plan goes on past both (named apart only from a fifth more)
                none = max((v for x in p.get("order") or () if x[2] and market.shape(x[0]) not in kept_out for _, v in x[1]), default=0)
                p |= {"order": [x if x[2] or market.shape(x[0]) in kept_out else [x[0], [[d, max(v, round(none * 1.25, 1))] for d, v in x[1]], False] for x in p["order"]]} if p.get("order") else {}
            either_side(r)
            for p in r["places"]:   # a worthless line that keeps out one still to come isn't as good as any other: 11% cast speed stood level with a resistance, and no alloy goes on beside it (2027-01-01)
                least_ = min((v for x in p.get("order") or () for _, v in x[1]), default=0)
                p |= {"order": [[x[0], [[d, least_] for d, _ in x[1]], False] if x[2] and market.shape(x[0]) in kept_out else x for x in p["order"]]} if p.get("order") else {}
        r["basis"] = [b for b in r["basis"] if not b["what"].startswith((craft.BESIDE, craft.ROLLED, craft.ORDER))]
        r["basis"] = [b | ({"what": "sanctifying at the end, not part of the plan"} if b["what"] == "a last step" else {}) for b in r["basis"]]
        for b in r["basis"]:   # a note to whoever searches, and on the page it named a step the plan doesn't have
            if b["what"] == craft.STOPS and (on := re.match(r"going on \((.*?)\) would bring ([\d.]+) after its cost instead of ([\d.]+)", b["says"])):
                b["says"] = f"a rough sum says {on[1]} on the best usual end, worth {on[3]} div, could bring {on[2]} after its cost. It wasn't tested, so the plan sells"
        if r["bases"] and len(seen := on_sale(r, [r["base"], *r["bases"]], r["start_cost"] + SAFE * max(min(r["sure"], r["typical"]), 0))) > r["start_listed"]:
            dearer = seen[min(HANDFUL, len(seen)) - 1] - r["start_cost"]   # what a handful of them costs, not the one cheapest
            r |= {k: r[k] + dearer for k in ("start_cost", "spent", "spent_bad", "spent_worst")} | {k: r[k] - dearer for k in ("sure", "typical", "lost_bad", "profit", "promised")}
            r |= {"start_listed": len(seen), "sure_day": r["sure"] * min(r["sells_day"], len(seen))}
            for b in r["basis"]:
                if b["what"] == "start price":
                    b["says"] = f"what the {min(HANDFUL, len(seen))} cheapest of {len(seen)} such amulets seen in the last day ask at most, on any of the bases named".replace("amulets", r["pool"])
        kept = blocks(r)
        give_up(r, kept)
        need = needs(r)
        need["money"] = sums(r, need["money"])
        need["last"] = [craft_sim.material_prices()["div"].get(n, 0) for n in (rune(r), quality(r))] if quality(r) else None
        crafts.append({k: r[v] for k, v in KEEP.items()} | {"spare": room if (room := craft_buyers.spare(r)) and not room["more"] else None} | {k: round(v, 4) for k, v in need.pop("money").items()} | {"length": craft.length(r), "uses": round((r["uses"] or 0) + sum(p["met"] * p["polish"]["times"] for p in r["places"] if p.get("polish"))), "third": None if r["proof"] == "sales" else round(craft.careful(r) - sum(p["met"] * p["polish"]["cost"] for p in r["places"] if p.get("polish")) / 3, 2), "together": craft.together(r), "buyer": buyer(r), "goal": goal(r), "title": title(r), "needs": need, "blocks": kept, "own": craft.paced(r), "here": not r["proof"] == "sales" or any(int(n) >= 5 for b in r["basis"] if b["what"] == "sale price" for n in re.findall(r"(\d+) own sales of this base", b["says"])) or bool(re.search(rf"\d+ {re.escape(r['base'])}[,)]", " ".join(b["says"] for b in r["basis"] if b["what"] == "own sales of what is aimed at"))), "backed": r["backed"], "opener": opened(r), "rune": rune(r), "quality": quality(r), "weapon": weapon(r), "buy": buy(r, chaos), "places": [place(p) | ({"free": quick(r)} if quick(r) else {}) for p in r["places"]], "rests": [[b["what"], b["basis"], b["says"]] for b in r["basis"] if b["what"] not in ("who wears one like it", craft.OTHER)] + ([["another first step", "worked out", o]] if (o := other(r)) else []) + ([["who wears one", "market", w]] if (w := buyer(r, short=False)) else [])})
        if craft_weapon.can(r):   # first: a saved plan goes by the finder's prices, which run high for these, and knows no batch
            crafts[-1] = craft_weapon.onto(crafts[-1], r, buy)
        elif craft_plan.has(r["id"]):
            crafts[-1] = craft_plan.onto(crafts[-1], r, buy)
        else:   # saved before plans were kept: the page can't look an item up in it
            crafts.pop()
            left.append(r["craft"])
    if left:
        print(f"left out, saved without the whole plan (python tools/craft.py find makes it anew): {', '.join(left)}", file=sys.stderr)
    says, used = tells(), {x for c in crafts for p in c["places"] if p.get("use") for x in (p["use"], *p["omens"])}
    return {"openers": sorted(openers()), "tells": {n: says.get(n) or (FIXED if re.search("Essence|Alloy|Liquid", n) else "") for n in used if n != "Reveal"}, "made": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "chaos": chaos, "crafts": sorted(crafts, key=lambda c: (c["proof"] == "guess", -c["sure"])), "tries": tries}


def packed(made: dict) -> bytes:
    return gzip.compress(json.dumps(made, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)


def write() -> Path:
    with metrics.step("write the app's crafts"):
        half = craft.best(most=MOST, state="page")
        made = page(craft.best(most=MOST) + half, craft.tries(), prices.Book().rate("c"))
        for c in made["crafts"]:
            if c["id"] in {r["craft"] for r in half}:
                c["checking"] = True   # the page says so beside it
        made["crafts"] = [c for c in made["crafts"] if not c.get("batch") or craft_batch.pays(c["batch"], c.get("uses"), craft_rules.goal("craft"))]   # a weapon's batch is worked out with its page: one under the bar isn't shown
        path = paths.private(*FILE)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(packed(made))
    metrics.count(crafts=len(made["crafts"]))
    return path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--preview", nargs="+", metavar="CRAFT", help="crafts that wait for their readers")
    p.add_argument("--out", type=Path, help="where --preview goes; never the app's own file")
    a = p.parse_args()
    if a.preview:
        if not a.out:
            raise SystemExit("--preview needs --out")
        rows = [r | {"sure": min(r["profit"], r["promised"] or 0), "sure_day": r["profit_day"] * min(r["profit"], r["promised"] or 0) / r["profit"]} for r in map(craft.route, a.preview)]   # one the finder holds back too: a reader may find more
        a.out.write_bytes(packed(page(rows, [], prices.Book().rate("c"))))
        print(f"{a.out}: {len(rows)} crafts")
        return 0
    path = write()
    print(f"{path}: {path.stat().st_size / 1000:.0f} KB")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
