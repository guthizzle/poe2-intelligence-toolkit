#!/usr/bin/env python3
"""Build feel: count the buttons a build presses while mapping, per loadout.

The owner (2026-12-21): builds should simplify down to fewer and fewer buttons
for mapping as investment grows; one-button mapping is the best feeling, not
a hard requirement. This reads a PoB file and, for each skill set (loadout),
sorts every enabled active skill into:

  press      a skill you press (attacks, spells, marks, curses, warcries,
             non-persistent travel skills, weapon-set and item skills)
  dodge      a persistent travel skill that replaces the dodge roll (Blink):
             no extra key
  set-once   persistent buffs, auras, heralds, remnant and minion reservations,
             meta gems themselves: switched on once, never pressed
  triggered  skills socketed in a Trigger meta gem (Cast on Critical...):
             fired by the engine, never pressed

  default    weapon default attacks PoB adds (Parry, Bow Shot): not counted
             unless you name them with --press
  unknown    not in the gem catalogue (tree or item effects): not counted;
             name them with --press or --auto and say which in the report

Full DPS (owner, 2026-12-21): every damage source the build really uses must
have "Include in Full DPS" ticked, and builds report Full DPS. The tool lists
damage-type skills with it on and off per loadout (full-dps-on / -off); tick
every real source and leave off only unused ones.

Mapping buttons = press, minus skills you name as bossing-only. On-kill
explosions PoB lists (source Explode) count as triggered. Flasks and
charms are not counted. Report each loadout's count and names, with
bossing-only extras apart; the count should not rise from stage to stage.

Usage:
  python tools/build_feel.py <build.xml> [--boss-only "Name,Name"] [--auto "Name"] [--press "Name"] [--json]
    --boss-only   pressed only on bosses (excluded from the mapping count)
    --press       you press it (a default attack or unknown skill)
    --auto        fired without a key by an item, ascendancy or support the
                  tool can't see (counted as triggered); say why in the report

Stdlib only. Gem kinds and tags come from data/skill-gems-1_0/gems.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GEMS = ROOT / "data" / "skill-gems-1_0" / "gems.csv"


def gem_table() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in db.rows(GEMS):
        tags = {t.strip() for t in r.get("tags", "").split(",") if t.strip()}
        row = {"kind": r["kind"], "tags": tags, "type": r.get("gem_type", "")}
        for key in (r["name"], r.get("name_1_0", ""), r.get("id", "")):
            if key:
                out.setdefault(key.lower(), row)
    return out


def classify(group: ET.Element, table: dict[str, dict]) -> list[tuple[str, str]]:
    source = group.get("source") or ""
    gems = [g for g in group.findall("Gem") if g.get("enabled", "true") != "false"]
    actives = []
    for g in gems:
        name = g.get("nameSpec") or g.get("skillId") or "?"
        info = table.get(name.lower()) or table.get((g.get("skillId") or "").lower())
        is_support = (info and info["kind"] == "support") or (not info and "SupportGem" in (g.get("gemId") or ""))
        if not is_support:
            actives.append((name, info))
    # Metas that fire or apply what is socketed in them: Trigger metas (Cast on
    # Critical...) and auto-apply metas such as Called Shots (Deadeye: applies a
    # socketed Mark every few seconds, no key).
    AUTO_METAS = {"called shots"}
    has_trigger_meta = any(i and i["kind"] == "meta" and ("Trigger" in i["tags"] or n.lower() in AUTO_METAS) for n, i in actives)
    out = []
    for name, info in actives:
        tags = info["tags"] if info else set()
        kind = info["kind"] if info else "unknown"
        if source == "Default Attack":
            out.append((name, "default"))
        elif source == "Explode" or kind == "unknown":
            out.append((name, "auto" if source == "Explode" else "unknown"))
        elif kind == "meta" or ("Persistent" in tags and "Travel" not in tags):
            out.append((name, "set-once"))
        elif "Persistent" in tags and "Travel" in tags:
            out.append((name, "dodge"))
        elif has_trigger_meta:
            out.append((name, "triggered"))
        else:
            out.append((name, "press"))
    return out


def readable(ident: str) -> str:
    """ExplodeShadowIllusionPlayer -> Explode Shadow Illusion"""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", ident.removesuffix("Player"))


DAMAGE_TYPES = {"Attack", "Spell", "Minion", "Totem", "Trap", "Channelling", "Warcry", "Trigger"}


def full_dps(group: ET.Element, table: dict[str, dict]) -> tuple[bool, list[str]]:
    """(included in Full DPS, damage-type active gems in this group)."""
    on = group.get("includeInFullDPS") == "true"
    names = []
    other = []  # curses, buffs: count only when ticked (Doedre's Undoing makes a curse deal damage)
    for g in group.findall("Gem"):
        if g.get("enabled", "true") == "false":
            continue
        name = g.get("nameSpec") or g.get("skillId") or "?"
        info = table.get(name.lower()) or table.get((g.get("skillId") or "").lower())
        if info and info["kind"] != "support" and (info["type"] in DAMAGE_TYPES or "Herald" in info["tags"]) and "Curse" not in info["tags"]:
            names.append(name)
        elif info and info["kind"] != "support" or not info and "Support" not in (g.get("gemId") or "") + (g.get("skillId") or ""):
            other.append(name if info else readable(name))   # a triggered explosion has an id and no name
    return on, names or (other if on else [])


def loadouts(xml_path: Path, boss_only: set[str], auto: set[str], press_names: set[str] = frozenset()) -> list[dict]:
    root = ET.parse(xml_path).getroot()
    skills = root.find("Skills")
    if skills is None:
        raise SystemExit(f"{xml_path}: no <Skills> block")
    sets = skills.findall("SkillSet") or [skills]
    table = gem_table()
    result = []
    for s in sets:
        seen: dict[str, str] = {}
        fdps_on: set[str] = set()
        fdps_off: set[str] = set()
        for group in s.findall("Skill"):
            if group.get("enabled", "true") == "false":
                continue
            if group.get("source") not in ("Default Attack", "Explode"):
                on, dmg = full_dps(group, table)
                (fdps_on if on else fdps_off).update(dmg)
            for name, cat in classify(group, table):
                if name in auto:
                    cat = "triggered"
                elif name in press_names:
                    cat = "press"
                # a skill pressed in one group counts once; a pressed copy wins
                if seen.get(name) != "press":
                    seen[name] = cat
        press = sorted(n for n, c in seen.items() if c == "press")
        mapping = [n for n in press if n not in boss_only]
        result.append({
            "loadout": s.get("title") or "Default",
            "mapping_buttons": len(mapping),
            "mapping": mapping,
            "boss_only": sorted(n for n in press if n in boss_only),
            "dodge": sorted(n for n, c in seen.items() if c == "dodge"),
            "set_once": sorted(n for n, c in seen.items() if c == "set-once"),
            "triggered": sorted(n for n, c in seen.items() if c in ("triggered", "auto")),
            "default_attacks": sorted(n for n, c in seen.items() if c == "default"),
            "unknown": sorted(n for n, c in seen.items() if c == "unknown"),
            "full_dps_on": sorted(fdps_on),
            "full_dps_off": sorted(fdps_off - fdps_on),
        })
    return result


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--boss-only", default="")
    ap.add_argument("--auto", default="")
    ap.add_argument("--press", default="", help="names you do press (default attacks, unknown skills)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    split = lambda s: {x.strip() for x in s.split(",") if x.strip()}
    rows = loadouts(a.build, split(a.boss_only), split(a.auto), split(a.press))
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    for r in rows:
        print(f"{r['loadout']}: {r['mapping_buttons']} mapping button(s): {', '.join(r['mapping']) or '-'}")
        if not r["full_dps_on"]:
            print("    FULL DPS: no group ticked 'Include in Full DPS'")
        for k in ("boss_only", "dodge", "triggered", "set_once", "default_attacks", "unknown",
                  "full_dps_on", "full_dps_off"):
            if r[k]:
                print(f"    {k.replace('_', '-')}: {', '.join(r[k])}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main(sys.argv[1:]))
