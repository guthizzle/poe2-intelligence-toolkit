#!/usr/bin/env python3
"""A weapon craft by one sum: what any item of it is worth, which step pays most on it, and what playing it brings. The page in the app, the printed plan and the figures all come from
projects/craft-planner/app/weapon.js, which works each item out from its own lines.

    python tools/craft_weapon.py <craft id>                 what it brings, its steps and every result, in words
    python tools/craft_weapon.py scan [--hours 24] [--kind spears]   every weapon with +levels on sale, and what the best way on from it brings over its price
    python tools/craft_weapon.py <craft id> --item <file>   the same for one item, copied with Ctrl+Alt+C: what it sells for, the next step, what each result is worth

The prices: the finder's own curve of what its finished weapons sell for by damage, and never above the cheapest weapon on sale with as much damage and the same +levels."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import craft_market as market
import craft_sim
import listings

RUN = Path(__file__).resolve().parents[1] / "projects" / "craft-planner" / "weapon_run.js"
DAYS = 5          # an ask older than this says nothing of what a buyer can have today
UNDER = 0.97      # of the cheapest one as strong: who wants to sell first goes just under it
LITTLE, FEW = 3, 8   # an ask under so many div says little of the dear ones; fewer sales than this say nothing
MANY = 12         # listings with the same +levels, for a price by asks alone
WIDE = 2          # node runs at a time
UNKNOWN = 0.57    # of the cheapest ask as strong, for a slot without own sales: the worse of the two slots there are sales of (one-handers, 2027-01-01)
MELEE = "to Level of"
# Every step that changes the damage lines, all weighed on every item: [material, kind, the omen that keeps it to the prefixes].
STEPS = [("Exalted Orb", "add", "Omen of Sinistral Exaltation"), ("Greater Exalted Orb", "add", "Omen of Sinistral Exaltation"), ("Perfect Exalted Orb", "add", "Omen of Sinistral Exaltation"),
         ("Preserved Jawbone", "bone", "Omen of Sinistral Necromancy"), ("Ancient Jawbone", "bone", "Omen of Sinistral Necromancy"), ("Sanguine Iron", "forge", None), ("Sovereign Iron", "forge", None),
         ("Chaos Orb", "chaos", "Omen of Whittling"), ("Greater Chaos Orb", "chaos", "Omen of Whittling"), ("Perfect Chaos Orb", "chaos", "Omen of Whittling")]


def levels(lines: list[dict]) -> str:
    return ",".join(sorted(x["text"] for x in lines if MELEE in x["text"]))


def asks(r: dict) -> list[list]:
    """[[damage per second, div, base]] of what is on sale now of its class with the very same +levels, weakest first and only those nothing stronger undercuts.
    One that has stood for days counts too: its buyer can still have it (two readers found a 475 at 5 div where the list began at 7, 2027-01-01)."""
    return asked(r["base"], r["pool"], levels(r["places"][0]["lines"]))[0]


@lru_cache(None)
def on_sale(pool: str) -> list[dict]:
    return market.saved(pool)   # seven seconds each time it is asked


@lru_cache(None)
def asked(base: str, pool: str, lines: str) -> tuple[list[list], int]:
    """asks(), and how many listings it was picked from."""
    kinds, now = {b["name"]: b["class"] for b in craft_sim.bases().values()}, datetime.now(timezone.utc)
    r, need = {"base": base}, {market.shape(t).lstrip("+"): float(re.search(r"\d+", t)[0]) for t in lines.split(",") if t}
    rows = [x for x in on_sale(pool) if x["features"].get("dps") and not x["corrupted"] and kinds.get(x["base"]) == kinds[r["base"]] and (now - x["time"]).total_seconds() < DAYS * 86400
            and all(x["features"].get(k) == v for k, v in need.items())]
    out: list[list] = []
    for x in sorted(rows, key=lambda x: (x["div"], -x["features"]["dps"])):
        if not out or x["features"]["dps"] > out[-1][0]:
            out.append([round(x["features"]["dps"]), round(x["div"], 2), x["base"]])
    return out, len(rows)


@lru_cache(None)
def share(pool: str) -> tuple[float, int, str]:
    """What the owner's own weapons really brought of the cheapest as strong on sale in those days: (share, how many sales, in words). A reader found one-handers counted at 97% of the asks that had
    sold at about half of them (2027-01-01). By sums, so that the dear ones count as much as they bring; never above UNDER. Too few sales of the slot: those of every weapon slot known."""
    kinds, pairs = {b["name"]: b["class"] for b in craft_sim.bases().values()}, []
    rows = [x for x in on_sale(pool) if x["features"].get("dps") and not x["corrupted"]]
    for s in market.own_sales(pool):
        dps, need = s["features"].get("dps"), {k: v for k, v in s["features"].items() if "to level of" in k}
        if dps and need:
            like = [x["div"] for x in rows if kinds.get(x["base"]) == kinds.get(s["base"]) and x["features"]["dps"] >= dps and abs((x["time"] - s["time"]).total_seconds()) < DAYS * 86400 and all(x["features"].get(k) == v for k, v in need.items())]
            if like and min(like) >= LITTLE:
                pairs.append((s["div"], min(like)))
    if len(pairs) < FEW:
        return UNKNOWN, len(pairs), f"you have sold too few of these to know, so they count at {UNKNOWN:.0%} of the cheapest one as strong: what your one-handers brought"
    got = sum(a for a, _ in pairs) / sum(b for _, b in pairs)
    return min(got, UNDER), len(pairs), f"{len(pairs)} of your own sales of such weapons brought {got:.0%} of what the cheapest one as strong asked then" + (f", and no more than {UNDER:.0%} is counted" if got > UNDER else "")


def can(r: dict) -> bool:
    """Whether a craft is one of these: a weapon that sells by its damage, from a start with one damage line at least. Rare steps of another kind (an annulment at one place in sixty) don't matter: every step is chosen anew."""
    known = {n for n, _, _ in STEPS} | {"Reveal"}
    first = r["places"][0]
    later = [p for p in r["places"][1:] if p.get("use")]
    return bool(any(p.get("dps") for p in r["places"]) and (r["start_rarity"] == "rare" or "Essence" in (first["use"] or "")) and sum(p["met"] for p in later if p["n"] != first["n"] and p["use"] not in known) < 0.1)


