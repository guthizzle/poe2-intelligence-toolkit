#!/usr/bin/env python3
"""Build data/skill-gems-1_0/ from Path of Building (PoE2) data plus the
1.0.0 patch-note change index (research/raw R-0005).

Usage:
  python tools/gem_catalogue.py

Needs `lupa` (pip install lupa): PoB's skill files are Lua code, not plain data.
Reads vendor/pob-poe2/ and, for what changed since 0.5, vendor/pob-poe2-old/
(tools/pob_sync.py, then again with --old). Writes only
data/skill-gems-1_0/.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import pob_sync  # noqa: E402
import poe2db_gems  # noqa: E402


ROOT = Path(__file__).resolve().parent.parent
POB = pob_sync.folder()
OUT = ROOT / "data" / "skill-gems-1_0"

# PoB has no level requirement for lineage supports (it reads as 0); the game
# does, almost always 65 (R-0394, the owner's in-game gem text and poe2db).
LINEAGE_LEVELS = OUT / "lineage-levels.tsv"
SECOND = "With Advanced Thaumaturgy (Gemling Legionnaire) also: "    # the effect of quality that passive adds


def lineage_levels() -> dict:
    if not LINEAGE_LEVELS.exists():
        return {}
    rows = LINEAGE_LEVELS.read_text(encoding="utf-8").splitlines()[1:]
    return dict(r.split("\t") for r in rows if r)


def lineage_requirement(level: str) -> str:
    """A lineage gem's level; for an unknown one, what most of the others need."""
    if level != "unknown":
        return level
    known = [v for v in lineage_levels().values() if v != "unknown"]
    if not known:
        return level
    usual = max(set(known), key=known.count)
    return f"unknown (treat as {usual}: {known.count(usual)} of the other {len(known)} are)"


RAW_NOTES = ROOT / "research" / "raw" / "2026-12-11_poe2-1.0.0-gem-change-index.md"
SKILL_FILES = ("act_str", "act_dex", "act_int", "sup_str", "sup_dex", "sup_int", "other")
SLUG = re.compile(r"[^a-z0-9]+")


def norm(o):
    """Stable, JSON-safe copy (mixed int/str keys become strings)."""
    if isinstance(o, dict):
        return {str(k): norm(v) for k, v in o.items()}
    if isinstance(o, list):
        return [norm(v) for v in o]
    return o


def fingerprint(g: dict, skills: dict) -> str:
    granted = [g.get(k) for k in GRANT_KEYS if g.get(k)]
    return json.dumps(norm({"g": g, "s": [skills.get(x) for x in granted]}), sort_keys=True, default=str)


GRANT_KEYS = ("grantedEffectId", "secondaryGrantedEffectId", "additionalGrantedEffectId1",
              "additionalGrantedEffectId2", "additionalGrantedEffectId3")


def slug(s: str) -> str:
    return SLUG.sub("-", s.lower().replace("'", "")).strip("-")


# ---------------------------------------------------------------- Lua loading

def py(o):
    """Lua table -> dict/list, recursively."""
    if hasattr(o, "items") and not isinstance(o, (dict, str)):
        d = {k: py(v) for k, v in o.items()}
        if d and all(isinstance(k, int) for k in d) and sorted(d) == list(range(1, len(d) + 1)):
            return [d[i] for i in range(1, len(d) + 1)]
        return d
    return o


def load_pob(root: Path):
    try:
        from lupa import LuaRuntime
    except ImportError:
        sys.exit("gem_catalogue.py needs lupa: pip install lupa")
    data = root / "src" / "Data"
    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute("""
      local names = {__index=function(t,k) return k end}
      SkillType = setmetatable({}, names)
      KeywordFlag = setmetatable({}, {__index=function() return 0 end})
      ModFlag = setmetatable({}, {__index=function() return 0 end})
      bit = {bor=function() return 0 end, band=function() return 0 end}
    """)
    gems = L.execute((data / "Gems.lua").read_text(encoding="utf-8"))
    skills = L.table()
    stub = L.eval("function(...) return {...} end")
    for name in SKILL_FILES:
        L.execute((data / "Skills" / f"{name}.lua").read_text(encoding="utf-8"))(skills, stub, stub, stub)
    # statMap/baseMods hold Lua functions and mod objects; drop them before converting.
    strip = L.eval("""function(skills)
      for _, s in pairs(skills) do
        s.baseMods = nil; s.preDamageFunc = nil; s.minionList = nil
        for _, set in pairs(s.statSets or {}) do set.statMap = nil; set.baseMods = nil end
      end
    end""")
    strip(skills)
    return L, py(gems), py(skills)


