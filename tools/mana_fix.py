#!/usr/bin/env python3
"""Mana fix: make a loadout sustain its main skill's cost, at the least cost in DPS.

A skill that spends more mana per second than regen and leech give back stops
in the middle of a pack. This re-rolls rare gear until PoB says the loadout
breaks even, on long-lived PoB processes that swap gear and supports in place
(tools/pob_headless.py), so one check costs about 0.05 s instead of a full
build reload.

Order of fixes (owner, 2026-12-21: giving up a support for efficiency is bad):
  1. rare gear, one slot at a time, best gain first. Supports stay as they are.
  2. if gear is not enough, the cheapest support swap is REPORTED, not made.
     --allow-support-swap makes it. Efficiency supports are only tried with
     --allow-efficiency on top.

Usage:
  python tools/mana_fix.py <build.xml> [--loadout "Tiers 11-15 (lvl 86)"] [--level 86]
      [--ilvl 82] [--slots "Ring 1,Ring 2"] [--rarity-min 100] [--sup-tier 5]
      [--lineage] [--allow-support-swap] [--allow-efficiency]
      [--workers 4] [--out result.json] [--write new.xml]

--write saves a copy of the build with the changes in that loadout and reloads
it in PoB to check that the numbers match; it never writes over the input.
Exit code 0 when the loadout sustains, 1 when it does not.

PoB leaves mana on kill, flasks and Remnants out of regen and leech. Give them
yourself: --kill-recover 2 --kill-rate 1.5 is "Recover 2% of maximum Mana on
Kill" at 1.5 kills a second (use 0 kills for a boss), --extra-mana 40 is 40
mana per second from anything else, such as a flask that is always up. Rares are priced at the middle of each
mod's roll, up to 3 prefixes and 3 suffixes; runes, anoints and the base's
own implicits are kept. Only released, normally rolled mods are used.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_xml  # noqa: E402
from pob_headless import POB, ROOT, Pob, PobError  # noqa: E402
import db  # noqa: E402
import obtainable  # noqa: E402
import support_check  # noqa: E402

SLOTS = ["Ring 1", "Ring 2", "Amulet", "Belt", "Gloves", "Helmet", "Boots", "Body Armour",
         "Weapon 1", "Weapon 2", "Weapon 1 Swap", "Weapon 2 Swap"]
JEWELLERY = {"Ring", "Amulet", "Belt"}
KEEP = re.compile(r"^(Sockets|Rune|Catalyst|CatalystQuality|Quality|Item Level|LevelReq|Implicits|Radius|Evasion|"
                  r"Energy Shield|Armour|Ward|Spirit|Unique ID|Crafted|Prefix|Suffix)\b.*:")
SHORTLIST = 16


class Workers:
    """Identical PoB processes; map() spreads swaps over them."""

    def __init__(self, n: int, build: str, loadout: str | None, level: int | None):
        def start(_):
            pob = Pob()
            info = pob.load(build)
            if loadout:
                info = pob.loadout(loadout, level)
            return pob, info
        self.pool = ThreadPoolExecutor(n)
        started = list(self.pool.map(start, range(n)))
        self.pobs = [p for p, _ in started]
        self.info = started[0][1]
        self.base = self.info["base"]
        self.level = started[0][1]["context"]["level"]
        self.free = SimpleQueue()
        for p in self.pobs:
            self.free.put(p)
        self.checks = 0

    def _one(self, change: dict) -> dict | None:
        pob = self.free.get()
        try:
            return pob.swap(**change)
        except PobError:
            if pob.p.poll() is not None:
                raise
            return None  # PoB rejects this change (unknown gem or item text)
        finally:
            self.free.put(pob)

    def map(self, changes: list[dict]) -> list[dict | None]:
        self.checks += len(changes)
        return list(self.pool.map(self._one, changes))

    def apply(self, change: dict) -> dict:
        self.base = list(self.pool.map(lambda p: p.apply(**change), self.pobs))[0]
        return self.base

    def watch(self, skills: list[str]) -> None:
        """From now on every answer has these skills' own numbers too, under "skills"."""
        if skills:
            for p in self.pobs:
                p.watch(skills)
            self.base = self.pobs[0].swap()

    def close(self):
        for p in self.pobs:
            p.close()
        self.pool.shutdown()


# ---------- what counts as better

EXTRA = {"flat": 0.0, "per_pool": 0.0, "life": 0.0}  # mana and life per second PoB does not count, set from the command line; life below 0 is spent