def work_out(made: dict, r: dict, tries: int = 4000, **more) -> dict:
    """{"calc", "sums", "needs", "ends"} and, asked for with more, "plan" or "said": from r as the finder saved it and the page's craft as craft_page.page() began it."""
    cost, first = craft_sim.material_prices()["div"], r["places"][0]
    begin, want = None, {market.shape(w): w for w in made["buy"]["want"]}   # the weakest one the page lets the owner buy, not the example the finder had
    if r["start_rarity"] == "magic":
        pool = craft_sim.pool(craft_sim.bases()[r["base"].lower()]["pool"])
        line = pool["mods"][pool["essences"][first["use"]][0]]
        begin = {"use": first["use"], "cost": cost[first["use"]], "text": line["text"], "side": int(line["side"] == "suffix")}
    ends = sorted((p["rolled"] and [[d, v] for d, v in p["rolled"]] or [[p["dps"], p["sells"]]] if p.get("rolled") else [[p["dps"], p["sells"]]]) for p in r["places"] if not p.get("use") and p.get("dps"))
    curve: list[list[float]] = []
    for d, v in sorted(x for l in ends for x in l):
        curve.append([round(d), round(max(v, curve[-1][1] if curve else 0), 2)])
    calc = {"steps": [{"use": u, "kind": k, "cost": round(cost[u], 5), "omen": o, "omenCost": round(cost[o], 5) if o else 0} for u, k, o in STEPS if u in cost and (not o or o in cost)], "curve": curve, "asks": asks(r), "under": round(share(r["pool"])[0], 3),
            "levels": levels(first["lines"]), "start": [[want.get(market.shape(x["text"]), x["text"]).replace("\n", " / "), int(x["side"] == "suffix"), int(bool(x["locked"]))] for x in first["lines"]], "first": begin}
    done = subprocess.run(["node", str(RUN)], input=json.dumps({"craft": made, "sim": str(craft_sim.exported(craft_sim.bases()[r["base"].lower()]["pool"])), "calc": calc, "tries": tries, **more}), capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"{r['craft']} couldn't be worked out: {done.stderr[-1500:]}")
    return json.loads(done.stdout)