class Describer:
    """Renders stat ids into game text using PoB's StatDescriptions files."""

    def __init__(self, L, root: Path):
        self.L = L
        self.dir = root / "src" / "Data" / "StatDescriptions"
        self.cache: dict[str, dict] = {}

    def scope(self, name: str):
        if name not in self.cache:
            f = self.dir / f"{name}.lua"
            if not f.exists():
                f = self.dir / "Specific_Skill_Stat_Descriptions" / f"{name}.lua"
            self.cache[name] = py(self.L.execute(f.read_text(encoding="utf-8"))) if f.exists() else {}
        return self.cache[name]

    @staticmethod
    def _apply(k: str, x: float) -> float:
        table = {
            "negate": lambda v: -v, "double": lambda v: v * 2, "negate_and_double": lambda v: -2 * v,
            "times_twenty": lambda v: v * 20, "multiply_by_four": lambda v: v * 4,
            "multiply_by_one_hundred": lambda v: v * 100, "plus_two_hundred": lambda v: v + 200,
            "multiplicative_damage_modifier": lambda v: v + 100, "multiplicative_permyriad_damage_modifier": lambda v: v / 100 + 100,
            "add_one": lambda v: v + 1, "subtract_one": lambda v: v - 1,
            "one_hundred_divide_by_value": lambda v: 100 / v if v else 0,
        }
        if k in table:
            return table[k](x)
        m = re.match(r"(per_minute_to_per_second|milliseconds_to_seconds|deciseconds_to_seconds|divide_by_([a-z_]+?))(_and_negate)?(_\d+dp)?(_if_required)?$", k)
        if not m:
            return x
        div = {"per_minute_to_per_second": 60, "milliseconds_to_seconds": 1000, "deciseconds_to_seconds": 10}.get(m.group(1))
        if div is None:
            words = {"two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "fifteen": 15, "twenty": 20, "fifty": 50,
                     "one_hundred": 100, "one_thousand": 1000, "ten_thousand": 10000}
            w = (m.group(2) or "").replace("_then_double", "")
            div = words.get(w, 1)
            if "then_double" in (m.group(2) or ""):
                div /= 2
        x = x / div
        return -x if m.group(3) else x

    @staticmethod
    def _fmt(x: float, spec: str) -> str:
        if isinstance(x, float):
            x = round(x, 2)
            if x == int(x):
                x = int(x)
        s = f"{x}"
        if "+" in spec and x >= 0:
            s = "+" + s
        return s

    @staticmethod
    def _fits(v, lim) -> bool:
        if not lim:
            return True
        lo, hi = (lim + [None, None])[:2] if isinstance(lim, list) else (lim.get(1), lim.get(2))
        if lo == "!":
            return v != hi
        if lo not in ("#", None) and v < lo:
            return False
        if hi not in ("#", None) and v > hi:
            return False
        return True

    def describe(self, stats: dict, scope_name: str, single: bool = False) -> list[str]:
        lines, used = [], set()
        name = scope_name or "skill_stat_descriptions"
        seen_scopes = set()
        while name and name not in seen_scopes:
            seen_scopes.add(name)
            sc = self.scope(name)
            done_idx = set()
            for st in stats:
                if st in used or st not in sc or not isinstance(sc[st], int):
                    continue
                idx = sc[st]
                if idx in done_idx:
                    continue
                done_idx.add(idx)
                entry = sc.get(idx) if isinstance(sc, dict) else None
                if entry is None and isinstance(sc, dict):
                    entry = sc.get(str(idx))
                if not entry:
                    continue
                ids = entry.get("stats", [])
                ids = ids if isinstance(ids, list) else list(ids.values())
                if single and len(ids) > 1:
                    continue
                vals = [stats.get(s, 0) for s in ids]
                used.update(s for s in ids if s in stats)
                if not any(vals):
                    continue  # the stat is listed without a value at this level, so the game shows no line for it
                variants = entry.get(1) or []
                variants = variants if isinstance(variants, list) else list(variants.values())
                for var in variants:
                    if not isinstance(var, dict) or "text" not in var:
                        continue
                    lims = var.get("limit") or []
                    lims = lims if isinstance(lims, list) else list(lims.values())
                    if not all(self._fits(vals[i], lims[i]) for i in range(min(len(lims), len(vals)))):
                        continue
                    shown = list(vals)
                    for h in [h for kk, h in var.items() if isinstance(kk, int)] if isinstance(var, dict) else []:
                        if isinstance(h, dict) and "k" in h and 1 <= h.get("v", 1) <= len(shown):
                            shown[h["v"] - 1] = self._apply(h["k"], shown[h["v"] - 1])
                    text = var["text"]
                    text = re.sub(r"\{(\d*)(?::([+\-]?d))?\}",
                                  lambda m: self._fmt(shown[int(m.group(1) or 0)] if int(m.group(1) or 0) < len(shown) else 0, m.group(2) or ""),
                                  text)
                    lines.append(text.replace("\n", " / "))
                    break
            name = sc.get("parent") if isinstance(sc, dict) else None
        rest = [f"{st}={v}" if v != 1 else st for st, v in stats.items() if st not in used and not NOISE.search(st)]
        if rest:
            lines.append("Undescribed stats: " + ", ".join(f"`{x}`" for x in rest))
        return lines


# ---------------------------------------------------------------- gem model

NOISE = re.compile(r"movement_speed_.*while_performing_action|additive_aiming|contact_position|contact_point|"
                   r"^base_deal_no_damage$|^base_is_|^is_|^display_|^skill_can|^can_perform|maximum_range_override|"
                   r"^cast_on_|^global_|_animation|^base_skill_show|^active_skill_consumes|^triggered_by_|^skill_is_")

COLOUR = (("reqStr", "red"), ("reqDex", "green"), ("reqInt", "blue"))


def level_of(levels, n):
    if not levels:
        return {}
    if isinstance(levels, list):
        return levels[min(n, len(levels)) - 1]
    return levels.get(n) or levels.get(max(levels))


def set_stats(sset: dict, lvl: int) -> dict:
    out = {}
    for row in (sset.get("constantStats") or []):
        if isinstance(row, list) and len(row) >= 2:
            out[row[0]] = row[1]
    names = sset.get("stats") or []
    levels = sset.get("levels") or {}
    lv = level_of(levels, lvl) or {}
    if isinstance(lv, dict):
        vals = [lv.get(i) for i in range(1, len(names) + 1)]
    else:
        vals = list(lv)
    for i, st in enumerate(names):
        v = vals[i] if i < len(vals) else None
        out[st] = 1 if v is None else v + out.get(st, 0)  # a line of both kinds adds up, as in PoB
    return out