def mana_net(m: dict) -> float:
    return (m["mana_regen"] + m["mana_leech"] + EXTRA["flat"] + EXTRA["per_pool"] * m["mana"]
            - m["mana_cost_ps"])


def life_net(m: dict) -> float:
    """Only counts when the skill costs life (Lifetap), or something PoB doesn't know of does."""
    return m["life_regen"] + m["life_leech"] + EXTRA["life"] - m["life_cost_ps"] if m["life_cost_ps"] > 0 or EXTRA["life"] < 0 else 0.0


def laid(casts: list[dict], gain: float, pool: float) -> dict | None:
    """Mana for a skill whose areas have a limit, such as Doedre's Undoing curses: lay them all, then only renew what runs out.

    casts: Pob.costs(). gain: mana back a second. Every other curse in the build is cast once too and renewed when it ends.
    None when no skill has a limit. {"skill", "areas", "casts" and "mana": to open, "opening_s", "wait_s": spent waiting for mana while
    opening, "low": the least mana left, "every_s": how often the limited skill is renewed, "upkeep_ps": mana a second after that}
    """
    used = [c for c in casts if not c["triggered"] and c["mana"] > 0 and c["duration"] > 0 and c["speed"] > 0]
    main = max((c for c in used if c["limit"]), key=lambda c: c["mana"], default=None)
    if not main:
        return None
    others = list({c["name"]: c for c in used if c["curse"] and not c["limit"]}.values())
    lay = math.ceil(main["limit"] / main["areas"])
    left, low, waited, at = pool, pool, 0.0, 0.0
    for c in [main] * lay + others:
        if left < c["mana"] and gain > 0:
            wait = (c["mana"] - left) / gain
            left, waited, at = c["mana"], waited + wait, at + wait
        left -= c["mana"]
        low = min(low, left)
        step = 1 / c["speed"]
        left, at = min(pool, left + gain * step), at + step
    # nobody can cast faster than the cast speed, however short the area lasts
    every = max(main["duration"] / lay, 1 / main["speed"])
    return {"skill": main["name"], "areas": main["limit"], "casts": lay + len(others), "mana": lay * main["mana"] + sum(c["mana"] for c in others), "opening_s": at, "wait_s": waited, "low": max(0.0, low),
            "every_s": every, "upkeep_ps": main["mana"] / every + sum(c["mana"] / c["duration"] for c in others), "left": max(0.0, left)}


def sustains(m: dict) -> bool:
    return mana_net(m) >= 0 and life_net(m) >= 0


def score(m: dict | None, need: dict) -> float:
    """Log damage, speed and eHP, minus penalties for the rules a loadout must keep."""
    if not m or m["dps"] <= 0:
        return -1e9
    s = math.log(m["dps"]) + 0.5 * math.log(max(m["move"], 0.1)) + 0.35 * math.log(max(m["ehp"], 1))
    short = sum(max(0, 75 - m[r]) for r in ("fire_res", "cold_res", "lightning_res"))
    s -= 0.1 * short + (0.5 if short else 0)
    short = sum(max(0, m[f"req_{a}"] - m[a]) for a in ("str", "dex", "int"))
    s -= 0.01 * short + (0.3 if short else 0)
    if m["spirit"] < need["spirit"]:
        s -= 1.0
    s -= 0.02 * max(0, need["rarity"] - m["rarity"])
    for net in (mana_net(m), life_net(m)):
        if net < 0:
            s -= 1.0 - 0.02 * net
    return s


# ---------- rare gear

def middle(text: str) -> str:
    def mid(m):
        v = (float(m.group(1)) + float(m.group(2))) / 2
        return f"{v:g}" if abs(v) < 10 else str(round(v))
    return re.sub(r"\((-?\d+(?:\.\d+)?)[-—](-?\d+(?:\.\d+)?)\)", mid, text)


def best(text: str) -> str:
    """Each range at its top. On craftable lines that is the number further from zero, also for "reduced": those all help."""
    return re.sub(r"\((-?\d+(?:\.\d+)?)[-—](-?\d+(?:\.\d+)?)\)", lambda m: max(m.group(1), m.group(2), key=lambda x: abs(float(x))), text)


