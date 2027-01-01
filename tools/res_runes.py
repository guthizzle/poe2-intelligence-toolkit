#!/usr/bin/env python3
"""Resistance runes on min-maxed gear: which of them the resistance caps really need, and the smallest change to the gear that frees each of the others.

  python tools/res_runes.py <build.xml> --loadout "<name>"

The owner's rule (res-runes-only-where-needed): with the best gear, sockets go to Iron Runes or other defences. A resistance rune stays only where no other way keeps the caps. Each is taken out in turn for
the defensive rune that gives most effective life there. Where that breaks a cap, every suffix of every worn rare is tried as the missing resistance, in the lowest tier that is enough, and the change that costs
the build least is named. One suffix a rune, each counted on top of those before; fractured lines, corrupted items and copies that are on sale as they are stay. It reads only what PoB counts.
Imported by review_checks.py (the check `res-runes`) and gear_search.py (which runes a search may use). PoB: tools/pob_headless.py setup.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import affix_check  # noqa: E402
import build_stages  # noqa: E402
import craft_rules  # noqa: E402
import db  # noqa: E402
import mana_fix  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GIVES = re.compile(r"^\+\d+% to (Fire|Cold|Lightning|Chaos|all Elemental) Resistances?$")
ELEMENTS = ("fire", "cold", "lightning")
DEFENCES = re.compile(r"increased Armour, Evasion and Energy Shield|^\+\d+ to maximum (?:Life|Energy Shield|Mana)$")
CAP = 75
CHAOS = 50        # the owner's floor for chaos resistance in endgame


class Freed(NamedTuple):
    slot: str
    rune: str
    instead: str        # the defensive rune, or "" when nothing keeps the caps without this one
    change: str         # "" when the caps hold without any
    ehp: float          # what both do together, as shares
    dps: float


@lru_cache(None)
def given() -> dict[str, frozenset[str]]:
    """{a rune that gives nothing but resistance: which}. One that raises a maximum is a defence of its own, above the cap."""
    out = {}
    for name, grants in db.game().execute("select name, grants from socketable where target not like '%Sceptre%'"):
        lines = [x.strip() for x in re.split(r"\n| / ", grants) if x.strip()]
        kinds = [m[1].lower() for x in lines if (m := GIVES.match(x))]
        if kinds and all("Resistance" in x for x in lines):
            out[name] = frozenset(ELEMENTS if "all elemental" in kinds else kinds)
    return out


def minmaxed(name: str, level: int) -> bool:
    """Whether a loadout has the best gear there is: full juice and beyond, and no budget or league start version."""
    return build_stages.of(name, level).id in ("full-juice", "super") and not re.search(r"budget|league.?start", name, re.I)


def needed(rune: str, m: dict, chaos: float = CHAOS) -> bool:
    """Whether the build is short of a resistance that this rune gives. True for any other rune."""
    return rune not in given() or any(m[f"{e}_res"] < (chaos if e == "chaos" else CAP) for e in given()[rune])


@lru_cache(None)
def defensive(item_class: str, class_name: str, level: int) -> tuple[str, ...]:
    """The best Iron Rune and the best life, Energy Shield and mana rune for this item."""
    best: dict[str, tuple[int, str]] = {}
    for name, target, needs, grants in db.game().execute("select name, target, coalesce(level, 0), grants from socketable where obtainable != 'no' and coalesce(wear_limit, '') = ''"):
        if needs <= level and DEFENCES.search(grants) and " / " not in grants and craft_rules.socket_fits(target, item_class, class_name):
            kind = re.sub(r"\d+", "#", grants)
            best[kind] = max(best.get(kind, (-1, "")), (needs, name))
    return tuple(sorted(n for _, n in best.values()))


@lru_cache(None)
def tiers(pool: str) -> dict[str, list[dict]]:
    """{resistance: its suffix tiers on this kind of item, lowest first}."""
    out: dict[str, list[dict]] = {}
    for m in db.rows(ROOT / "data/item-mods/mods.jsonl"):
        if m["domain"] == "item" and m["generation_type"] == "suffix" and pool in (m["pools"] or []) and (m.get("weight_in_pool") or {}).get(pool, 1) != 0 and m["ilvl"] <= 82 \
                and (k := re.fullmatch(r"\+\(?[\d-]+\)?% to (Fire|Cold|Lightning|Chaos) Resistance", m["text"])):
            out.setdefault(k[1].lower(), []).append(m)
    return {k: sorted(v, key=lambda m: m["ilvl"]) for k, v in out.items()}


def short(m: dict, base: dict) -> dict[str, float]:
    """{resistance: how much is missing}: under its cap, or under what the build had where that was less already."""
    goals = {**{e: min(CAP, base[f"{e}_res"]) for e in ELEMENTS}, "chaos": min(CHAOS, base["chaos_res"])}
    return {e: g - m[f"{e}_res"] for e, g in goals.items() if m[f"{e}_res"] < g - 1e-6}


def keeps(m: dict, base: dict) -> bool:
    """Whether the build still has what it must have."""
    if short(m, base) or m["rarity"] < min(100, base["rarity"]) - 0.5 or m["spirit_unreserved"] < min(0, base["spirit_unreserved"]):
        return False
    if any(m[a] < min(m[f"req_{a}"], base[a]) for a in ("str", "dex", "int")):
        return False
    return all(at(m) >= min(0.0, at(base)) - 1 for at in (mana_fix.mana_net, mana_fix.life_net))


def worth(m: dict) -> float:
    return math.log(max(m["dps"], 1)) + 0.5 * math.log(max(m["move"], 0.1)) + 0.35 * math.log(max(m["ehp"], 1))


def suffixes(items: dict[str, str], missing: dict[str, float]) -> list[tuple[str, str, str]]:
    """(what changes, slot, the item) for each suffix that could be the one missing resistance, on each worn rare."""
    if len(missing) != 1:
        return []
    (kind, gap), = missing.items()
    out = []
    for slot, raw in items.items():
        got = affix_check.worn_mods(raw) if not slot.startswith("Jewel ") else None
        if not got or "Corrupted" in got[0] or got[0][1].startswith("Listed "):
            continue
        lines, base, mods = got
        row = next(iter(db.where(ROOT / "data/item-bases/bases.jsonl", name=base)), {})
        group = f"{kind.title()}Resistance"
        have = next((m for m in mods if group in m["groups"]), None)
        own = float(re.search(r"\d+", have["text"])[0]) if have else 0
        new = next((t for t in tiers(row.get("mod_pool")).get(kind, []) if float(re.search(r"\d+", mana_fix.middle(t["text"]))[0]) >= own + gap), None)
        if not new:
            continue
        text = mana_fix.middle(new["text"])
        free = not have and sum(m["side"] == "suffix" for m in mods) < 3 and len(mods) < 6 and all(m["side"] in ("prefix", "suffix") for m in mods)
        for m in [have] if have else [None] if free else [m for m in mods if m["side"] == "suffix"]:
            if m and any("{fractured}" in lines[i] for i in m["lines"]):
                continue
            made = affix_check.raised(affix_check.replaced(lines, m["lines"] if m else [], (text,)), new["ilvl"])
            said = " / ".join(re.sub(r"\{[^}]*\}", "", lines[i]) for i in m["lines"]) if m else ""
            out.append((f"{slot}: {said + ' > ' if m else 'a free suffix, '}{text}", slot, affix_check.add_modifier_tags(made) if affix_check.catalyst_of(made) else made))
    return out


def free(pob: Pob, items: dict[str, str], base: dict, level: int) -> list[Freed]:
    """Each resistance rune worn, with what to do about it. Those before stay changed for the next one. items: pob.describe()'s."""
    now, had, out = dict(items), base, []

    def tried(changes: list[dict[str, str]]) -> list[dict | None]:
        moved = {s: r for s, r in now.items() if r != items[s]}
        got = pob.swap_all([{"items": [{"slot": s, "raw": r} for s, r in {**moved, **c}.items()]} for c in changes])
        return [None if isinstance(m, PobError) else m for m in got]

    for slot in sorted(items):
        row = next(iter(db.where(ROOT / "data/item-bases/bases.jsonl", name=(items[slot].strip().split("\n") + [""] * 3)[2].strip())), None)
        for i, rune in enumerate(affix_check.sockets_of(items[slot])):
            if rune not in given():
                continue
            options = []
            for new in defensive(row["item_class"], row["class_name"], level) if row else ():
                runes = affix_check.sockets_of(now[slot])
                try:
                    options.append((new, pob.socket_item(now[slot], [*runes[:i], new, *runes[i + 1:]])["raw"]))
                except PobError:
                    continue
            got = [(m, *o) for m, o in zip(tried([{slot: raw} for _, raw in options]), options) if m]
            if not got:
                continue
            m, new, raw = max(got, key=lambda x: (worth(x[0]), x[0]["ehp"]))
            best = (m, "", {slot: raw}) if keeps(m, base) else None
            if not best:
                ways = suffixes({**now, slot: raw}, short(m, base))
                made = [(x, said, {slot: raw, s: r}) for x, (said, s, r) in zip(tried([{slot: raw, s: r} for _, s, r in ways]), ways) if x and keeps(x, base)]
                best = max(made, key=lambda x: worth(x[0]), default=None)
            if not best:
                out.append(Freed(slot, rune, "", "", 0.0, 0.0))
                continue
            out.append(Freed(slot, rune, new, best[1], best[0]["ehp"] / max(had["ehp"], 1) - 1, best[0]["dps"] / max(had["dps"], 1) - 1))
            now.update(best[2])
            had = best[0]
    return out


def told(f: Freed) -> str:
    if not f.instead:
        return f"{f.slot}: {f.rune} has to stay: no single suffix keeps the caps without it"
    return f"{f.slot}: {f.rune} > {f.instead}" + (f", with {f.change}" if f.change else ", and the caps hold as it is") + f" (effective life {f.ehp:+.1%}, damage {f.dps:+.1%})"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", required=True)
    a = ap.parse_args()
    with Pob() as pob:
        pob.load(a.build)
        if a.loadout not in pob.loadouts():
            raise SystemExit(f"{a.build.name} has {', '.join(pob.loadouts())}")
        info = pob.loadout(a.loadout)
        found = free(pob, pob.describe()["items"] or {}, info["base"], info["context"]["level"])
    print("\n".join(map(told, found)) or "No resistance rune is worn.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