def sets_of(sk: dict) -> list[dict]:
    """A skill's parts, such as a wave and its shockwave."""
    sets = sk.get("statSets") or {}
    return sets if isinstance(sets, list) else list(sets.values())


def own_numbers(sk: dict, lvl: int) -> list[str]:
    """What a skill that comes with a gem has of its own: a banner's aura has no cost line, an ammunition gem's bolt has its damage here."""
    lv = level_of(sk.get("levels"), lvl) or {}
    return [f"{name}: {show(lv[key])}" for name, key, show in (
        ("Damage multiplier", "baseMultiplier", lambda v: f"{v:g}"), ("Attack speed multiplier", "attackSpeedMultiplier", str),
        ("Crit chance", "critChance", lambda v: f"{v:g}%"), ("Cooldown", "cooldown", lambda v: f"{v:g} s")) if lv.get(key)]


def parts_at(ids: list[str], skills: dict, desc: Describer, lvl: int, seen: set[str]) -> list[tuple[str, list[str]]]:
    """(name, lines) of every skill that comes with a gem beside its first, at a level. Lines already told are left out."""
    out = []
    for one in ids:
        sk = skills.get(one) or {}
        name = (sk.get("name") or "").replace("{0}", "").strip(" :")
        name = name if " " in name or name.istitle() else ""
        for k, sset in enumerate(sets_of(sk)):
            lines = [ln for ln in desc.describe(set_stats(sset, lvl), sset.get("statDescriptionScope")) if ln not in seen]
            seen.update(lines)
            label = sset.get("label") or ""
            label = label if " " in label or label.istitle() else ""
            lines = (own_numbers(sk, lvl) if not k else []) + lines
            if lines:
                out.append((": ".join(dict.fromkeys(x for x in (name, label) if x)) or "Also", lines))
    return out


def load_minions(L, root: Path) -> dict[str, list[tuple[str, dict]]]:
    """{a gem's skill: [(minion, one of its skills)]}, for every skill that brings minions."""
    data = root / "src" / "Data"
    if not (data / "Minions.lua").exists():
        return {}
    stub = L.eval("function(...) return {...} end")
    bring, own = L.table(), L.table()
    for name in SKILL_FILES:
        L.execute((data / "Skills" / f"{name}.lua").read_text(encoding="utf-8"))(bring, stub, stub, stub)
    L.execute((data / "Skills" / "minion.lua").read_text(encoding="utf-8"))(own, stub, stub, stub)
    beasts = L.execute((data / "Minions.lua").read_text(encoding="utf-8"))(stub, stub)
    out = {}
    for key_, sk in bring.items():
        names = list(sk.minionList.values()) if sk.minionList else []
        found = [(beasts[n].name, own[s]) for n in names if beasts[n] for s in beasts[n].skillList.values() if own[s]]
        if found:
            for _, s in found:   # Lua functions and mod objects
                s.baseMods = s.preDamageFunc = None
                for part in (s.statSets.values() if s.statSets else ()):
                    part.statMap = part.baseMods = None
            out[key_] = [(who, py(s)) for who, s in found]
    return out


# A minion's damage is a share of what a monster of its level deals, so the number in its skill says nothing by itself: PoB works it out.
SHARE = re.compile(r"Deals [\d.]+ (to [\d.]+ )?\w+ Damage", re.I)


def minion_parts(sk_id: str, minions: dict, desc: Describer, lvl: int) -> list[tuple[str, list[str]]]:
    """What the gem's minions do themselves at a gem level."""
    out, seen = [], set()
    for who, sk in minions.get(sk_id, []):
        name = sk.get("name") or ""
        if name in seen or not (" " in name or name.istitle()):
            continue
        seen.add(name)
        lines = own_numbers(sk, lvl)
        for sset in sets_of(sk):
            label = sset.get("label") or name
            if label.lower() == "hidden":
                continue
            lines += [ln if label in (name, who) else f"{label}: {ln}" for ln in desc.describe(set_stats(sset, lvl), sset.get("statDescriptionScope")) if not ln.startswith("Undescribed") and not SHARE.match(ln)]
        lines = list(dict.fromkeys(lines))
        if sk.get("description"):
            lines.insert(0, sk["description"].replace("\n", " "))
        if lines:
            out.append((f"{who}: {name}" if name != who else name, lines))
    return out