class Gear:
    def __init__(self, ilvl: int, turned: set[str] = frozenset()):
        """turned: bases that this character's passives make of worn items (obtainable.turned_bases); nobody else is offered them."""
        self.turned = turned
        bases = [b for b in db.rows(ROOT / "data/item-bases/bases.jsonl")
                 if b["domain"] == "item" and b["release_state"] == "released" and (b["name"] in turned or b["name"] not in obtainable.never_rare())]
        self.bases = {b["name"]: b for b in bases}
        self.ilvl = ilvl
        self.families: dict[str, list[dict]] = {}
        for mod in db.rows(ROOT / "data/item-mods/mods.jsonl"):
            if mod["domain"] != "item" or mod["generation_type"] not in ("prefix", "suffix") or mod["ilvl"] > ilvl:
                continue
            for pool in mod["pools"] or []:
                weight = (mod.get("weight_in_pool") or {}).get(pool)
                if weight is None or weight > 0:
                    self.families.setdefault(pool, []).append(mod)
        for pool, mods in self.families.items():
            best: dict[tuple, dict] = {}
            for mod in mods:
                key = (mod["generation_type"], mod["family"])
                if key not in best or mod["ilvl"] > best[key]["ilvl"]:
                    best[key] = mod
            self.families[pool] = list(best.values())

    def shells(self, raw: str, level: int) -> list[tuple[dict, str]]:
        """The item without its rolled mods, on its own base and, for jewellery, on others."""
        lines = raw.strip().split("\n")
        base = self.bases.get(lines[2])
        if not base:
            return []
        at = next(i for i, l in enumerate(lines) if l.startswith("Implicits:"))
        n = int(lines[at].split(":")[1])
        head, implicits = lines[:at], lines[at + 1:at + 1 + n]
        # a new roll is a new item: the game's id and PoB's old affix list no longer describe it
        head = [l for l in head if not re.match(r"(Unique ID|Prefix|Suffix):", l)]
        out = [(base, "\n".join(head + [f"Implicits: {n}"] + implicits))]
        if base["item_class"] in JEWELLERY:
            added = [l for l in implicits if "{enchant}" in l or "{rune}" in l]
            head = [l for l in head if not l.startswith("LevelReq")]
            for b in self.bases.values():
                if b["mod_pool"] == base["mod_pool"] and b["drop_level"] <= level and b is not base:
                    own = [x for i in b["implicits"] or [] for x in middle(i["text"]).split("\n")]
                    out.append((b, "\n".join(head[:2] + [b["name"]] + head[3:]
                                             + [f"Implicits: {len(added) + len(own)}"] + added + own)))
        return out

    def best_rare(self, w: Workers, slot: str, raw: str, level: int, need: dict) -> tuple[float, dict, str] | None:
        def items(texts):
            return [{"items": [{"slot": slot, "raw": t}]} for t in texts]

        def text(shell, mods):  # the item level is raised to what its highest roll needs
            need = max([m["ilvl"] for m in mods] or [0])
            shell = re.sub(r"(?m)^Item Level: (\d+)$", lambda x: f"Item Level: {max(int(x[1]), need)}", shell)
            return "\n".join([shell] + [middle(m["text"]) for m in mods])

        shells = self.shells(raw, level)
        if not shells or not self.families.get(shells[0][0]["mod_pool"]):
            return None
        res = w.map(items([s for _, s in shells]))
        k = max(range(len(shells)), key=lambda i: score(res[i], need))
        base, shell = shells[k]
        fams = self.families[base["mod_pool"]]
        res = w.map(items([text(shell, [m]) for m in fams]))
        order = sorted(range(len(fams)), key=lambda i: -score(res[i], need))[:SHORTLIST]
        cands, chosen, best = [fams[i] for i in order], [], None
        while True:
            count = {t: sum(m["generation_type"] == t for m in chosen) for t in ("prefix", "suffix")}
            taken = {g for m in chosen for g in m["groups"]}
            open_ = [m for m in cands if count[m["generation_type"]] < 3 and not taken & set(m["groups"])]
            if not open_:
                return best
            res = w.map(items([text(shell, chosen + [m]) for m in open_]))
            i = max(range(len(open_)), key=lambda j: score(res[j], need))
            chosen.append(open_[i])
            if best is None or score(res[i], need) > best[0]:
                best = (score(res[i], need), res[i], text(shell, chosen))


# ---------- supports (only when gear is not enough)

