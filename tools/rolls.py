#!/usr/bin/env python3
"""What the owner's own crafting rolls say about how often each modifier comes, beside the community weights.

  python tools/rolls.py counts <item kind> [text]   own sightings of each modifier, how many the community weights expect, and both together
  python tools/rolls.py show [--last 20]            the rolls recorded last

For tools: `counts(pool)` gives {modifier id: {"seen", "expected"}} from every sure roll, worked out anew at each call.

Rolls record themselves while the owner crafts (Windows; tools/roll_reader.py) and lie in the table `craft_roll`. A roll only tells about the
modifiers that could have landed then: the open side, the item level, the orb's least modifier level, and no second one of a group. Few rolls
prove little, so the community weight counts as five sightings, and own rolls move it only as they add up. Stdlib only.
"""
from __future__ import annotations

import argparse
from collections import defaultdict

import craft_rules
import mods
import records

# What an orb of each family in the table craft_material does to an item, and the least modifier level each orb brings, from that table.
STEPS = {"Orb of Transmutation": "transmute", "Orb of Augmentation": "augment", "Regal Orb": "regal", "Exalted Orb": "exalt", "Chaos Orb": "chaos",
         "Orb of Alchemy": "alchemy", "Orb of Annulment": "annul"}
ORBS = {name: (STEPS[family], least) for name, family, least in craft_rules.tables().execute("select name, family, least_level from craft_material") if family in STEPS}
TRUST = 5   # sightings the community weight is worth


def sure_rolls(pool: str) -> list[dict]:
    """The countable rolls on items of this kind, each with its modifiers: "before", "landed" and "removed"."""
    con = records.connect("rolls", "roll-mods")
    kinds = {b["name"] for b in mods.db.rows(mods.ROOT / "data/item-bases/bases.jsonl") if b["mod_pool"] == pool}
    parts: dict[str, dict[str, list[str]]] = defaultdict(lambda: {"before": [], "landed": [], "removed": []})
    for roll, part, modifier in con.execute("select roll_id, part, modifier_id from craft_roll_mod order by save, line"):
        parts[roll][part].append(modifier)
    return [{"currency": orb, "item_level": level, **parts[i]} for i, base, orb, level in con.execute(
        "select id, base, currency, item_level from craft_roll where sure = 'yes' order by at") if base in kinds and orb in ORBS]


def counts(pool: str, weights: dict[str, float] | None = None, rolls: list[dict] | None = None) -> dict[str, dict]:
    """How often each modifier landed on the owner's items (`seen`), and how often it should have by the weights (`expected`; `weights` instead
    of the community's: {modifier id: weight}). Which side a roll went to is taken as given, so omens that choose it change nothing."""
    every = {m["id"]: m for m in mods.load(pool)}
    weight = weights if weights is not None else {i: m["weight"] for i, m in every.items()}
    out = {i: {"seen": 0, "expected": 0.0} for i in every}
    for r in sure_rolls(pool) if rolls is None else rolls:
        kept, floor = [m for m in r["before"] if m not in r["removed"]], ORBS[r["currency"]][1]
        groups = {g for m in kept for g in every.get(m, {}).get("groups", ())}
        for landed in r["landed"]:
            if landed not in every:
                break
            side = [m for m in every.values() if m["generation_type"] == every[landed]["generation_type"] and m["ilvl"] <= r["item_level"] and not groups & set(m["groups"])]
            top = defaultdict(int)
            for m in side:
                top[m["family"]] = max(top[m["family"]], m["ilvl"])
            could = {m["id"]: weight.get(m["id"]) for m in side if m["ilvl"] >= floor or m["ilvl"] == top[m["family"]]}   # the best tier always stays
            groups |= set(every[landed]["groups"])
            known = sorted(w for w in could.values() if w)
            could = {i: (known[len(known) // 2] if known else 1) if w is None else w for i, w in could.items()}   # no weight known: an ordinary one
            if landed not in could or not sum(could.values()):
                continue
            out[landed]["seen"] += 1
            for i, w in could.items():
                out[i]["expected"] += w / sum(could.values())
    return out


def factor(seen: float, expected: float) -> tuple[float, float, float]:
    """How many times the community weight the true one is, by own rolls and that weight together: likely, and the 95% range around it."""
    a, b = seen + TRUST, expected + TRUST
    edge = lambda z: a * max(0.0, 1 - 1 / (9 * a) + z / (3 * a ** 0.5)) ** 3 / b   # a gamma distribution (Wilson and Hilferty)
    return a / b, edge(-1.96), edge(1.96)


def cmd_counts(a) -> None:
    pool = mods.find_pool(a.pool)
    found, every = counts(pool), {m["id"]: m for m in mods.load(pool)}
    print(f"{pool}: {sum(c['seen'] for c in found.values())} own sightings in {len(sure_rolls(pool))} countable rolls. Community weights are estimates; x1.0 means own rolls agree with them.")
    if any(m["weight"] is None for m in every.values()):
        print("Some modifiers here have no community weight, so they count as ordinary ones.")
    shown = [(i, c) for i, c in found.items() if (c["seen"] or c["expected"] >= 0.5) and a.text.lower() in every[i]["text"].lower()]
    for i, c in sorted(shown, key=lambda x: (every[x[0]]["generation_type"], every[x[0]]["family"], -every[x[0]]["ilvl"])):
        m, (at, low, high) = every[i], factor(c["seen"], c["expected"])
        print(f"  {m['generation_type']} T{m['tier']}  seen {c['seen']:>3}, expected {c['expected']:5.1f}  weight {m['weight']} x{at:.2f} ({low:.2f} to {high:.2f})  {m['text'].replace(chr(10), ' / ')}")


def cmd_show(a) -> None:
    con = records.connect("rolls", "roll-mods")
    total, sure = con.execute("select count(*), coalesce(sum(sure = 'yes'), 0) from craft_roll").fetchone()
    print(f"{total} rolls recorded, {sure} countable.")
    for i, at, base, level, orb, ok, unread in reversed(con.execute(
            "select id, at, base, item_level, currency, sure, unread from craft_roll order by at desc limit ?", (a.last,)).fetchall()):
        print(f"\n{at}  {base}, item level {level or 'not seen'}, {orb or 'orb not seen'}{'' if ok == 'yes' else '  (not counted)'}")
        for part, m in con.execute("select part, modifier_id from craft_roll_mod where roll_id = ? and part <> 'before' order by save, line", (i,)):
            print(f"  {part}: {m}")
        if unread:
            print(f"  not read: {unread}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("counts")
    s.add_argument("pool")
    s.add_argument("text", nargs="?", default="")
    s = sub.add_parser("show")
    s.add_argument("--last", type=int, default=20)
    a = p.parse_args()
    {"counts": cmd_counts, "show": cmd_show}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