def gem_record(g: dict, skills: dict, desc: Describer, minions: dict | None = None) -> dict:
    sk = skills.get(g.get("grantedEffectId")) or {}
    reqs = [c for k, c in COLOUR if g.get(k)]
    tags = g.get("tags") or {}
    is_support = bool(sk.get("support")) or g.get("gemType") == "Support"
    max_lvl = g.get("naturalMaxLevel") or 1
    lv1, lvmax = level_of(sk.get("levels"), 1) or {}, level_of(sk.get("levels"), 20 if max_lvl >= 20 else 1) or {}

    def cost(lv):
        c = lv.get("cost") or {}
        s = " ".join(f"{v} {k}" for k, v in sorted(c.items())) if isinstance(c, dict) else ""
        if lv.get("manaMultiplier"):
            s = (s + " " if s else "") + f"{100 + lv['manaMultiplier']}% cost multiplier"
        return s

    def spirit(lv):
        parts = []
        if lv.get("spiritReservationFlat"):
            parts.append(f"{lv['spiritReservationFlat']} Spirit")
        if lv.get("spiritReservationPercent"):
            parts.append(f"{lv['spiritReservationPercent']}% Spirit")
        return " ".join(parts)

    if is_support:
        kind = "support"
    elif tags.get("meta"):
        kind = "meta"
    elif tags.get("persistent") or spirit(lvmax):
        kind = "spirit"
    else:
        kind = "active"
    if sk.get("fromTree"):
        source = "ascendancy"
    elif sk.get("fromItem") or "Unique" in (g.get("gameId") or ""):
        source = "item"
    elif tags.get("lineage"):
        source = "lineage"
    elif g.get("Tier"):
        source = "gem"
    else:
        source = "other"

    sets = sets_of(sk)
    granted = [g[k] for k in GRANT_KEYS if g.get(k)]
    detail_levels = [1] if max_lvl == 1 else [1, 20]
    stat_lines = {}
    for n in detail_levels:
        blocks, seen = [], set()
        for sset in sets:
            st = set_stats(sset, n)
            lines = [ln for ln in desc.describe(st, sset.get("statDescriptionScope")) if ln not in seen]
            seen.update(lines)
            blocks.append((sset.get("label") or sk.get("name") or g["name"], lines))
        if not is_support:   # they have the gem's level
            blocks += parts_at(granted[1:], skills, desc, n, seen)
            blocks += [b for one in granted for b in minion_parts(one, minions or {}, desc, n)]
        if any(lines for _, lines in blocks):
            blocks = [b for b in blocks if b[1]]
        stat_lines[n] = blocks
    q = [(row[0], row[1], said) for key, said in (("qualityStats", ""), ("altQualityStats", SECOND)) for row in sk.get(key) or [] if isinstance(row, list) and len(row) >= 2]
    qscope = sets[0].get("statDescriptionScope") if sets else None
    quality = []
    for k, v, said in q:
        val = round(v * 20, 2)
        got = desc.describe({k: val}, qscope, single=True)
        quality += [said + ln for ln in [x for x in got if not x.startswith("Undescribed")] or [f"`{k}` +{val}"]]
    # What a support sets off has no level in the gem's data, so its first and twentieth are told apart from the support's own lines.
    sets_off = {n: parts_at(granted[1:], skills, desc, n, set()) for n in (1, 20)} if is_support and len(granted) > 1 else {}
    fam = g.get("gemFamily") or sk.get("gemFamily") or ""
    if isinstance(fam, list):
        fam = ", ".join(fam)
    stype = lambda key: ", ".join(str(x) for x in (sk.get(key) or []) if isinstance(x, str))  # noqa: E731
    return {
        "id": g.get("variantId") or g["gameId"].rsplit("/", 1)[-1],
        "name": g["name"].replace("Spectre: {0}", "Bind Spectre"),
        "kind": kind,
        "gem_type": g.get("gemType", ""),
        "source": source,
        "colour": "/".join(reqs) or "white",
        "tier": g.get("Tier", 0),
        "max_level": max_lvl,
        "tags": g.get("tagString", ""),
        "tag_keys": sorted(k for k in tags if k not in ("grants_active_skill", "strength", "dexterity", "intelligence")),
        "weapons": g.get("weaponRequirements", ""),
        "family": fam,
        "req_level_1": lineage_levels().get(g.get("name"), "unknown") if source == "lineage" else lv1.get("levelRequirement", ""),
        "req_level_max": lineage_levels().get(g.get("name"), "unknown") if source == "lineage" else lvmax.get("levelRequirement", ""),
        "cost_1": cost(lv1), "cost_max": cost(lvmax),
        "spirit_1": spirit(lv1), "spirit_max": spirit(lvmax),
        "cooldown": lvmax.get("cooldown", ""),
        "uses": lvmax.get("storedUses", ""),
        "cast_time": sk.get("castTime", ""),
        "attack_speed_mult": lvmax.get("attackSpeedMultiplier", ""),
        "dmg_mult_1": lv1.get("baseMultiplier", ""),
        "dmg_mult_max": lvmax.get("baseMultiplier", ""),
        "crit_chance": lvmax.get("critChance", ""),
        "description": (sk.get("description") or "").replace("\n", " "),
        "requires": stype("requireSkillTypes"), "adds": stype("addSkillTypes"), "excludes": stype("excludeSkillTypes"),
        "granted": granted,
        "granted_names": [skills[x]["name"] for x in granted[1:] if x in skills and " " in (skills[x].get("name") or "x x")
                          and skills[x].get("name")],
        "legacy": bool(sk.get("legacy")),
        "stat_lines": stat_lines, "sets_off": sets_off,
        "quality": quality,
        "_fingerprint": fingerprint(g, skills),
    }


# ---------------------------------------------------------------- patch notes

def expand(name: str) -> list[str]:
    name = name.strip()
    m = re.match(r"^(.*?) (I|II|III|IV)((?:,? (?:and )?(?:\1 )?(?:I|II|III|IV))+)$", name)
    if m:
        base = m.group(1)
        nums = [m.group(2)] + re.findall(r"\b(I|II|III|IV)\b", m.group(3))
        return [f"{base} {n}" for n in nums]
    return [name]


def load_notes() -> dict[str, dict]:
    notes: dict[str, dict] = {}
    if not RAW_NOTES.exists():
        return notes  # a copy without the notes index: every gem reads "not listed"
    text = RAW_NOTES.read_text(encoding="utf-8")
    block = text.split("```", 2)[1]
    for line in block.strip().splitlines():
        parts = line.split("|")
        if len(parts) < 4:
            continue
        kind, name, section, flags = parts[0], parts[1], parts[2], parts[3]
        aspects = parts[4] if len(parts) > 4 else ""
        for n in expand(name):
            if n in WRONG_IN_NOTES:
                flags = flags.replace(*WRONG_IN_NOTES[n])
            notes[n] = {"kind": kind, "section": section, "flags": flags, "aspects": aspects}
    return notes