def support_gems(max_tier: int, lineage: bool, efficiency: bool) -> dict[str, str]:
    """name -> family, for every support the build may use."""
    text = (POB / "src" / "Data" / "Gems.lua").read_text(encoding="utf-8")
    exists = set(obtainable.allowed("supports"))  # PoB still lists supports 1.0 removed
    out = {}
    for block in re.split(r"\n\t\},\n", text):
        name = re.search(r'\bname = "([^"]+)"', block)
        if not name or "support = true" not in block or name[1] not in exists:
            continue
        tier = int((re.search(r"\bTier = (\d+)", block) or [0, 0])[1])
        family = (re.search(r'gemFamily = "([^"]*)"', block) or ["", name[1]])[1]
        if (tier == 0 and not lineage) or tier > max_tier or (family == "Efficiency" and not efficiency):
            continue
        out[name[1]] = family
    return out


# Supports that turn a skill you hold down into one you wait for look cheap only because it is used less
WAITS = re.compile(r"can only be used after|cannot be used until|gain a long Cooldown")


def best_support_swap(w: Workers, group: dict, names: dict[str, str], need: dict):
    """The one support swap on the main skill that scores best."""
    gems = group["gems"]
    fam = lambda n: names.get(n, re.sub(r" (I|II|III|IV|V)$", "", n))
    active, bodies = support_check.load(str(POB / "src"))
    rules = active.get(gems[0]["name"]) or set()
    trials = []
    for i, gem in enumerate(gems, 1):
        if not gem.get("support"):
            continue
        others = {fam(g["name"]) for j, g in enumerate(gems, 1) if j != i}
        trials += [(gem["name"], n, i) for n, f in names.items()
                   if f not in others and n != gem["name"] and not WAITS.search(bodies.get(n, "")) and not support_check.blocked_by(n, bodies.get(n, ""), rules)]
    res = w.map([{"gems": [{"group": group["index"], "index": i, "name": n}]} for _, n, i in trials])
    if not trials:
        return None
    k = max(range(len(trials)), key=lambda i: score(res[i], need))
    old, new, index = trials[k]
    return old, new, index, res[k]


# ---------- writing the result

def write_copy(src: str, dst: str, loadout: str | None, level: int, items: dict[str, str],
               gems: dict[int, str], group: dict) -> None:
    tree = build_xml.parse(src)
    root = tree.getroot()

    def key(s, i):  # trees go by position (their id attribute repeats), the other sets by id
        return str(i) if s.tag == "Spec" else s.get("id") or str(i)

    def active(section, child, attr):
        sec = root.find(section)
        sets = sec.findall(child)
        if loadout:
            for i, s in enumerate(sets, 1):
                if s.get("title") == loadout:
                    sec.set(attr, key(s, i))
                    return s
        want = sec.get(attr)
        return next((s for i, s in enumerate(sets, 1) if key(s, i) == want), sets[0] if sets else sec)

    item_set, skill_set = active("Items", "ItemSet", "activeItemSet"), active("Skills", "SkillSet", "activeSkillSet")
    active("Tree", "Spec", "activeSpec"), active("Config", "ConfigSet", "activeConfigSet")
    root.find("Build").set("level", str(level))
    sec = root.find("Items")
    for slot, raw in items.items():
        new_id = str(max([int(i.get("id")) for i in sec.findall("Item")] + [0]) + 1)
        item = ET.Element("Item", {"id": new_id})
        item.text = "\n" + raw + "\n"
        sec.insert(len(sec.findall("Item")), item)
        next(s for s in item_set.findall("Slot") if s.get("name") == slot).set("itemId", new_id)
    if gems:
        names = [g["name"] for g in group["gems"]]
        skill = next(s for s in skill_set.findall("Skill") if [g.get("nameSpec") for g in s.findall("Gem")] == names)
        for index, name in gems.items():
            gem = skill.findall("Gem")[index - 1]
            for a in ("gemId", "skillId", "variantId"):
                gem.attrib.pop(a, None)
            gem.set("nameSpec", name)  # level and quality stay, as in the PoB check
    build_xml.write(tree, dst)


