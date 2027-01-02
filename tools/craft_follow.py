#!/usr/bin/env python3
"""Plays a craft hundreds of times by doing exactly what its page in the app says, and tells where the page is wrong. Run it before anyone reads the page.

    python tools/craft_follow.py <craft id> [--tries 200] [--page file.json.gz] [--careless]

Every step is read from the page's own words and done to a real item by the game's rules (projects/craft-planner/follow.js), once by pasting each result into the page and once by pressing
the result that fits. Every item met on the way is priced as the finder prices it. It fails when: a result has no instruction, or two that lead to different steps; a step can't be done, or names
a line the item doesn't have; the page goes on with an item that sells for more now, sells one that
another step of the plan would improve, or takes the worse line of a reveal; the price it says is far from what the item brings; weaker items ask more than that price and the
page doesn't say so; or the crafts together make less than the page promises.
Several made at once are then played carelessly for a minute (fuzz.js): pasted from any screen, mixed up, pressed and undone at random. --careless does only that."""
from __future__ import annotations

import argparse
import gzip
import itertools
import json
import math
import random
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import craft
import craft_market as market
import craft_page
import craft_sim
import craft_weapon
import prices
import route_finder

FOLLOW = Path(__file__).resolve().parents[1] / "projects" / "craft-planner" / "follow.js"
ROLLS = 0.05     # of the profit: items alike but for their rolls share one price, and two halves of the listings differ by far more than this on them
SECONDS = 50     # of careless playing
SMALL = 0.05     # div a craft: less than that is a fault of no craft
WALK = FOLLOW.with_name("plan_follow.js")
LITTLE = 0.02    # of the profit the page promises: a worse choice that costs less than this is only named. What the page says of an item stands for many, and their prices differ by more
DEAR, OFTEN = 10, 0.001   # a wrong choice at a reveal that loses so many div is a fault when it comes up in one craft of a thousand, however little it costs on average. Less than that is within what the prices of two weapons with other lines can differ by
REVEAL = "the page's list takes a worse line of a reveal"
WORTH = 1.25     # so many times better, and a divine: what counts as a better choice, as a price is no surer than that


def start_of(r: dict) -> dict:
    first = r["places"][0]
    return {"rarity": r["start_rarity"], "ilvl": r["item_level"], "cost": r["start_cost"], "listed": 0, "lines": [{"text": x["text"], "side": x["side"], "made": x["made"], "locked": bool(x["locked"])} for x in first["lines"]]}


def follow(made: dict, starts: list[dict], tries: int, way: str) -> dict:
    task = {"craft": made["crafts"][0], "openers": made["openers"], "sim": str(craft_sim.exported(craft_sim.bases()[made["crafts"][0]["base"].lower()]["pool"])), "starts": starts, "tries": tries, "way": way}
    done = subprocess.run(["node", str(FOLLOW)], input=json.dumps(task), capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"the page couldn't be followed: {done.stderr[-1500:]}")
    return json.loads(done.stdout)


def words(item: dict) -> str:
    return "; ".join(x["text"].replace("\n", " / ") + (" (fractured)" if x["locked"] else "") for x in item["lines"])


class Prices:
    """What the finder says each item sells for, each worked out once."""

    def __init__(self, f: route_finder.Finder, both=lambda a, b: (a + b) / 2):
        self.f, self.known, self.both = f, {}, both

    def learn(self, items: list[dict]) -> None:
        new = {k: i for i in items if (k := json.dumps(i, sort_keys=True)) not in self.known and not any(x.get("hidden") for x in i["lines"])}
        shown = self.f.engine.look(list(new.values())) if new else []
        both = [self.f.value(pool, shown) for pool in (self.f.judge, self.f.prices)] if new else [[], []]
        self.known |= {k: self.both(a, b) for k, a, b in zip(new, *both)}

    def __call__(self, item: dict) -> float | None:
        return self.known.get(json.dumps(item, sort_keys=True))