# Notes name -> PoB name(s), where normalising case and punctuation is not enough.
ALIASES = {
    "Accelerated Growth I": ["Accelerated Growth"], "Armour Demolish I": ["Armour Demolisher I"],
    "Armour Demolish II": ["Armour Demolisher II"], "Bounty": ["Bounty I"],
    "Branching Fissures": ["Branching Fissures I", "Branching Fissures II"],
    "Corrupting Cry": ["Corrupting Cry I", "Corrupting Cry II"], "Fire Penetration": ["Fire Penetration I"],
    "Skeletal Snipers": ["Skeletal Sniper"], "Hexbloom": ["Hex Bloom"],
    "Lighting Penetration": ["Lightning Penetration"],
}


# The notes give this support the name of a Spirit gem; the client's gem of that id is called Elemental Confluence.
WRONG_IN_NOTES = {"Elemental Armament III": ("Elemental Conflux", "Elemental Confluence")}


def key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def names_in_pob(name: str, pob_keys: set[str]) -> list[str]:
    """The PoB names a notes line is about: the same name, one that lost or gained its "I", or the name itself when PoB has none."""
    for tries in (ALIASES.get(name, []), [name], [re.sub(r" I$", "", name)], [name + " I"]):
        found = [gem for gem in tries if key(gem) in pob_keys]
        if found:
            return found
    return [name]


def missing_status(n: dict, status: str, detail: str, pob_keys: set[str]) -> str:
    """What became of a name that PoB's data lacks. Only a gem nobody explains stays "unknown"."""
    if n["kind"] == "N":
        return "unknown: new in 1.0, not yet in PoB"
    new = re.search(r"renamed to ([^;]+)", detail)
    if new and key(new.group(1)) in pob_keys:
        return f"old name: read {new.group(1).strip()}"
    if status == "unobtainable":
        return "removed in 1.0"
    return "unknown: in the 1.0 notes but not in PoB data"


def note_status(n: dict | None) -> tuple[str, str]:
    """(status, detail) for a PoB gem given its notes row."""
    if not n:
        return "not listed", ""
    f = n["flags"]
    bits = []
    rn = re.search(r">([^>]+?)(?: T\d+| vals| rework| conv|$)", " " + f)
    if "gone" in f:
        status = "unobtainable"
    elif "rework" in f:
        status = "reworked"
    elif rn and rn.group(1).strip():
        status = "renamed"
    else:
        status = "changed"
    if rn and rn.group(1).strip():
        bits.append(f"renamed to {rn.group(1).strip()}")
    t = re.search(r"\bT(\d+)\b", f)
    if t:
        bits.append(f"now tier {t.group(1)}")
    c = re.search(r"conv>([\w' ]+)", f)
    if c:
        bits.append(f"converted to {c.group(1).strip()}")
    if "deleted" in f:
        bits.append("existing copies deleted")
    if n["aspects"]:
        bits.append("touches " + n["aspects"].replace(" ", ", "))
    if "vals" in f:
        bits.append("numbers changed")
    return status, "; ".join(bits)


MECHANICS = {
    "poison": r"poison", "bleeding": r"bleed", "ignite": r"ignit", "chill": r"chill", "freeze": r"freez|frozen",
    "shock": r"shock", "electrocute": r"electrocut", "curse": r"\bcurse|hex", "mark": r"\bmark\b|_mark_", "minion": r"minion",
    "totem": r"totem", "trap": r"\btrap", "corpse": r"corpse", "critical": r"critical|crit_", "impale": r"impale",
    "armour break": r"armour_break|break armour|armour breaker|fully_broken|fully broken",
    "stun": r"\bstun|_stun", "daze": r"daze", "pin": r"\bpin\b|_pin_|pinned", "blind": r"blind", "withered": r"wither",
    "exposure": r"exposure", "decay": r"\bdecay", "leech": r"leech", "endurance charge": r"endurance_charge|endurance charge",
    "frenzy charge": r"frenzy_charge|frenzy charge", "power charge": r"power_charge|power charge", "rage": r"\brage\b|_rage",
    "glory": r"glory", "infusion": r"infusion|infused", "remnant": r"remnant", "ground surface": r"ground",
    "projectile": r"projectile", "chain": r"\bchain", "pierce": r"pierce", "fork": r"\bfork", "aura": r"\baura",
    "herald": r"herald", "warcry": r"warcry", "companion": r"companion", "combo": r"combo", "parry": r"parry",
    "block": r"\bblock", "cooldown": r"cooldown", "channelling": r"channel", "trigger": r"trigger", "energy (meta)": r"energy",
    "life": r"\blife|_life", "mana": r"\bmana|_mana", "energy shield": r"energy_shield|energy shield", "armour": r"armour",
    "evasion": r"evasion", "spirit": r"spirit", "physical": r"physical", "fire": r"\bfire|_fire", "cold": r"\bcold|_cold",
    "lightning": r"lightning", "chaos": r"chaos", "duration": r"duration", "area": r"area|radius", "movement": r"movement",
    "attack speed": r"attack_speed|attack speed", "cast speed": r"cast_speed|cast speed", "slow": r"\bslow|hinder",
    "knockback": r"knockback", "taunt": r"taunt", "flask": r"flask", "charm": r"\bcharm", "shapeshift": r"shapeshift|werewolf|wyvern|\\bbear\\b",
}


