#!/usr/bin/env python3
"""Try changes to a build side by side, instead of writing a script for them. The build file isn't touched.

  python tools/try_out.py build.xml --loadout "Endgame (lvl 95)" \\
      "gem: Close Combat II > Burgeon II" \\
      "skill: +Herald of Ash, Magnified Area II; skill: -Blink" \\
      "item: Belt = Headhunter" "item: Boots + +35% increased Movement Speed" "passive: +Giant's Blood; passive: -Heavy Weaponry"

Each quoted text is one variant. Parts of a variant are separated by "; ":

  gem: OLD > NEW             another gem in its place (a support, or the skill itself); same level and quality
  gem: +NEW on SKILL         one more support on that skill;   gem: -OLD  takes one out
  skill: +SKILL, SUPPORT..   a skill of its own, level 20;     skill: -SKILL  takes it out with its supports
  also: SKILL, form 3, times 2   count another form of the skill beside it (Cyclone's blood waves), or the same hit more than once
  times: SKILL = 2           how often its damage counts, such as 2 for two weapons that hit at once
  item: SLOT = UNIQUE        put it on, middle rolls;          item: SLOT =  empties the slot
  item: Weapon 2 = copy of Weapon 1
  item: SLOT + LINE          add a modifier line;              item: SLOT - TEXT  drops the lines that contain the text
  rune: SLOT N = RUNE        in the slot's Nth socket
  passive: +NAME, -NAME      a name or an id; what joins it to the tree comes along
  config: NAME = VALUE       one of PoB's own settings

It prints Full DPS, effective life, movement speed and points beside the build as it is, and what each variant falls short of.
--best FILE writes the variant with the most damage that falls short of nothing new, --keep N FILE the Nth.
Legal or not isn't checked here: tools/build_check.py does. For all supports at once use tree_weights.py supports, for gear gear_search.py.
"""
from __future__ import annotations

import argparse
import copy
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import affix_check  # noqa: E402
import fight_average  # noqa: E402
import gear_search  # noqa: E402
import make_build  # noqa: E402
import obtainable  # noqa: E402
import skill_test  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402


class BadChange(Exception):
    """A change that can't be read or made."""


def name_of(gem) -> str:
    return gem if isinstance(gem, str) else gem["name"]


def find_gem(x: dict, name: str) -> tuple[list, int]:
    for g in x["skills"]:
        for i, gem in enumerate(g["gems"]):
            if name_of(gem).lower() == name.lower():
                return g["gems"], i
    raise BadChange(f"no gem {name!r} in this loadout; it has {', '.join(name_of(m) for g in x['skills'] for m in g['gems'])}")


def same_skill(x: dict, gems: list) -> list[list]:
    """The gems of every group of this skill: one that counts two forms is written as two groups, and has one set of supports."""
    return [g["gems"] for g in x["skills"] if name_of(g["gems"][0]) == name_of(gems[0])]


def find_skill(x: dict, name: str) -> dict:
    found = next((g for g in x["skills"] if name_of(g["gems"][0]).lower() == name.lower()), None)
    if not found:
        raise BadChange(f"no skill {name!r}; there are {', '.join(name_of(g['gems'][0]) for g in x['skills'])}")
    return found


def change_gem(x: dict, what: str) -> None:
    if what.startswith("+"):
        gem, on, skill = what[1:].partition(" on ")
        if not on:
            raise BadChange("say which skill gets the support: gem: +Rage III on Cyclone")
        for gems in same_skill(x, find_skill(x, skill.strip())["gems"]):
            gems.append(gem.strip())
    elif what.startswith("-"):
        gems, i = find_gem(x, what[1:].strip())
        if i == 0:
            raise BadChange(f"{what[1:].strip()} is the skill itself: use skill: -{what[1:].strip()}")
        gone = name_of(gems[i])
        for each in same_skill(x, gems):
            each[:] = [each[0], *(g for g in each[1:] if name_of(g) != gone)]
    elif " > " in what:
        old, new = (t.strip() for t in what.split(" > ", 1))
        gems, i = find_gem(x, old)
        gone = name_of(gems[i])
        for each in same_skill(x, gems):
            each[:] = [g if name_of(g) != gone else {**g, "name": new} if isinstance(g, dict) else new for g in each]
    else:
        raise BadChange("a gem change looks like OLD > NEW, +NEW on SKILL or -OLD")


def change_skill(x: dict, what: str) -> None:
    if what.startswith("-"):
        x["skills"].remove(find_skill(x, what[1:].strip()))
    else:
        new = what.lstrip("+").split(",")[0].strip()
        if any(name_of(g["gems"][0]).lower() == new.lower() for g in x["skills"]):
            raise BadChange(f"{new} is there already")
        x["skills"].append({"gems": [t.strip() for t in what.lstrip("+").split(",")], "level": 20, "quality": 20, "full_dps": False})


