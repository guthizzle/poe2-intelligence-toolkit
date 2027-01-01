#!/usr/bin/env python3
"""Are two builds, or one skill on two classes, compared fairly? It refuses the pair when one side had something the other didn't, before anyone reads a winner off it.

  python tools/fair_compare.py "<build>::<loadout>" "<build>::<loadout>"       [--budget-off "<why>"] [--searched "<which search>"] [--engine "<why>"]
      ends with 0 for a fair pair, 1 for an unfair one

Held side by side: level, passive and ascendancy points, jewels and empty slots, the price of the gear, which searches it went through and how many changes were tried, the boss and
every condition ticked in PoB, the kind of number, and whether mana lasts. Both numbers come from build_check.py, so they are PoB's Full DPS on both sides; a simulated
fight counts only when both have one. A class whose own engine with this skill (tools/engine.py) isn't on its build wasn't tried yet: refused too. A class or build choice goes to the owner from here, never from two numbers of different origin.
"""
from __future__ import annotations

import argparse
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_check  # noqa: E402
import build_stages  # noqa: E402
import engine  # noqa: E402
import metrics  # noqa: E402
import records  # noqa: E402
import runlog  # noqa: E402
import set_price  # noqa: E402
import tree_path  # noqa: E402
import try_out  # noqa: E402
from build_settings import plain  # noqa: E402
from make_build import BadPlan  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

DEARER, DIVINES = 1.5, 30      # a set this many times as dear, and by at least so many divines, isn't the same budget
HARDER, FEW = 4.0, 2000        # this many times as many tried changes, while the other had fewer than so many, isn't the same effort
ONE_TREE = 0.9                 # so much of the smaller tree's notables and jewel sockets in the other, on two classes, means one was made from the other: our choice
POINTS = 3                     # unspent passive points more than the other
VOID = {"not-in-game", "class", "points", "resistance", "attribute", "spirit", "poor-branch"}   # failed checks after which a number belongs to no build one can have, or to a tree with points to spare
ENEMY = re.compile(r"enemy|boss|map ", re.I)


def side(build: str, loadout: str | None) -> dict:
    """Everything the comparison holds against the other side."""
    path = Path(build)
    plan = try_out.one_loadout(path, loadout)
    x = plan["loadouts"][0]
    checked = build_check.check(path, x["name"])
    row = next(r for r in checked["loadouts"] if r["loadout"] == x["name"])
    with Pob() as pob:
        pob.load(path)
        info = pob.loadout(x["name"]) if x["name"] else pob.load(path)
        view, settings = pob.view(), {plain(o["label"] or o["var"]).strip(" :?"): {"True": "1", "true": "1"}.get(str(o["value"]), str(o["value"])) for o in pob.settings()}
    points, tree = view["points"], tree_path.load_tree()
    sets = [points["set1"], points["set2"], points["set3"]]
    parts = set_price.whole(x, mine=False)
    who = info["context"]["ascendancy"] or info["context"]["class"]
    tried, searched = runlog.looked(info["context"]["main_skill"], who, path.name)
    runs = [r for r in records.rows("fight-runs") if r.get("loadout") == x["name"] and Path(str(r.get("build"))).name == path.name]
    fails = [f for f in checked["findings"] if f["level"] == "fail"]
    return {"name": f"{path.stem}{', ' + x['name'] if x['name'] else ''}", "who": who, "skill": info["context"]["main_skill"], "level": info["context"]["level"],
            "dps": info["base"]["dps"], "life": info["base"]["ehp"], "boss_s": row.get("boss_time_s"), "average": runs[-1]["likely"] if runs else None,
            "unspent": build_stages.points(info["context"]["level"]) + points["extra"] - (points["used"] - sum(sets) + max(sets)), "ascended": points["ascendancy"],
            "jewels": len(x["jewels"]), "slots": sorted(s for s, raw in x["items"].items() if raw.strip() and not s.endswith("Swap")), "supports": sum(len(g["gems"]) - 1 for g in x["skills"]),
            "price": sum(p["div"] for p in parts if p["div"] is not None), "class": info["context"]["class"], "ends": {n["id"]: n["name"] for n in view["nodes"] if n["type"] in ("Notable", "Keystone", "Socket") and not tree[n["id"]].get("ascendancyName")},
            "unpriced": [f"{p['slot']}: {p['what']}" for p in parts if p["div"] is None],
            "tried": tried, "searched": searched, "engine": engine.missing(info["context"]["main_skill"] or "", who or "", " ".join([*x["items"].values(), *x["jewels"].values(), *(n["name"] for n in view["nodes"])])), "settings": settings, "custom": sorted(view["custom"] or []),
            "mana": next((f["what"] for f in fails if f["id"].split("@")[0].startswith("mana")), ""), "void": [f"{f['id'].split('@')[0]}: {f['what']}" for f in fails if f["id"].split("@")[0].split(":")[0] in VOID]}


