#!/usr/bin/env python3
"""Look up the modifiers an item can roll, with tiers, weights, odds and where each weight came from.

  python tools/mods.py quarterstaves                      every rollable mod type, best tier first
  python tools/mods.py "Dreaming Quarterstaff" physical   only mods whose text contains "physical"
  python tools/mods.py amulets rarity --ilvl 75 --floor 44
  python tools/mods.py wands-fire --side suffix --source desecrated
  python tools/mods.py --pools ["text"]                   pool names, with where their weights come from

The first argument is a base type or a pool name (data/item-mods/pools/). "odds" is the chance that
one random roll on an empty prefix or suffix slot is that tier, after --ilvl (item level) and --floor
(the orb's minimum modifier level: Greater Transmute/Augment 44, Perfect 70, Greater
Regal/Exalt/Chaos 35, Perfect 50) have removed tiers. A mod whose group is already on the item
can't roll: name it with --has to leave it out of the odds.

Weight sources:
  poe2db       data/item-mods weight (R-0650)
  coe          Craft of Exile (R-0374), used only where poe2db has none
  coe (equal)  Craft of Exile gives every mod of the pool the same weight: treat odds as an estimate
  ... x notes  that weight times what the patch notes published, until the site shows a new one (PATCHED)
  assumed      new in the patch and not weighted by either site: the middle weight of its side (NEW). A guess
  unknown      neither site has it (Craft of Exile's placeholder 1 counts as unknown); no odds shown
Desecrated, corrupted and essence mods have no published weights.
Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import mod_weights  # noqa: E402
import toolkit  # noqa: E402
from mod_weights import shape  # noqa: E402, F401  every tool knows it by this name

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / "data/item-mods/mods.jsonl"
SOURCES = ["item", "desecrated", "conquerors", "corrupted"]


def load(pool: str, source: str = "item") -> list[dict]:
    """Every mod of the pool from one source, each with weight (or None) and weight_source."""
    out, con = [], db.game()
    weights = {i: (w, said) for i, w, said in con.execute("select modifier_id, case basis when 'borrowed' then null else weight end, said from craft_weight where pool = ?", (pool,))}
    for m in db.rows(MODS, part=("pool_modifier", "pool", pool)):
        if pool not in m["pools"] or (m["generation_type"] != "corrupted" if source == "corrupted" else
                                      not mod_weights.ordinary(m) if source == "item" else m["domain"] != source or m["generation_type"] not in ("prefix", "suffix")):
            continue
        own = m["weight_in_pool"].get(pool)
        m["weight"], m["weight_source"] = weights[m["id"]] if source == "item" else (own, "unknown" if own is None else "poe2db")
        m["tier"] = m["tier_in_pool"].get(pool, 1)
        out.append(m)
    return out


def odds(mods: list[dict], ilvl: int, floor: int, has: list[str]) -> dict[str, float]:
    """Chance per roll of each mod id on its own side; {} for a side with an unknown weight."""
    live = [m for m in mods if m["ilvl"] <= ilvl]
    top = defaultdict(int)
    for m in live:
        top[m["family"], m["generation_type"]] = max(top[m["family"], m["generation_type"]], m["ilvl"])
    taken = {g for m in mods for g in m["groups"] if any(h.lower() in m["text"].lower() for h in has)}
    out = {}
    for side in ("prefix", "suffix"):
        # The floor never removes a mod's best available tier.
        pool = [m for m in live if m["generation_type"] == side and not taken & set(m["groups"])
                and (m["ilvl"] >= floor or m["ilvl"] == top[m["family"], side])]
        if any(m["weight"] is None for m in pool):
            continue
        total = sum(m["weight"] for m in pool)
        out.update({m["id"]: m["weight"] / total for m in pool if total})
    return out


@cache
def bases() -> list[tuple[str, str, str]]:
    """(name, class, pool) of every base that rolls modifiers, by name. Some names stand for several bases."""
    return db.game().execute("select b.name, c.name, b.pool from item_base b join item_class c on c.class = b.class where b.pool is not null order by b.name, b.id").fetchall()


@cache
def pools() -> frozenset[str]:
    return frozenset(p for p, in db.game().execute("select id from pool"))


def find_pool(name: str) -> str:
    key = name.lower().replace(" ", "-")
    if key in pools():
        return key
    word = re.compile(rf"\b{re.escape(name)}\b", re.I)
    if hit := next((pool for base, kind, pool in bases() if word.search(f"{base} | {kind} | {pool}")), None):
        return hit
    near = sorted(p for p in pools() if any(w[:5] in p for w in key.split("-")))
    sys.exit(f"no base or pool {name!r}." + (f" Close pools: {', '.join(near)}" if near else " See --pools."))


def nothing(base: str, pool: str, mods: list[dict], a: argparse.Namespace) -> list[str]:
    """What to say when no row is left: which filter hid the matches, and which other sources have some."""
    def named(rows: list[dict]) -> list[dict]:
        return [m for m in rows if a.text.lower() in m["text"].lower() and (not a.side or m["generation_type"] in (a.side, "corrupted"))]
    out = [f"no {a.source} mod matches"]
    hidden = named(mods)
    if hidden and min(m["ilvl"] for m in hidden) > a.ilvl:
        out.append(f"  {len(hidden)} need a higher item level: --ilvl {min(m['ilvl'] for m in hidden)} shows the first")
    elif hidden:
        out.append(f"  {len(hidden)} are left out by --floor or --has")
    for source in SOURCES:
        found = named(load(pool, source)) if source != a.source else []
        if found:
            text = f' "{a.text}"' if a.text else ""
            out.append(f'  {len(found)} {source}: python tools/mods.py "{base}"{text} --source {source}')
    return [*out, toolkit.DECIDE]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?", help="base type or pool name")
    ap.add_argument("text", nargs="?", default="", help="only mods whose text contains this")
    ap.add_argument("--ilvl", type=int, default=82, help="item level (default 82)")
    ap.add_argument("--floor", type=int, default=0, help="the orb's minimum modifier level")
    ap.add_argument("--has", action="append", default=[], help="text of a mod already on the item (repeatable)")
    ap.add_argument("--side", choices=["prefix", "suffix"])
    ap.add_argument("--source", default="item", choices=SOURCES)
    ap.add_argument("--pools", action="store_true", help="list pools and their weight sources")
    a = ap.parse_args()

    if a.pools:
        for p in sorted(pools()):
            if (a.base or "") in p:
                count = defaultdict(int)
                for m in load(p):
                    count[m["weight_source"]] += 1
                print(f"{p:34}" + ", ".join(f"{v} {k}" for k, v in sorted(count.items(), key=lambda x: -x[1])))
        return
    if not a.base:
        ap.error("name a base or pool, or use --pools")

    pool = find_pool(a.base)
    mods = load(pool, a.source)
    chance = odds(mods, a.ilvl, a.floor, a.has) if a.source == "item" else {}
    counted = {m["generation_type"] for m in mods if m["id"] in chance}  # a side with an unknown weight has no odds, but is still listed
    rows = [m for m in mods if a.text.lower() in m["text"].lower() and m["ilvl"] <= a.ilvl
            and (not a.side or m["generation_type"] == a.side) and (m["generation_type"] not in counted or m["id"] in chance)]
    print(f"{pool} (item level {a.ilvl}, floor {a.floor}) · {a.source} mods · full page: data/item-mods/pools/{pool}.md")
    print(f"{'side':7}{'tier':6}{'ilvl':>4}  {'weight':>7}  {'odds':>7}  {'weight from':12} mod (group)")
    for m in sorted(rows, key=lambda m: (m["generation_type"], m["family"], m["tier"])):
        w = "?" if m["weight"] is None else f"{m['weight']:g}"
        o = f"{chance[m['id']]:.2%}" if m["id"] in chance else "?"
        print(f"{m['generation_type']:7}T{m['tier']:<5}{m['ilvl']:>4}  {w:>7}  {o:>7}  {m['weight_source']:12} "
              f"{m['text'].replace(chr(10), ' / ')} ({', '.join(m['groups'])})")
    if a.source == "item" and any(m["id"] not in chance for m in rows):
        print(f"?: no odds, because some weights are unknown here. {toolkit.DECIDE}")
    if not rows:
        print("\n".join(nothing(a.base, pool, mods, a)))
    elif chance:
        for side in ("prefix", "suffix"):
            total = sum(chance.get(m["id"], 0) for m in rows if m["generation_type"] == side)
            if total and a.text:
                print(f"any of the {side}es above: {total:.2%} per roll")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