def mechanics_of(rec: dict) -> list[str]:
    blob = " ".join([rec["name"], rec["description"], rec["tags"], " ".join(rec["tag_keys"])] +
                    [ln for blocks in rec["stat_lines"].values() for _, lines in blocks for ln in lines
                     if not ln.startswith("Undescribed")]).lower()
    return [m for m, rx in MECHANICS.items() if re.search(rx, blob)]


# ---------------------------------------------------------------- output

def detail_md(r: dict) -> str:
    out = [f"# {r['name']}", ""]
    meta = [
        ("1.0 name", r["name_1_0"] if r["name_1_0"] != r["name"] else ""),
        ("Kind", f"{r['kind']}{' (' + r['gem_type'] + ')' if r['gem_type'] else ''}, source: {r['source']}"),
        ("Colour", r["colour"]), ("Tier", r["tier"]), ("Max level", r["max_level"]), ("Tags", r["tags"]),
        ("Weapons", r["weapons"]), ("Family", r["family"]),
        ("Requires level", lineage_requirement(r["req_level_1"]) if r["source"] == "lineage" else f"{r['req_level_1']} (L1) / {r['req_level_max']} (L{20 if (r['max_level'] or 0) >= 20 else 1})" if r["req_level_1"] != "" else ""),
        ("Cost", " / ".join(x for x in (r["cost_1"], r["cost_max"]) if x)),
        ("Spirit", " / ".join(x for x in (r["spirit_1"], r["spirit_max"]) if x)),
        ("Cast/attack time", r["cast_time"]), ("Attack speed multiplier", r["attack_speed_mult"]),
        ("Damage multiplier", " / ".join(str(x) for x in (r["dmg_mult_1"], r["dmg_mult_max"]) if x != "")),
        ("Crit chance", r["crit_chance"]), ("Cooldown (ms)", r["cooldown"]), ("Stored uses", r["uses"]),
        ("Supports skills of type", r["requires"]), ("Adds types", r["adds"]), ("Cannot support", r["excludes"]),
        ("Also grants", ", ".join(r["granted_names"])),
        ("Mechanics", ", ".join(r["mechanics"])),
        ("1.0 patch notes", f"{r['notes_1_0']}{': ' + r['notes_detail'] if r['notes_detail'] else ''}"),
        ("PoB data vs baseline", r["pob_change"]),
        ("Data status", r["data_status"]),
    ]
    out += [f"- **{k}:** {v}" for k, v in meta if v not in ("", None, 0, "0 (L1) / 0 (L1)")]
    if r["description"]:
        out += ["", f"> {r['description']}"]
    for n, blocks in r["stat_lines"].items():
        out += ["", f"## Level {n}"]
        for label, lines in blocks:
            if len(blocks) > 1:
                out += ["", f"*{label}*"]
            out += [f"- {ln}" for ln in lines] or ["- (no stats)"]
    for n, blocks in (r.get("sets_off") or {}).items():
        if blocks:
            out += ["", f"## What it sets off, at level {n} of its own"]
            for label, lines in blocks:
                out += ["", f"*{label}*"] + [f"- {ln}" for ln in lines]
    if r["quality"]:
        out += ["", "## Quality (at 20%)"] + [f"- {ln}" for ln in r["quality"]]
    return "\n".join(out) + "\n"