def unfair(a: dict, b: dict, budget_off: str = "", searched: str = "", engine_off: str = "") -> tuple[list[str], list[str]]:
    """(why the pair says nothing about which is better, what to say beside it all the same)."""
    out, beside = [], []
    me = lambda x: x["who"] if a["who"] != b["who"] else x["name"]  # noqa: E731
    both = lambda k, form="{}": f"{form.format(a[k])} against {form.format(b[k])}"  # noqa: E731
    if a["level"] != b["level"]:
        out.append(f"level {both('level')}")
    if abs(a["unspent"] - b["unspent"]) >= POINTS:
        out.append(f"passive points left unspent: {both('unspent', '{:.0f}')}")
    if a["ascended"] != b["ascended"]:
        out.append(f"ascendancy points: {both('ascended')}")
    if a["jewels"] != b["jewels"]:
        both_ways = "tree" in a["searched"] and "tree" in b["searched"]      # a search gives a socket up when its way costs more than the jewel brings
        (beside if both_ways else out).append(f"jewels: {both('jewels')}" + (", as the search of each tree left them" if both_ways else ""))
    if gone := sorted(set(a["slots"]) ^ set(b["slots"])):
        two_handed = all(s.startswith("Weapon") for s in gone)
        (beside if two_handed else out).append(f"only one side wears something in {', '.join(gone)}")
    low, high = sorted((a["price"], b["price"]))
    if high > DEARER * low and high - low >= DIVINES:
        (beside if budget_off else out).append(f"gear for {both('price', '{:,.0f}')} div" + (f" ({budget_off})" if budget_off else ""))
    gone = {id(x): [p for p in x["unpriced"] if not p.startswith(("Charm", "Flask"))] for x in (a, b)}
    if gone[id(a)] != gone[id(b)]:
        (beside if budget_off else out).append("no price for " + "; ".join(f"{', '.join(gone[id(x)][:4])} of {me(x)}" for x in (a, b) if gone[id(x)]) + ", so nobody knows whether the budgets are alike"
                                               + (f" ({budget_off})" if budget_off else ". Price them (item_value.py), then --budget-off \"<what they cost>\""))
    if a["searched"] != b["searched"]:
        (beside if searched else out).append("searched in the end: " + " against ".join(f"{' and '.join(x['searched']) or 'nothing'} of {me(x)}" for x in (a, b)) + (f" ({searched})" if searched else
                                             ", by the logs. An untuned draft beside a finished build shows the search, not the class. Was the file copied or renamed after its search? --searched \"<which search, when>\""))
    if a["class"] != b["class"] and a["ends"] and b["ends"] and (same := a["ends"].keys() & b["ends"].keys()) and len(same) >= ONE_TREE * min(len(a["ends"]), len(b["ends"])):
        (beside if searched else out).append(f"two classes with one tree: {len(same)} of the {min(len(a['ends']), len(b['ends']))} notables and jewel sockets are on both ({', '.join(sorted({a['ends'][i] for i in same})[:6])}). "
                                             + (searched if searched else "One was made from the other, and starts elsewhere: tree_weights.py optimise --from-nothing on each, or --searched \"<how each was searched from an empty tree>\""))
    for x in (a, b):
        if a["who"] != b["who"] and x.get("engine"):
            (beside if engine_off else out).append(x["engine"] + (f" ({engine_off})" if engine_off else ". So this isn't what that class can do: build on it first (python tools/engine.py), or --engine \"<why it can't work here>\""))
    few, many = sorted((a["tried"], b["tried"]))
    if few < FEW and many > HARDER * max(few, 1):
        out.append(f"changes tried for this skill on this class: {both('tried', '{:,}')}. The one with fewer is a draft, not a result")
    settings = {k: (a["settings"].get(k), b["settings"].get(k)) for k in {**a["settings"], **b["settings"]} if a["settings"].get(k) != b["settings"].get(k)}
    if boss := [f"{k}: {v[0] or 'not set'} against {v[1] or 'not set'}" for k, v in settings.items() if ENEMY.search(k)]:
        out.append("the enemy isn't the same: " + "; ".join(sorted(boss)))
    if other := sorted(set(settings) - {k for k in settings if ENEMY.search(k)}):
        beside.append("ticked or set on one side only: " + "; ".join(f"{k} ({settings[k][0] or 'not set'} against {settings[k][1] or 'not set'})" for k in other[:12]))
    if a["custom"] != b["custom"]:
        out.append("lines typed into PoB by hand on one side only: " + "; ".join(sorted(set(a["custom"]) ^ set(b["custom"]))[:6]))
    if bool(a["average"]) != bool(b["average"]):
        beside.append(f"only {me(a if a['average'] else b)} has a simulated fight. Don't hold that average against the other's PoB number: python tools/fights.py play, for both")
    for x in (a, b):
        if x["mana"]:
            out.append(f"{x['name']}: {x['mana']}. A number that can't be kept up is no number")
        if x["void"]:
            out.append(f"{x['name']} fails its check ({'; '.join(x['void'][:3])})")
    return out, beside