def brief(m: dict) -> dict:
    return {"full_dps": round(m["dps"]), "ehp": round(m["ehp"]), "mana_net": round(mana_net(m), 1),
            "mana_cost_ps": round(m["mana_cost_ps"], 1), "life_net": round(life_net(m), 1),
            "res": [m["fire_res"], m["cold_res"], m["lightning_res"]], "rarity": round(m["rarity"])}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build")
    ap.add_argument("--loadout")
    ap.add_argument("--level", type=int)
    ap.add_argument("--ilvl", type=int, default=82)
    ap.add_argument("--slots", help="comma list; default every slot holding a rare")
    ap.add_argument("--rarity-min", type=float, help="default: the lower of what the loadout has now and 100")
    ap.add_argument("--sup-tier", type=int, default=5)
    ap.add_argument("--lineage", action="store_true")
    ap.add_argument("--allow-support-swap", action="store_true")
    ap.add_argument("--allow-efficiency", action="store_true")
    ap.add_argument("--kill-recover", type=float, default=0, help="%% of maximum mana recovered per kill")
    ap.add_argument("--kill-rate", type=float, default=0, help="kills per second you assume")
    ap.add_argument("--extra-mana", type=float, default=0, help="other mana per second PoB does not count")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out")
    ap.add_argument("--write")
    a = ap.parse_args()
    if a.write and Path(a.write).resolve() == Path(a.build).resolve():
        ap.error("--write must not be the input file")

    EXTRA.update(flat=a.extra_mana, per_pool=a.kill_recover / 100 * a.kill_rate)

    t0 = time.time()
    w = Workers(a.workers, a.build, a.loadout, a.level)
    ready = time.time() - t0
    level = w.level
    say = lambda *x: print(*x, flush=True)
    try:
        before = w.base
        need = {"spirit": before["spirit"],
                "rarity": min(before["rarity"], 100) if a.rarity_min is None else a.rarity_min}
        say("before", json.dumps(brief(before)))
        desc = w.pobs[0].describe()
        group = next(g for g in desc["groups"] if g["main"])
        rares = {s: r for s, r in desc["items"].items() if s in SLOTS and r.startswith("Rarity: RARE")}
        if a.slots:
            rares = {s: rares[s] for s in (x.strip() for x in a.slots.split(",")) if s in rares}
        items, gems, fallback = {}, {}, None

        if not sustains(before):
            gear = Gear(min(a.ilvl, level + 2))
            left = dict(rares)
            while left and not sustains(w.base):
                # every slot again each round: what the last slot fixed changes what the next is worth
                found = {s: gear.best_rare(w, s, r, level, need) for s, r in left.items()}
                short = lambda m: min(0, mana_net(m)) + min(0, life_net(m))
                found = {s: f for s, f in found.items()
                         if f and f[0] > score(w.base, need) + 1e-4 and short(f[1]) > short(w.base)}
                if not found:
                    break
                slot = max(found, key=lambda s: found[s][0])
                items[slot] = found[slot][2]
                del left[slot]
                say("gear", slot, json.dumps(brief(w.apply({"items": [{"slot": slot, "raw": items[slot]}]}))))
        if not sustains(w.base):
            names = support_gems(a.sup_tier, a.lineage, a.allow_efficiency)
            for _ in range(sum(bool(g.get("support")) for g in group["gems"])):
                swap = best_support_swap(w, w.pobs[0].describe()["groups"][group["index"] - 1], names, need)
                if not swap or score(swap[3], need) <= score(w.base, need) + 1e-4:
                    break
                if not a.allow_support_swap:
                    fallback = {"drop": swap[0], "add": swap[1], **brief(swap[3])}
                    say("not enough from gear; best support swap (not made):", json.dumps(fallback))
                    break
                gems[swap[2]] = swap[1]
                now = w.apply({"gems": [{"group": group["index"], "index": swap[2], "name": swap[1]}]})
                say("support", swap[0], "->", swap[1], json.dumps(brief(now)))
                if sustains(now):
                    break

        after, secs = w.base, time.time() - t0
        say("after ", json.dumps(brief(after)), "SUSTAINS" if sustains(after) else "SHORT")
        say(f"{w.checks} PoB checks in {secs - ready:.0f} s on {a.workers} processes (+{ready:.0f} s to start)")
        if a.write:
            write_copy(a.build, a.write, a.loadout, level, items, gems, group)
            again = w.pobs[0].load(a.write)["base"]
            off = [k for k in after if abs(again[k] - after[k]) > 1e-6 * max(1, abs(after[k]))]
            say(f"wrote {a.write}:", "reload matches" if not off else f"RELOAD DIFFERS in {off}")
            if off:
                return 2
        if a.out:
            Path(a.out).write_text(json.dumps({
                "loadout": a.loadout, "assumed_extra_mana": EXTRA, "sustains": sustains(after), "before": before, "after": after, "items": items,
                "gems": {str(k): v for k, v in gems.items()}, "support_swap_not_made": fallback,
                "checks": w.checks, "seconds": round(secs, 1)}, indent=1) + "\n", encoding="utf-8")
        return 0 if sustains(after) else 1
    finally:
        w.close()


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