def main() -> int:
    old_root, old_ver = pob_sync.old_checkout()
    lock = json.loads((ROOT / "vendor" / "pob-poe2.lock").read_text(encoding="utf-8"))
    # Lock key "skill_data": "1.0" once the pinned PoB ships 1.0 skill numbers.
    live = lock.get("skill_data") == "1.0"
    pob_ver = lock.get("pob_version", "?")
    L, gems, skills = load_pob(POB)
    desc, minions = Describer(L, POB), load_minions(L, POB)
    recs = [gem_record(g, skills, desc, minions) for g in gems.values()]

    _, gems2, skills2 = load_pob(old_root)
    old_fp = {g.get("variantId") or g["gameId"].rsplit("/", 1)[-1]: fingerprint(g, skills2) for g in gems2.values()}

    raw_notes = load_notes()
    pob_keys = {key(r["name"]) for r in recs}
    notes: dict[str, dict] = {}
    for name, n in raw_notes.items():
        for target in names_in_pob(name, pob_keys):
            notes[key(target)] = n | {"name": name}
    # A gem under its new name also gets the note that was written about its old one.
    for name, n in raw_notes.items():
        new = re.search(r"renamed to ([^;]+)", note_status(n)[1])
        if new and key(name) not in pob_keys and key(new.group(1)) in pob_keys and "conv" not in n["flags"]:
            notes.setdefault(key(new.group(1)), n | {"name": new.group(1).strip(), "was": name})
    for r in recs:
        n = notes.get(key(r["name"]))
        r["notes_1_0"], r["notes_detail"] = note_status(n if n and n["kind"] == "C" else None)
        if n and "was" in n:
            r["notes_detail"] = re.sub(r"renamed to [^;]+", f"was {n['was']} before 1.0", r["notes_detail"])
        if n and n["kind"] == "N":
            r["notes_1_0"], r["notes_detail"] = "new in 1.0 (already in PoB)", ""
        if r["id"] not in old_fp:
            r["pob_change"] = f"added since {old_ver}"
        else:
            r["pob_change"] = "" if old_fp[r["id"]] == r["_fingerprint"] else f"changed since {old_ver}"
        if r["notes_1_0"] == "unobtainable":
            r["data_status"] = "removed in 1.0 (PoB still lists it)"
        elif r["legacy"]:
            r["data_status"] = "legacy in PoB"
        elif live:
            r["data_status"] = f"1.0 values (PoB {pob_ver})" if r["pob_change"] or r["notes_1_0"] not in ("changed", "reworked", "renamed") \
                else f"check: changed in 1.0 notes but same numbers as {old_ver}"
        elif r["notes_1_0"] in ("changed", "reworked", "renamed"):
            r["data_status"] = "stale: changed in 1.0, PoB values are pre-1.0"
        else:
            r["data_status"] = "PoB pre-1.0 values, no 1.0 change listed"
        r["mechanics"] = mechanics_of(r)
        rn = re.search(r"renamed to ([^;]+)", r["notes_detail"])
        r["name_1_0"] = rn.group(1).strip() if rn else r["name"]

    # Names in the notes that PoB does not have: old names, removed gems, and a few that only poe2db shows.
    shown = {key(e["name"]): e for e in poe2db_gems.gems() if key(e["name"]) not in pob_keys}
    for e in shown.values():   # a gem newer than the 1.0.0 notes
        notes.setdefault(key(e["name"]), {"name": e["name"], "kind": "N", "aspects": "", "section": "sup" if e["kind"] == "support" else "", "flags": ""})
    for k, n in notes.items():
        name = n["name"]
        if k not in pob_keys:
            kind = shown[k]["kind"] if k in shown else "support" if ("Support" in n["flags"] or n["section"] == "sup") else ("spirit" if "Persistent" in n["flags"] else "active")
            status, detail = note_status(n)
            page = shown.get(k, {})
            recs.append({
                "id": "notes-" + slug(name), "name": name, "kind": kind, "gem_type": "",
                "source": page.get("source") or ("lineage" if "Lineage" in n["flags"] else ("item" if n["section"] == "item" else "gem")),
                "colour": page.get("colour", "unknown"), "tier": page.get("tier", ""), "max_level": page.get("max_level", ""), "tags": page.get("tags", ""), "tag_keys": [],
                "weapons": "", "family": page.get("family", ""),
                "req_level_1": "", "req_level_max": "", "cost_1": page.get("cost", ""), "cost_max": page.get("cost", ""), "spirit_1": page.get("spirit", ""), "spirit_max": page.get("spirit", ""),
                "cooldown": "", "uses": "", "cast_time": "", "attack_speed_mult": "", "dmg_mult_1": page.get("multiplier", ["", ""])[0], "dmg_mult_max": page.get("multiplier", ["", ""])[1],
                "crit_chance": "", "description": page.get("description", ""), "requires": "", "adds": "", "excludes": "", "granted": [], "granted_names": [],
                "legacy": False, "stat_lines": {lvl: [("", lines)] for lvl, lines in page.get("stats", {}).items()}, "quality": page.get("quality", []), "mechanics": [],
                "name_1_0": name,
                "notes_1_0": "new in 1.0" if n["kind"] == "N" else status,
                "notes_detail": (f"{n['flags']} ({n['section']})" if n["flags"] else "") if n["kind"] == "N" else detail,
                "pob_change": "not in PoB",
                "data_status": "poe2db, current text (not in PoB)" if "stats" in page else "unknown: not in PoB, and its poe2db page couldn't be read" if page else missing_status(n, status, detail, pob_keys),
            })
            recs[-1]["mechanics"] = mechanics_of(recs[-1]) if "stats" in page else []
            new = re.search(r"renamed to ([^;]+)", detail)
            if new:
                recs[-1]["name_1_0"] = new.group(1).strip()

    # Unique file names (a few gem names repeat, e.g. item-granted Spark).
    used: dict[str, int] = {}
    recs.sort(key=lambda r: (r["name"].lower(), r["id"]))
    for r in recs:
        s = slug(r["name"])
        used[s] = used.get(s, 0) + 1
        r["file"] = f"gems/{s}.md" if used[s] == 1 else f"gems/{s}-{slug(r['id'])}.md"

    if OUT.exists():
        for p in ("gems",):
            shutil.rmtree(OUT / p, ignore_errors=True)
    (OUT / "gems").mkdir(parents=True, exist_ok=True)
    for r in recs:
        (OUT / r["file"]).write_text(detail_md(r), encoding="utf-8")

    cols = ["name", "name_1_0", "id", "kind", "gem_type", "source", "colour", "tier", "max_level", "tags", "weapons", "family",
            "req_level_1", "req_level_max", "cost_1", "cost_max", "spirit_1", "spirit_max", "cast_time",
            "attack_speed_mult", "dmg_mult_1", "dmg_mult_max", "crit_chance", "cooldown", "uses",
            "notes_1_0", "notes_detail", "pob_change", "data_status", "mechanics", "file"]
    with (OUT / "gems.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        for r in recs:
            w.writerow([", ".join(r[c]) if isinstance(r[c], list) else r[c] for c in cols])

    write_lookups(recs)
    counts = {}
    for r in recs:
        counts[(r["kind"], r["source"])] = counts.get((r["kind"], r["source"]), 0) + 1
    (OUT / "_build.json").write_text(json.dumps({
        "pob_commit": lock["commit"], "pob_version": lock["pob_version"], "rows": len(recs),
        "counts": {f"{k[0]}/{k[1]}": v for k, v in sorted(counts.items())},
        "notes_status": {s: sum(1 for r in recs if r["notes_1_0"] == s) for s in sorted({r["notes_1_0"] for r in recs})},
        "pob_change": {s: sum(1 for r in recs if r["pob_change"] == s) for s in sorted({r["pob_change"] for r in recs})},
    }, indent=1) + "\n", encoding="utf-8")
    datasets.stamp(OUT, [datasets.pin("pob-poe2"), datasets.pin("pob-poe2-old")] + [p for p in (RAW_NOTES, poe2db_gems.LIST) if p.exists()])
    print(f"{len(recs)} gems written to {OUT.relative_to(ROOT)}")
    return 0


SHORT = {"not listed": "-", "changed": "changed", "reworked": "reworked", "renamed": "renamed",
         "unobtainable": "GONE", "new in 1.0": "NEW (no data)", "new in 1.0 (already in PoB)": "new"}


def table(rows: list[dict]) -> list[str]:
    out = ["| Gem | Kind | Colour | Tier | 1.0 | Page |", "|---|---|---|---|---|---|"]
    for r in rows:
        src = "" if r["source"] == "gem" else f" ({r['source']})"
        nm = r["name"] if r["name_1_0"] == r["name"] else f"{r['name']} (1.0: {r['name_1_0']})"
        out.append(f"| {nm} | {r['kind']}{src} | {r['colour']} | {r['tier']} | "
                   f"{SHORT.get(r['notes_1_0'], r['notes_1_0'])} | [{r['file'][5:-3]}](../../{r['file']}) |")
    return out


def write_lookups(recs: list[dict]) -> None:
    look = OUT / "lookup"
    shutil.rmtree(look, ignore_errors=True)
    index = ["# Gem lookups", "",
             "Open one list, then one gem page. Lists are tables: gem, kind (source if not a normal gem), colour,",
             "tier, 1.0 status from the patch notes (`-` not listed, GONE no longer obtainable, NEW no data yet).", ""]

    def emit(folder: str, key: str, rows: list[dict], title: str) -> str:
        d = look / folder
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{slug(key)}.md"
        f.write_text("\n".join([f"# {title}", "", f"{len(rows)} gems.", ""] + table(rows)) + "\n", encoding="utf-8")
        return f"[{key}]({folder}/{slug(key)}.md) ({len(rows)})"

    index += ["## By kind and colour", ""]
    for kind in ("active", "spirit", "meta", "support"):
        cells = []
        for colour in ("red", "green", "blue", "red/green", "red/blue", "green/blue", "white", "unknown"):
            rows = [r for r in recs if r["kind"] == kind and r["colour"] == colour]
            if rows:
                cells.append(emit("kind", f"{kind}-{colour.replace('/', '-')}", rows, f"{kind} gems, {colour}"))
        index.append(f"- **{kind}:** " + ", ".join(cells))
    index += ["", "## By source", ""]
    cells = []
    for src in ("ascendancy", "item", "lineage", "other"):
        rows = [r for r in recs if r["source"] == src]
        cells.append(emit("source", src, rows, f"Gems and skills from source: {src}"))
    index.append("- " + ", ".join(cells))

    index += ["", "## By tag (PoB gem tags)", ""]
    tags: dict[str, list] = {}
    for r in recs:
        for t in r["tag_keys"]:
            tags.setdefault(t, []).append(r)
    index.append(", ".join(emit("tag", t, tags[t], f"Gems tagged {t}") for t in sorted(tags)))

    index += ["", "## By mechanic", "",
              "Keyword match over name, description, tags and rendered stats (PoB text). Broad: a gem is",
              "listed if it mentions the mechanic at all. Gems new in 1.0 are not in these lists.", ""]
    mech: dict[str, list] = {}
    for r in recs:
        for m in r["mechanics"]:
            mech.setdefault(m, []).append(r)
    index.append(", ".join(emit("mechanic", m, mech[m], f"Gems mentioning {m}") for m in MECHANICS if m in mech))

    index += ["", "## 1.0 changes", "", "From the official 1.0.0 notes (R-0005) joined to PoB names, and PoB's own launch-day update.", ""]
    groups = [
        ("new-no-data", "Unexplained: named in the 1.0 notes, no stats anywhere", lambda r: r["data_status"].startswith("unknown")),
        ("old-names", "Old names: what the gem is called in 1.0", lambda r: r["data_status"].startswith("old name")),
        ("poe2db-only", "Not in PoB, text from poe2db", lambda r: r["data_status"].startswith("poe2db")),
        ("new-in-pob", "New in 1.0 and already in PoB", lambda r: r["notes_1_0"].startswith("new in 1.0 (")),
        ("unobtainable", "No longer obtainable in 1.0", lambda r: r["notes_1_0"] == "unobtainable"),
        ("renamed", "Renamed in 1.0", lambda r: "renamed to" in r["notes_detail"]),
        ("reworked", "Reworked in 1.0", lambda r: r["notes_1_0"] == "reworked"),
        ("changed", "Changed in 1.0 notes", lambda r: r["notes_1_0"] == "changed"),
        ("pob-diff", "PoB data changed or added since the baseline PoB (see README)", lambda r: r["pob_change"] != "" and r["pob_change"] != "not in PoB"),
    ]
    cells = []
    for key, title, pred in groups:
        rows = [r for r in recs if pred(r)]
        d = look / "changes"
        d.mkdir(parents=True, exist_ok=True)
        body = [f"# {title}", "", f"{len(rows)} gems. Detail is a pattern-matched summary of the notes line, not the numbers.", "",
                "| Gem | Kind | Detail | Page |", "|---|---|---|---|"]
        for r in rows:
            body.append(f"| {r['name']} | {r['kind']} | {(r['pob_change'] if key == 'pob-0_25' else r['notes_detail'])} | [{r['file'][5:-3]}](../../{r['file']}) |")
        (d / f"{key}.md").write_text("\n".join(body) + "\n", encoding="utf-8")
        cells.append(f"[{title}](changes/{key}.md) ({len(rows)})")
    index += [f"- {c}" for c in cells]
    (look / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