def told(a: dict, b: dict, out: list[str], beside: list[str]) -> str:
    lines = [f"{x['name']} ({x['who']}, {x['skill']}, level {x['level']}): {x['dps']:,.0f} Full DPS, {x['life']:,.0f} effective life"
             + (f", its boss in {x['boss_s']:.0f} s" if x["boss_s"] else "") + f"; {x['price']:,.0f} div, {x['jewels']} jewels, {x['tried']:,} changes tried" for x in (a, b)]
    if a["average"] and b["average"]:
        lines.append(f"Simulated fights: {a['average']:,.0f} against {b['average']:,.0f}")
    if out:
        head = ["NOT A FAIR PAIR: nobody can read off these numbers which is better, so don't give the owner the difference or a choice from it."]
        foot = ["Make them equal first: the same level, budget and boss, then the same search on both (quick_build.py search, or gear_tune.py and tree_weights.py), and run this again."]
    else:
        big, small = max(a["dps"], b["dps"]), min(a["dps"], b["dps"])
        head = [f"A FAIR PAIR: {(a if a['dps'] >= b['dps'] else b)['name']} does {big / small:.2f} times the damage." if small else "One side does no damage."]
        foot = ["Clear, travel and buttons aren't in it: hold those side by side too (build_check.py, map_speed.py) before you call one better.",
                "Next, before the owner hears which is better: python tools/last_read.py pack interim"]
    return "\n".join([*head, *lines, *(f"  UNFAIR {x}" for x in out), *(f"  SAY IT {x}" for x in beside), *foot])


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("builds", nargs=2)
    p.add_argument("--budget-off", default="", metavar="WHY", help="why budgets that differ, or that nobody can sum up, are all right here")
    p.add_argument("--searched", default="", metavar="WHICH", help="gear and tree of both were searched, though the logs don't show it")
    p.add_argument("--engine", default="", metavar="WHY", help="why a class's own engine, which tools/engine.py finds, can't work here")
    a = p.parse_args()
    try:
        with ProcessPoolExecutor(2, initializer=metrics.worker) as pool:   # each its own process: the tree is read as the class it is on
            one, two = pool.map(side, *zip(*((b, name or None) for b, _, name in (x.partition("::") for x in a.builds))))
    except (PobError, BadPlan, ValueError, OSError) as e:
        sys.exit(f"could not compare: {e}")
    out, beside = unfair(one, two, a.budget_off, a.searched, a.engine)
    print(told(one, two, out, beside))
    return 1 if out else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