def judge(c: dict, got: dict, price, scale: float) -> tuple[list[dict], dict]:
    """The faults in what the page led to: {"kind", "where", "times", "lost": div a craft, "says"}, and the sums. scale: the page's prices beside the finder's."""
    at, n, found = {p["n"]: p for p in c["places"]}, len(got["plays"]), {}

    def fault(kind: str, where: int | None, lost: float, says: str) -> None:
        f = found.setdefault((kind, where), {"kind": kind, "where": where, "times": 0, "lost": 0.0, "says": says, "most": -math.inf})
        f["times"] += 1
        f["lost"] += lost / n
        if lost > f["most"]:
            f["most"], f["says"] = lost, says
    for x in got["faults"]:
        found[x["kind"], x["where"]] = {**x, "lost": 0.0, "broken": True}
    nets, asked = [], defaultdict(list)
    for play in got["plays"]:
        end = play["steps"][-1]
        brings = (price(end["item"]) or 0.0) * scale
        nets.append(brings - play["spent"])
        for s, after in zip(play["steps"], [*play["steps"][1:], None]):
            kept = after and {x["text"] for x in s["item"]["lines"]} <= {x["text"] for x in after["item"]["lines"]}   # a step that only adds a line lowers nothing
            p, now = at.get(s["n"]), price(s["item"])
            now = None if now is None else now * scale
            if p is None and s.get("said", "").startswith(("Sell it", "Reveal it", "Use an Orb of Annulment")):   # not in the plan, but the page knows what to do with it
                continue
            if p is None:
                fault("no instruction: the page says the result isn't in the plan", s["from"], brings, f"worth {brings:.1f} div: {words(s['item'])}")
            elif s is not end and not kept and now is not None and now > WORTH * p["worth"] + 1:
                fault("the page goes on with an item that brings more sold now", p["n"], now - p["worth"], f"“{s['said']}”, on one worth {now:.1f} div now and {p['worth']:.1f} on average by going on: {words(s['item'])}")
            if s.get("offers"):
                value = [max((price(o) or 0.0) * scale, at[t]["worth"] if t in at and at[t].get("use") else 0.0) for o, t in zip(s["offers"], s["to"])]
                best = max(value)
                if best > WORTH * value[s["took"]] + 1:
                    new = lambda i: words({"lines": [x for x in s["offers"][i]["lines"] if x not in s["item"]["lines"]]})  # noqa: B023,E731
                    fault(REVEAL, p["n"], best - value[s["took"]], f"it takes {new(s['took'])} ({value[s['took']]:.1f} div) over {new(value.index(best))} ({best:.1f})")
        if "asks" in end:
            asks = [(float(m[1]), int(m[2])) for t in end.get("beside") or at.get(end["like"], {}).get("others", []) if (m := re.match(r"(\S+) \(.*, (\d+)\)$", t))]
            weaker, stronger = (min((a for a, d in asks if (d < end["power"]) == low), default=math.inf) for low in (True, False))
            if end["power"] and stronger > weaker and 1.15 * (end["asks"] + 0.5) < weaker < math.inf and "Even weaker ones ask" not in end["text"]:
                fault("weaker items ask more than the price the page says, and it doesn't say so", end["n"], weaker - end["asks"], f"“{end['said']}”, with {end['power']} damage per second, and one with less asks {weaker:g} div")
            asked[end["n"]].append((end["asks"], brings, end))
    for where, l in asked.items():
        says, brings = statistics.fmean(a for a, _, _ in l), statistics.fmean(b for _, b, _ in l)
        if len(l) >= 5 and max(says, brings) > WORTH * 1.2 * min(says, brings) + 1:
            found["price", where] = {"kind": "the price the page says is far from what the item brings", "where": where, "times": len(l), "lost": abs(says - brings) * len(l) / n, "says": f"it says {says:.1f} div, they bring {brings:.1f} on average, such as {words(l[0][2]['item'])}"}
        for a, b, s in l:   # one of them alone, where the page has a price for just that item
            if b > 2 * a + 3:
                fault("an item sells for far more than the page says", where, b - a, f"“{s['said']}”, and this one brings {b:.1f}: {words(s['item'])}")
    better = defaultdict(list)   # a place has one step for all its items, so what counts is all of them together: a weak roll alone is always worth another go
    for play in got["plays"]:
        end = play["steps"][-1]
        for x in end.get("further", ()):
            made, now = [(price(i) or 0.0) * scale - x["cost"] for i in x["ends"]], (price(end["item"]) or 0.0) * scale
            better[end["n"], x["step"].split(", on ")[0]].append((statistics.fmean(made) - now, statistics.variance(made) / len(made), f"“{end['said']}”, but {x['step']} would bring {statistics.fmean(made):.1f} div after its cost instead of {now:.1f}: {words(end['item'])}"))
    for (where, _), l in better.items():
        gain, luck = statistics.fmean(g for g, _, _ in l), math.sqrt(sum(v for _, v, _ in l)) / len(l)
        times = sum(x["steps"][-1]["n"] == where for x in got["plays"])
        # The finder weighs the same choice over 800 plays at every place met by 1 craft in 200, so one or two items that would gain say less than it did: told, but no fault.
        if gain - 2 * luck > 0.5 and gain * times / n > found.get(("further", where), {"lost": 0})["lost"]:
            found["further", where] = {"few": len(l) < 3, "kind": "the page sells an item that one more step would make worth more", "where": where, "times": times, "lost": gain * times / n, "says": max(l)[2]}
    mean, error = statistics.fmean(nets), statistics.stdev(nets) / n ** 0.5
    return list(found.values()), {"mean": mean, "error": error, "ends": {k: sum(x["end"] == k for x in got["plays"]) for k in dict.fromkeys(x["end"] for x in got["plays"])}}