def onto(made: dict, r: dict) -> dict:
    """The page's craft with every figure from here. Its places go: the page works out the item in hand."""
    out, cost = work_out(made, r), craft_sim.material_prices()["div"]
    s, first = out["sums"], made["places"][0]
    sold = len(out["calc"]["asks"])
    mine = [["sale price", "market", f"the damage per second it has, by listings of its slot, and never above {share(r['pool'])[0]:.0%} of the cheapest one as strong with the same +levels seen on sale in the last {DAYS} days ({sold} of them set that line): {share(r['pool'])[2]}"],
            ["the profit", "worked out", f"{len(out['ends']):,} crafts played by the steps this page gives, give or take {2 * s['error']:.1f} div. {s['top']:.0%} of the income comes from ones sold at 50 div or more" + (f", {s['beyond']:.0%} from ones stronger than any on sale" if s["beyond"] > 0.005 else "")]]
    keep = [b for b in made["rests"] if b[0] not in ("sale price", "dearer than anything listed") and not b[0].startswith(("a last step", "sanctifying", "going on"))]
    day = s["sure"] * min(made["sells"], 10)
    import craft_page   # it asks for this file in turn
    limit = craft_page.buy(r | {"sure": s["sure"], "typical": s["middle"]}, cost["Chaos Orb"])
    return made | {k: round(s[k], 4) for k in ("sure", "middle", "loses", "lost", "spent", "bad", "worst", "brings")} | {"profit": round(s["sure"], 4), "day": round(day if not made["day"] else s["sure"] * made["day"] / max(made["sure"], 0.01), 4), "uses": round(s["uses"]), "third": None if made["third"] is None else round(s["third"], 2),
                   "backed": round(1 - s["beyond"], 4), "needs": made["needs"] | {"list": [[n, a, b, cost.get(n), c] for n, a, b, c in out["needs"] if a >= 0.05], "rare": [[n, cost.get(n)] for n, a, _, _ in out["needs"] if a < 0.05], "rounds": None},
                   "rests": mine + keep, "buy": limit, "places": [first | {"to": [], "beside": ""}], "ends": out["ends"], "calc": out["calc"]}


@lru_cache(None)
def doubles(pool: str) -> list[dict]:
    return market.doubles(craft_sim.pool(pool)["mods"])


def own_lines(x: dict, pool: str) -> list[dict]:
    """A listing's own lines for the page's sums. The site shows a line of two parts as two: market.lines() puts most together, and an item holds one line of a bone, so two of those go together too."""
    out: list[dict] = []
    for y in market.lines(x, doubles(pool)):
        bone = y["made"] == market.MARKS["D"]
        same = next((z for z in out if z["side"] == y["side"] and bone and z["bone"]), None)
        if same:
            same["text"] += " / " + y["text"].replace("\n", " / ")
        else:
            out.append({"text": y["text"].replace("\n", " / "), "side": y["side"], "locked": bool(y["locked"]), "bone": bone})
    return out


def steps() -> list[dict]:
    cost = craft_sim.material_prices()["div"]
    return [{"use": u, "kind": k, "cost": round(cost[u], 5), "omen": o, "omenCost": round(cost[o], 5) if o else 0} for u, k, o in STEPS if u in cost and (not o or o in cost)]


def scan(hours: float, kinds: list[str]) -> list[dict]:
    """Every weapon with +levels seen on sale in the last hours, magic or rare, and what the best way on from it makes of it: [{"gain", "price", "worth", "now", "go", "item"}], best first.
    A magic one gets its attack speed by essence first. Prices: only what asks allow, so a slot with few listings of its +levels isn't looked at."""
    import craft_page
    now, by, out = datetime.now(timezone.utc), {}, []
    bases = {b["name"]: b for b in craft_sim.bases().values() if b.get("rate")}
    for x in listings.saved(None):
        b = bases.get(x["base"])
        if not b or x["gone"] or "to Level of all" not in x["mods"] or (now - x["time"]).total_seconds() > hours * 3600 or kinds and b["pool"] not in kinds or listings.stats_of(x).get("corrupted"):
            continue
        if "{P" not in x["mods"] and "{S" not in x["mods"]:
            continue
        lines = own_lines(x, b["pool"])
        lv = ",".join(sorted(y["text"] for y in lines if MELEE in y["text"]))
        found, many = asked(b["name"], b["pool"], lv)
        if many >= MANY:
            if max(sum(y["side"] == s for y in lines) for s in ("prefix", "suffix")) > 3:
                continue
            rarity = "magic" if len(lines) < 3 and all(sum(y["side"] == s for y in lines) < 2 for s in ("prefix", "suffix")) else "rare"
            by.setdefault((b["name"], lv, min(int(x["ilvl"]), 82)), []).append({"lines": lines, "rarity": rarity, "price": x["div"], "seen": x["time"].strftime("%Y-%m-%dT%H:%MZ")})
    tasks = []
    for (base, lv, ilvl), items in by.items():
        b = bases[base]
        tasks.append({"base": base, "level": ilvl, "levels": lv, "weapon": craft_page.weapon({"base": base, "places": [{"dps": 1}]}), "asks": asked(base, b["pool"], lv)[0], "under": share(b["pool"])[0], "items": items, "sim": str(craft_sim.exported(b["pool"]))})
    haste = craft_sim.material_prices()["div"]["Greater Essence of Haste"]
    run = lambda part: json.loads(subprocess.run(["node", str(RUN)], input=json.dumps({"scan": part, "steps": steps(), "haste": haste}), capture_output=True, text=True, encoding="utf-8", check=True).stdout)  # noqa: E731
    with ThreadPoolExecutor(WIDE) as pool:
        for got in pool.map(run, [tasks[i::WIDE] for i in range(WIDE)]):
            out += got
    return sorted(out, key=lambda x: -x["gain"])