def change_also(x: dict, what: str) -> None:
    m = re.fullmatch(r"(.+?), form (\d+)(?:, times ([\d.]+))?", what)
    if not m:
        raise BadChange("another form looks like also: Cyclone, form 3, times 2")
    skill = find_skill(x, m[1])
    skill.setdefault("stat_set", 1)
    copied = {**copy.deepcopy(skill), "stat_set": int(m[2]), "full_dps": True}
    copied.pop("count", None)
    if m[3]:
        copied["count"] = float(m[3])
    x["skills"].insert(x["skills"].index(skill) + 1, copied)


def change_times(x: dict, what: str) -> None:
    name, _, n = (t.strip() for t in what.partition("="))
    if not re.fullmatch(r"[\d.]+", n):
        raise BadChange("a count looks like times: Cyclone = 2")
    find_skill(x, name)["count"] = float(n)


def change_item(x: dict, what: str, pob: Pob) -> None:
    m = re.match(r"(.+?) ([=+-])(?: |$)(.*)", what)
    if not m:
        raise BadChange("an item change looks like SLOT = UNIQUE, SLOT + LINE or SLOT - TEXT")
    slot, how, rest = m[1].strip(), m[2], m[3].strip()
    place, key = (x["jewels"], slot.split()[1]) if slot.startswith("Jewel ") else (x["items"], slot)
    if how == "=":
        place.pop(key, None)
        if rest.startswith("copy of "):
            place[key] = x["items"][rest[8:].strip()]
        elif rest:
            place[key] = pob.item_text(unique=rest)["raw"]
        return
    if key not in place:
        raise BadChange(f"nothing is worn in {slot!r}; there are {', '.join(x['items'])}")
    lines = make_build.item_raw(pob, slot, place[key], []).split("\n")
    if how == "+":
        lines.append(rest)
    else:
        kept = [y for y in lines[3:] if rest.lower() not in y.lower()]
        if len(kept) == len(lines) - 3:
            raise BadChange(f"no line of {slot} contains {rest!r}")
        at = next(i for i, y in enumerate(lines) if y.startswith("Implicits:"))
        gone = sum(rest.lower() in y.lower() for y in lines[at + 1:at + 1 + int(lines[at].split(":")[1])])
        lines = lines[:3] + [f"Implicits: {int(y.split(':')[1]) - gone}" if y.startswith("Implicits:") else y for y in kept]
    place[key] = "\n".join(lines)


def change_rune(x: dict, what: str, pob: Pob) -> None:
    m = re.match(r"(.+) (\d+) = (.+)", what)
    if not m or m[1] not in x["items"]:
        raise BadChange("a rune change looks like Helmet 1 = Perfect Body Rune, with a slot that is worn")
    raw = make_build.item_raw(pob, m[1], x["items"][m[1]], [])
    runes = re.findall(r"^Rune: (.+)$", raw, re.M)
    n = int(m[2])
    if not 1 <= n <= len(runes):
        raise BadChange(f"{m[1]} has {len(runes)} socket(s)")
    runes[n - 1] = m[3].strip()
    lines = raw.split("\n")
    at = next(i for i, y in enumerate(lines) if y.startswith("Implicits:"))
    own = lines[at + 1:at + 1 + int(lines[at].split(":")[1])]
    if lines[0].endswith(("UNIQUE", "RELIC")):
        raise BadChange("runes of a unique can't be changed here; put them in the plan (make_build.py --from)")
    new = pob.item_text(base=lines[2], name=lines[1], runes=[r for r in runes if r != "None"])["raw"].strip().split("\n")
    top = next(i for i, y in enumerate(new) if y.startswith("Implicits:"))
    fresh = [y for y in new[top + 1:] if "{rune}" in y] + [y for y in own if "{rune}" not in y]
    x["items"][m[1]] = "\n".join([*new[:top], f"Implicits: {len(fresh)}", *fresh, *lines[at + 1 + len(own):]])


def change_passive(x: dict, what: str) -> None:
    name = what[1:].strip()
    if what.startswith("+"):
        x["passives"].append(name)
        return
    nodes = make_build.tree_data()["nodes"]
    kept = [p for p in x["passives"] if name.lower() not in (str(p).lower(), str(nodes.get(p, {}).get("name", "")).lower() if isinstance(p, int) else "")]
    if not what.startswith("-") or len(kept) == len(x["passives"]):
        raise BadChange(f"{name!r} isn't taken" if what.startswith("-") else "a passive change starts with + or -")
    gone = {str(p) for p in x["passives"] if p not in kept}
    x["passives"] = kept
    x["attributes"] = {k: [i for i in v if str(i) not in gone] if isinstance(v, list) else v for k, v in x["attributes"].items()}


def change_config(x: dict, what: str) -> None:
    name, eq, value = (t.strip() for t in what.partition("="))
    if not eq:
        raise BadChange("a setting looks like conditionEnemyShocked = true")
    x["config"][name] = {"true": True, "false": False}.get(value.lower(), float(value) if re.fullmatch(r"-?[\d.]+", value) else value)