def orders(c: dict, reveals: list[dict], price, scale: float, tries: int) -> tuple[list[dict], int]:
    """Every case where the page's list takes a clearly worse line of a reveal, whatever the chance: {"where", "took", "over", "chance": of it in one craft, "lost": div each time, "on"}, dearest first,
    and how many choices were compared. A line leads on where the plan does, else it is sold."""
    at, found, many = {p["n"]: p for p in c["places"]}, {}, 0
    for r in reveals:
        for x in r["items"]:
            value = [max((price(o) or 0.0) * scale, at[t]["worth"] if t in at and at[t].get("use") else 0.0) for o, t in zip(x["ends"], x["to"])]
            for i, j, chance in x["pairs"]:
                many += 1
                if value[j] > WORTH * value[i] + 1:
                    f = found.setdefault((r["n"], x["lines"][i], x["lines"][j]), {"where": r["n"], "took": x["lines"][i], "over": x["lines"][j], "chance": 0.0, "cost": 0.0, "on": words(x["item"]), "worth": (value[i], value[j])})
                    share = chance * r["met"] / tries / len(r["items"])
                    f["chance"] += share
                    f["cost"] += share * (value[j] - value[i])
    return sorted(found.values(), key=lambda f: -f["cost"]), many


def careless(made: dict, starts: list[dict], seconds: float = SECONDS) -> tuple[int, list[dict]]:
    """Several items at once, played as somebody does who pastes from any screen, mixes them up, presses anything and undoes it (fuzz.js): (how many things were done, the faults). Three at a time, each with its own luck."""
    task = {"craft": made["crafts"][0], "openers": made["openers"], "sim": str(craft_sim.exported(craft_sim.bases()[made["crafts"][0]["base"].lower()]["pool"])), "starts": starts, "tries": 1000, "seconds": seconds}
    runs = [subprocess.Popen(["node", str(FOLLOW.with_name("fuzz.js"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8") for _ in range(3)]
    with ThreadPoolExecutor(len(runs)) as pool:
        said = list(pool.map(lambda x: x[1].communicate(json.dumps(task | {"seed": random.randrange(1, 10**9)})), enumerate(runs)))
    if bad := next((err for run, (_, err) in zip(runs, said) if run.returncode), None):
        raise SystemExit(f"the page couldn't be played carelessly: {bad[-1500:]}")
    got = [json.loads(out) for out, _ in said]
    return sum(g["done"] for g in got), [f for g in got for f in g["faults"]]


def mixed_up(made: dict, starts: list[dict], say) -> bool:
    done, faults = careless(made, starts)
    for f in faults:
        say(f"  FAULT: {f['kind']}, {f['times']} times. {f['says']}\n    After: {' > '.join(f['after'])}")
    say(f"{done} things done at random to several made at once: pasted from any screen, mixed up, older copies, other people's items, corrupted bases, any button, undo." + ("" if faults else " None broke anything."))
    return not faults


def weapons(made: dict, starts: list[dict], f: route_finder.Finder, tries: int, say) -> bool:
    """A weapon craft, whose page works out the item in hand. What the page says an item brings is held beside the next screen, and the money beside the finder's own prices."""
    c, price, good = made["crafts"][0], Prices(f), True
    first = starts[0] | {"lines": [x | {"text": now[0]} for x, now in zip(starts[0]["lines"], c["calc"]["start"], strict=True)]}   # the start the page's figures are for
    got = follow(made, [first], tries, "paste")
    for x in got["faults"]:
        good = False
        say(f"  FAULT: {x['kind']}, {x['times']} times. {x['says']}")
    plays = got["plays"]
    price.learn([p["item"] for p in plays])
    page, finder = [p["asks"] - p["spent"] for p in plays], [(price(p["item"]) or 0.0) - p["spent"] for p in plays]
    mean, error = statistics.fmean(page), statistics.stdev(page) / len(page) ** 0.5
    say(f"{c['id']}: {len(plays)} crafts made by the page's words alone. By the page's prices {mean:+.1f} div a craft, give or take {error:.1f}; the page says {c['sure']:+.1f}. By the finder's own prices, which look at no cheaper rival, {statistics.fmean(finder):+.1f}.")
    if abs(mean - c["sure"]) > 2.5 * error + 0.1 * abs(c["sure"]):
        good = False
        say("  FAULT: done as the page says, it doesn't come to what the page promises")
    if statistics.fmean(finder) < mean - 0.1 * abs(mean) - 2 * error:
        good = False
        say("  FAULT: the finder's own prices bring clearly less than the page's")
    steps = [m for p in plays for m in p["met"] if m[0] is not None and m[1] is not None]
    gap, luck = statistics.fmean(b - a for a, b in steps), statistics.stdev(b - a for a, b in steps) / len(steps) ** 0.5
    say(f"{len(steps)} steps: what a screen promises and what the next one says differ by {gap:+.2f} div on average, give or take {luck:.2f}.")
    if abs(gap) > 2.5 * luck + 0.05 * c["brings"]:
        good = False
        say("  FAULT: the next screen doesn't keep what the one before promised")
    wrong = [p for p in plays if abs(p["said"] - p["spent"]) > 0.05 * p["spent"] + 0.1]
    if wrong:
        good = False
        say(f"  FAULT: {len(wrong)} times the page counted other costs than were paid, such as {wrong[0]['said']:.2f} for {wrong[0]['spent']:.2f}")
    say(f"{got['odds']} items made otherwise than the page says (an orb without its omen, a line lost) pasted too. Every line {got['swept']} reveals could have shown, {got['lines']} in all, held beside the page's next screen.")
    good &= mixed_up(made, [first], say)
    say("\nFOLLOWED: every item had one clear instruction, and the money came to what the page says." if good else "\nNOT READY for readers: mend the faults above first.")
    return good


def walked(made: dict, parts: int = 3) -> dict:
    """What plan_follow.js finds: every item of the plan and every line of every reveal, in a few programs side by side."""
    runs = [subprocess.Popen(["node", str(WALK)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8") for _ in range(parts)]
    with ThreadPoolExecutor(parts) as pool:
        said = list(pool.map(lambda x: x[1].communicate(json.dumps({"craft": made["crafts"][0], "openers": made["openers"], "part": [x[0], parts]})), enumerate(runs)))
    for run, (_, err) in zip(runs, said):
        if run.returncode:
            raise SystemExit(f"the plan couldn't be walked: {err[-1500:]}")
    got = [json.loads(out) for out, _ in said]
    faults: dict[str, dict] = {}
    for f in (f for g in got for f in g["faults"]):
        was = faults.setdefault(f["kind"], f | {"times": 0, "often": 0.0})
        was |= {"times": was["times"] + f["times"], "often": was["often"] + f["often"]} | ({"says": f["says"], "top": f["top"]} if f["top"] > was["top"] else {})
    return {"items": [x for g in got for x in g["items"]], "reveals": [x for g in got for x in g["reveals"]], "faults": list(faults.values())}


def whole(made: dict, f: route_finder.Finder, say) -> bool:
    """A craft that comes with its whole plan. Every item it can lead to is pasted into the page and every line of every reveal is looked up in the page's list, so nothing rests on luck; then the
    prices on the page are held beside what the finder says of the very item."""
    c, price, good = made["crafts"][0], Prices(f, lambda a, b: math.sqrt(max(a, 0) * max(b, 0))), True   # as route_finder's whole() puts the two halves together
    got, share = walked(made), c["plan"].get("share") or 1.0
    say(f"{c['id']}: all {len(got['items'])} kinds of item the plan can lead to pasted into the page, and {sum(len(x['lines']) for x in got['reveals'])} lines looked up at {len(got['reveals'])} reveals.")
    for x in sorted(got["faults"], key=lambda x: -x["often"]):
        good = False
        say(f"  FAULT: {x['kind']}. {x['times']} times, {x['often']:.2%} of crafts. {x['says']}")
    sold = [x for x in got["items"] if not x["act"]]
    less = lambda i: [i | {"lines": i["lines"][:k] + i["lines"][k + 1:]} for k, x in enumerate(i["lines"]) if not x["locked"]]  # noqa: E731
    price.learn([y for x in sold for i in x["like"] for y in (i, *less(i))] + [e for x in got["reveals"] for e, goes in zip(x["ends"], x["acts"]) if not goes])
    off = []
    for x in sold:
        def worth(i: dict) -> float:   # no line makes an item cheaper, though a few listings can say so
            return share * max((price(i) or 0.0), *(price(y) or 0.0 for y in less(i)), 0.0) if x["asks"] > share * (price(i) or 0.0) else share * (price(i) or 0.0)  # noqa: B023
        brings = statistics.fmean(min(worth(i), 2 * x["asks"]) for i in x["like"])   # items alike but for their rolls share one price: it has to be right for them together
        if max(brings, x["asks"]) > WORTH * 1.2 * min(brings, x["asks"]) + 1:
            off.append((x["often"] * (x["asks"] - brings), x, brings))
    lost = sum(max(d, 0.0) for d, _, _ in off)
    say(f"{len(sold)} finished items priced by the finder one by one: {len(off)} stand far from the page's price; where the page says more, it comes to {lost:.2f} div a craft.")
    for d, x, brings in sorted(off, key=lambda o: -abs(o[0]))[:8]:
        dear = d > max(ROLLS * c["sure"], SMALL) or x["often"] >= OFTEN and abs(x["asks"] - brings) > DEAR
        good &= not dear
        say(f"  {'FAULT' if dear else 'small'}: the page says {x['asks']:.1f} div and such items bring {brings:.1f} on average, {x['often']:.1%} of crafts: {words(x['item'])}")
    good &= lost <= 2 * max(ROLLS * c["sure"], SMALL)
    many, worse = 0, []
    for x in got["reveals"]:
        beside = min(1.0, 2 / max(1, len(x["lines"]) - 1))   # how often the other line is one of the three too
        now = [None if goes else (price(e) or 0.0) * share for e, goes in zip(x["ends"], x["acts"])]
        for i, j in itertools.permutations(range(len(now)), 2):
            if now[i] is not None and now[j] is not None and 0 <= x["rows"][i] < x["rows"][j]:
                many += 1
                if now[j] > WORTH * now[i] + 1:
                    worse.append((x["often"] * x["chance"][i] * beside * (now[j] - now[i]), x["often"] * x["chance"][i] * beside, now[j] - now[i], f"{x['lines'][i]} ({now[i]:.1f} div) over {x['lines'][j]} ({now[j]:.1f}), on {words(x['item'])}"))
    say(f"{many} pairs of lines at the reveals compared by the finder's prices: {len(worse)} stand the wrong way round.")
    for cost, chance, gap, says in sorted(worse, reverse=True)[:8]:
        dear = cost > max(ROLLS * c["sure"], SMALL) or chance >= OFTEN and gap > DEAR
        good &= not dear
        say(f"  {'FAULT' if dear else 'small'}: the list takes {says}, {chance:.2%} of crafts")
    say("\nFOLLOWED: every item had one clear instruction, every line of every reveal stood in one row, and the prices are the finder's." if good else "\nNOT READY for readers: mend the faults above first.")
    return good


def check(made: dict, r: dict, f: route_finder.Finder, tries: int, say=print) -> bool:
    c, start = made["crafts"][0], start_of(r)
    starts, price, good = [start, *f.others(start)], Prices(f), True
    if c.get("plan"):
        return whole(made, f, say)
    if c.get("calc"):
        return weapons(made, [start], f, tries, say)
    got = {way: follow(made, starts, tries, way) for way in ("paste", "press")}
    price.learn([i for g in got.values() for play in g["plays"] for s in play["steps"] for i in (s["item"], *s.get("offers", ()), *(e for x in s.get("further", ()) for e in x["ends"]))])
    price.learn([o for g in got.values() for r in g["reveals"] for x in r["items"] for o in x["ends"]])
    # The page's prices are brought down to the lower of two sums: the finder's are brought to the same, by what the plan's finished items come to.
    ends = [(price(s["item"]) or 0.0, next(p["sells"] for p in c["places"] if p["n"] == s["n"])) for play in got["paste"]["plays"] if (s := play["steps"][-1])["n"] is not None]
    scale = min(1.0, statistics.median(b / a for a, b in ends if a) if any(a for a, _ in ends) else 1.0)   # by sums, a few lucky weapons made every other one look overpriced
    say(f"{r['craft']}: {tries} crafts by pasting every result and {tries} by pressing one, {len(price.known)} items priced (the finder's prices times {scale:.2f}, to the page's)")
    for way, g in got.items():
        faults, sums = judge(c, g, price, scale)
        say(f"\nBy {'pasting' if way == 'paste' else 'pressing'}: {sums['mean']:+.1f} div a craft, give or take {sums['error']:.1f}; the page says {c['sure']:+.1f}. Ends: " + ", ".join(f"{k} {v}" for k, v in sums["ends"].items()))
        if sums["mean"] + 2.5 * sums["error"] < 0.9 * c["sure"]:
            good = False
            say("  FAULT: done as the page says, it makes less than the page promises")
        for x in sorted(faults, key=lambda x: (-x["lost"], -x["times"])):
            if x["kind"] == REVEAL and x["times"] < 2:
                x["few"] = True   # one in so many crafts is luck: orders() below goes through every line that can come, with its chance
            bad = x.get("broken") or x["kind"].startswith(("no instruction", "weaker items")) or not x.get("few") and sum(y["lost"] for y in faults if y["kind"] == x["kind"] and not y.get("few")) > LITTLE * c["sure"]
            good &= not bad
            say(f"  {'FAULT' if bad else 'small'}: {x['kind']}. Place {x['where']}, {x['times']} times, {x['lost']:.2f} div a craft. {x['says']}")
    say(f"\n{got['paste'].get('odds', 0)} items made otherwise than the page says (an orb without its omen, a bone on a full side) pasted too.")
    wrong, many = orders(c, got["paste"]["reveals"], price, scale, tries)
    if many:
        cost, by = sum(f["cost"] for f in wrong), defaultdict(list)
        for f in wrong:
            by[f["where"], f["took"]].append(f)
        dear = [l for l in by.values() if sum(f["chance"] for f in l) >= OFTEN and sum(f["cost"] for f in l) > DEAR * sum(f["chance"] for f in l)]
        good &= cost <= LITTLE * c["sure"] and not dear
        say(f"\nEvery line a reveal can show, on a spread of items: {many} choices compared, {len(wrong)} where the page takes a clearly worse line, {cost:.2f} div a craft in all.")
        for (where, took), l in sorted(by.items(), key=lambda x: -sum(f["cost"] for f in x[1]))[:12]:
            f, chance = l[0], sum(f["chance"] for f in l)
            say(f"  {'FAULT' if l in dear else 'small'}: place {where} takes {took} ({f['worth'][0]:.1f} div) over {f['over']} ({f['worth'][1]:.1f})" + (f" or {len(l) - 1} others" if len(l) > 1 else "") + f", in {chance:.2%} of crafts, {sum(f['cost'] for f in l):.3f} div a craft. On {f['on']}")
    say("\nFOLLOWED: every result had one clear instruction and none was worth much more another way." if good else "\nNOT READY for readers: mend the faults above first.")
    return good


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("craft")
    p.add_argument("--tries", type=int, default=200)
    p.add_argument("--page", type=Path, help="the page's data, when it was written already (craft_page.py --preview)")
    p.add_argument("--careless", action="store_true", help="only the careless play of several at once, in a minute")
    a = p.parse_args()
    r = craft.route(a.craft)
    if a.page:
        made = json.loads(gzip.decompress(a.page.read_bytes()))
        made["crafts"] = [c for c in made["crafts"] if c["id"] == r["craft"]]   # the app's own file holds them all, and the first one was played whatever was asked for
        if not made["crafts"]:
            raise SystemExit(f"{a.page} has no page of {r['craft']}")
    else:
        made = craft_page.page([r | {"sure": min(r["profit"], r["promised"] or 0), "sure_day": 0.0}], [], prices.Book().rate("c"))
    if a.careless:
        if not made["crafts"][0].get("calc"):
            raise SystemExit("only weapon crafts whose page works out the item in hand are played carelessly")
        return 0 if mixed_up(made, [start_of(r)], print) else 1
    f = route_finder.Finder(r["base"], say=lambda text: None)
    try:
        fine = check(made, r, f, a.tries)
        if up := made["crafts"][0].get("up"):   # the same page's craft from a base with one +level more
            print("\nFrom one with " + up["levels"] + ":")
            other = craft_weapon.started(craft_weapon.one_more(r)[1], up["line"])
            c = made["crafts"][0]
            c = c | {"calc": up["calc"], "cost": up["cost"], "up": None, "sure": up["sure"], "buy": c["buy"] | {"table": up["table"], "want": [up["levels"] if "to Level of" in w else w for w in c["buy"]["want"]]}}
            fine = check(made | {"crafts": [c]}, other, f, a.tries // 2) and fine
        return 0 if fine else 1
    finally:
        f.close()


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