def told(r: dict) -> str:
    """The whole craft in words, from the same sums as its page."""
    import craft_page
    import prices
    c = craft_page.page([r | {"sure": min(r["profit"], r["promised"] or 0), "sure_day": r["sells_day"] * min(r["profit"], r["promised"] or 0)}], [], prices.Book().rate("c"))["crafts"][0]
    got, n = work_out(json.loads(json.dumps(c)), r, 0, plan=True), lambda x: f"{x:.0f}" if abs(x) >= 10 else f"{x:.1f}"
    shown, out = c["calc"]["asks"], [c["name"], f"    {c['id']}"]
    out.append(f"    {c['length'].capitalize()}, {c['uses']} materials used on average. {n(c['sure'])} div profit a craft on average, {n(c['middle'])} in the middle. {c['loses']:.0%} lose money{f"; 1 in 10 loses {n(-c['lost'])} or more" if c['lost'] < 0 else ''}. It costs {n(c['spent'])} on average with the base, {n(c['bad'])} or less 9 times out of 10, and sells for {n(c['brings'])} on average.")
    if c["third"] is not None:
        out.append(f"    Unproven: the prices come from listings. If all of them sell for a third less, each craft makes {n(c['third'])} div.")
    out += [f"    {c['buyer']}", "", f"Buy: {c['rarity']} {c['base']}, item level {c['level']} or higher, not corrupted, with " + "; ".join(w if "Level of" in w else w + " or better" for w in c["buy"]["want"]) + f". About {n(c['cost'])} div, never more than {c['buy']['most']['amount']} {c['buy']['most']['unit']}. {c['listed']} like it listed, last seen {c['seen']}.",
            "", "Have ready: " + "; ".join(f"{max(b, 1)} {name} ({each:.3g} div each)" for name, a, b, each, _ in c["needs"]["list"] if each is not None) + ". That is enough 9 times out of 10.",
            "", "What it ends as:"]
    marks = [0, 1, 5, 10, 20, 50, 100, 200, 500, 1e9]
    for low, high in zip(marks[-2::-1], marks[:0:-1]):
        part = [e for e in c["ends"] if low <= e[1] < high]
        if part:
            out.append(f"    {len(part) / len(c['ends']):6.1%}  sells for {n(sum(v for _, v in part) / len(part))} div on average, about {sum(d for d, _ in part) / len(part):.0f} damage per second")
    out += ["", f"How a finished one is priced: by its damage per second at 20% quality with an iron rune in every socket, with {c['calc']['levels']}. Never above {share(r['pool'])[0]:.0%} of the cheapest one on sale that is as strong, nor of 1.5 times the strongest one it beats: {share(r['pool'])[2]}. Those cheapest ones now (damage per second, div, base):",
            "    " + "; ".join(f"{d} {v:g} {b}" for d, v, b in shown), "", "The steps, on an example. The page works out every step again from the lines the player's own item has, so each item gets its own.", got["plan"], "", "Where the numbers come from:"]
    out += [f"    {a} ({b}): {w}" for a, b, w in c["rests"]]
    return "\n".join(out)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("craft")
    p.add_argument("--item", type=Path, help="a file with the copied item")
    p.add_argument("--hours", type=float, default=24, help="with scan: seen on sale in so many hours")
    p.add_argument("--kind", nargs="+", default=[], help="with scan: only these pools, such as spears")
    p.add_argument("--most", type=int, default=25)
    a = p.parse_args()
    if a.craft == "scan":
        for x in scan(a.hours, a.kind)[:a.most]:
            print(f"{x['gain']:6.1f} div on a {x['rarity']} {x['base']} (level {x['level']}) at {x['price']:.3g}: worth {x['worth']:.1f}, sold now {x['now']:.1f}. {x['go']}\n        {'; '.join(y['text'] + (' (fractured)' if y['locked'] else '') + (' (bone)' if y['bone'] else '') for y in x['lines'])}. Seen {x['seen']}")
        return 0
    r = craft.route(a.craft)
    if not can(r):
        raise SystemExit("this isn't a weapon that sells by its damage: python tools/craft.py show " + a.craft)
    if a.item:
        import craft_page
        made = craft_page.page([r | {"sure": 1.0, "sure_day": 1.0}], [], 1.0)["crafts"][0]
        print(work_out(made, r, 0, item=a.item.read_text(encoding="utf-8"))["said"])
    else:
        print(told(r))
    return 0


if __name__ == "__main__":
    import craft
    import toolkit
    with toolkit.command():
        sys.exit(main())