def variant(plan: dict, text: str, pob: Pob) -> dict:
    """The one-loadout plan with this variant's changes made."""
    plan = copy.deepcopy(plan)
    x = plan["loadouts"][0]
    for part in re.split(r";\s+(?=(?:gem|skill|also|times|item|rune|passive|config):)", text):
        kind, _, what = (t.strip() for t in part.strip().rstrip(";").partition(":"))
        do = {"gem": lambda: change_gem(x, what), "skill": lambda: change_skill(x, what), "item": lambda: change_item(x, what, pob),
              "also": lambda: change_also(x, what), "times": lambda: change_times(x, what),
              "rune": lambda: change_rune(x, what, pob), "passive": lambda: change_passive(x, what), "config": lambda: change_config(x, what)}.get(kind)
        if not do or not what:
            raise BadChange(f"{part!r}: start with gem:, skill:, also:, times:, item:, rune:, passive: or config:")
        do()
    return plan


def cannot_be_had(file: str) -> set[str]:
    """What of this build no player can get: removed gems and items, impossible modifiers, too many sockets."""
    return ({f"{thing} ({why})" for level, _, thing, why in obtainable.check_xml(file) if level == "FAIL"}
            | {f"{thing} ({why})" for level, thing, why in affix_check.check_xml(file) if level == "FAIL"})


def measure(pob: Pob, plan: dict, folder: str) -> dict:
    """PoB's numbers for a one-loadout plan, with the points it spends."""
    with tempfile.NamedTemporaryFile("w", suffix=".xml", dir=folder, delete=False, encoding="utf-8") as f:
        f.write(make_build.compose(plan, pob, []))
    pob.load(f.name)
    m = pob.loadout(plan["loadouts"][0]["name"])["base"]
    lost = make_build.missing(pob, plan["loadouts"][0])
    if lost:
        raise BadChange("; ".join(lost))
    return {**m, "points": pob.view()["points"]["used"], "gone": cannot_be_had(f.name)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("variants", nargs="+")
    ap.add_argument("--loadout", required=True)
    ap.add_argument("--best", type=Path, metavar="FILE")
    fight_average.option(ap)
    ap.add_argument("--keep", nargs=2, metavar=("N", "FILE"))
    a = ap.parse_args()
    if a.average:
        return fight_average.again(main, a)
    target = a.best or (Path(a.keep[1]) if a.keep else None)
    if target and target.exists():
        print(f"{target} exists already: this never writes over a build", file=sys.stderr)
        return 2
    try:
        plan = make_build.plan_of(a.build, a.loadout)
    except (make_build.BadPlan, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    crew = skill_test.Crew()
    with tempfile.TemporaryDirectory() as tmp:
        def one(pob: Pob, text: str | None):
            try:
                changed = variant(plan, text, pob) if text else plan
                return changed, measure(pob, changed, tmp)
            except (BadChange, make_build.BadPlan, PobError, ValueError, KeyError) as e:
                return None, str(e)
        try:
            (_, base), *rows = crew.each(one, [None, *a.variants])
        finally:
            crew.close()
    if isinstance(base, str):
        print(f"the build itself can't be made again as a plan: {base}", file=sys.stderr)
        return 1
    need = {"rarity": 100, "chaos": 50, "recovery": max(0.0, gear_search.RECOVERY * gear_search.recovery(base))}
    had = {t.split()[0] for t in gear_search.lacks(base, need)}
    print(f"as it is: {base['dps']:,.0f} Full DPS, {base['ehp']:,.0f} effective life, {base['points']} points"
          + (f"; short of {', '.join(gear_search.lacks(base, need))}" if had else ""))
    good = []
    for n, (text, (_, m)) in enumerate(zip(a.variants, rows), 1):
        if isinstance(m, str):
            print(f"{n}. {text}\n   can't: {m}")
            continue
        short = gear_search.lacks(m, need)
        new = [t for t in short if t.split()[0] not in had]
        gone = sorted(m["gone"] - base["gone"])
        if not new and not gone:
            good.append((m["dps"], n))
        print(f"{n}. {text}\n   {100 * (m['dps'] / base['dps'] - 1) if base['dps'] else 0:+.1f}% damage ({m['dps']:,.0f}), {100 * (m['ehp'] / base['ehp'] - 1):+.1f}% effective life, "
              f"{100 * (m['move'] - base['move']):+.0f}% movement speed, {m['points'] - base['points']:+d} points" + (f"; NOW SHORT OF {', '.join(new)}" if new else "")
              + (f"\n   NOBODY CAN GET THIS: {'; '.join(gone)}" if gone else ""))
    if target:
        n = int(a.keep[0]) if a.keep else max(good, default=(0, 0))[1]
        if not 1 <= n <= len(rows) or rows[n - 1][0] is None:
            print("nothing written: no such variant, or none that keeps what the build needs", file=sys.stderr)
            return 1
        make_build.make(rows[n - 1][0], target)
        print(f"Wrote variant {n} to {target}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
