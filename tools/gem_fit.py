#!/usr/bin/env python3
"""Whether a gem works with the weapons worn, and where Path of Building's gem numbers differ from the game's own files.

  python tools/gem_fit.py weapons "Wind Dancer"    what must be held
  python tools/gem_fit.py compare                  every gem in PoB against the pinned client export (a 37 MB download);
                                                   writes tools/gem_differences.json, which build_check.py reads

PoB counts a buff such as Wind Dancer whatever is held; the game doesn't. The weapons come from the gem pages (data/skill-gems-1_0),
the classes of what is worn from data/item-bases, because PoB calls a quarterstaff and a caster's staff the same.
COMPARE looks at the first part of each skill at levels 1 and 20, and at the Spirit it reserves. PoB writes the other parts as what
they add to the first, so those aren't compared. Run it again after moving a pin.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import obtainable  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "data/skill-gems-1_0"
DIFFERENCES = ROOT / "tools/gem_differences.json"
URL = "https://raw.githubusercontent.com/repoe-fork/poe2/{commit}/data/skills.json"
CLASSES = {"One Hand Sword": "One Hand Swords", "Two Hand Sword": "Two Hand Swords", "One Hand Mace": "One Hand Maces", "Two Hand Mace": "Two Hand Maces",
           "One Hand Axe": "One Hand Axes", "Two Hand Axe": "Two Hand Axes", "Quarterstaff": "Quarterstaves", "Spear": "Spears", "Dagger": "Daggers",
           "Claw": "Claws", "Flail": "Flails", "Bow": "Bows", "Crossbow": "Crossbows", "Talisman": "Talismans", "Trap": "Traps"}
MARTIAL = set(CLASSES.values())
MELEE = MARTIAL - {"Bows", "Crossbows", "Traps"}
SWORDS = {"One Hand Swords", "Two Hand Swords"}
SHIELDS = {"Tower Shields", "Crest Shields", "Targes", "Bucklers"}
NEAR = 0.011    # a rounding apart is no difference


@lru_cache(None)
def _pages() -> dict[str, tuple[str, str]]:
    """gem name in lower case -> (weapons it needs, its kind)."""
    out = {}
    for f in (PAGES / "gems").glob("*.md"):
        head = f.read_text(encoding="utf-8").split("\n## ", 1)[0]
        got = {k: v for k, v in re.findall(r"^- \*\*(Weapons|Kind):\*\* (.*)$", head, re.M)}
        name, need = head.splitlines()[0].removeprefix("# ").strip().lower(), got.get("Weapons", "")
        if name in out:   # Mace Strike has a page for each weapon it comes with
            need = f"{out[name][0]}, {need}" if out[name][0] and need else ""
        out[name] = (need, got.get("Kind", ""))
    return out


@lru_cache(None)
def _texts() -> dict[str, str]:
    pages = [f.read_text(encoding="utf-8") for f in (PAGES / "gems").glob("*.md")]
    return {p.splitlines()[0].removeprefix("# ").strip().lower(): p for p in pages}


def text(gem: str) -> str:
    """The gem's whole page, which also names the skills it grants or triggers."""
    return _texts().get(gem.lower(), "")


def weapons(gem: str) -> str:
    """What must be held, in the gem page's words. '' when anything will do."""
    return _pages().get(gem.lower(), ("", ""))[0]


def is_buff(gem: str) -> bool:
    return _pages().get(gem.lower(), ("", ""))[1].startswith("spirit")


@lru_cache(None)
def _classes() -> dict[str, str]:
    return {json.loads(line)["name"]: json.loads(line)["class_name"] for line in (ROOT / "data/item-bases/bases.jsonl").read_text(encoding="utf-8").splitlines()}


def held(bases: list[str]) -> list[str]:
    """The item classes of the bases in one weapon set. Runeforged and Runemastered bases that the table lacks count as their plain base."""
    known = _classes()
    return [known.get(b) or known.get(re.sub(r"^Rune(?:forged|mastered) ", "", b)) or "?" for b in bases]


def fits(need: str, classes: list[str]) -> bool:
    """Whether this weapon set meets one of the needs."""
    if not need or "?" in classes:
        return True
    arms = [c for c in classes if c in MARTIAL]
    empty = not [c for c in classes if c not in SHIELDS | {"Foci", "Quivers"}]

    def one(n: str) -> bool:
        if n == "Unarmed":
            return empty
        if n in CLASSES:
            return CLASSES[n] in arms
        if n.startswith("Any ") and "Weapon" in n:
            pool = (MELEE if "Melee" in n else MARTIAL) - ({"Talismans"} if "non-Talisman" in n else set())
            return any(c in pool for c in arms)
        if n.endswith("Shield") and "&" not in n:
            return any(c in SHIELDS - ({"Bucklers"} if "Armoured" in n else set()) for c in classes)
        if n == "Dual Swords":
            return len([c for c in arms if c in SWORDS]) > 1
        if n == "Dual Daggers":
            return arms.count("Daggers") > 1
        if n == "Dagger & Parrying Shield":
            return "Daggers" in arms and any(c in ("Targes", "Bucklers") for c in classes)
        return True   # a unique that brings its own skill
    return any(one(n.strip()) for n in re.split(r", | or ", need))


def differences() -> dict[str, list[str]]:
    """gem name in lower case -> what PoB has wrong about it."""
    if not DIFFERENCES.exists():
        return {}
    return {k.lower(): v for k, v in json.loads(DIFFERENCES.read_text(encoding="utf-8"))["gems"].items()}


def _client_stats(part: dict, level: int) -> dict[str, float]:
    fixed, now = part.get("static", {}).get("stats", []), part["per_level"].get(str(level), {}).get("stats") or []
    out = {}
    for n in range(max(len(fixed), len(now))):
        row = {**((fixed[n] if n < len(fixed) else None) or {}), **((now[n] if n < len(now) else None) or {})}
        if row.get("id") and row.get("value"):
            out[row["id"]] = float(row["value"])
    return out


def compare(client: dict) -> dict[str, list[str]]:
    """PoB's gems against the client's skills."""
    import gem_catalogue
    _, gems, skills = gem_catalogue.load_pob(ROOT / "vendor/pob-poe2-full")
    out: dict[str, list[str]] = {}
    for g in gems.values():
        i = g.get("grantedEffectId")
        if i not in client or i not in skills or (obtainable.check_gem(g["name"]) or ("",))[0] == "FAIL":
            continue
        parts = skills[i].get("statSets") or {}
        parts = parts if isinstance(parts, list) else list(parts.values())
        said = []
        for level in (1, 20) if (g.get("naturalMaxLevel") or 1) > 1 else (1,):
            ours = {k: float(v) for k, v in gem_catalogue.set_stats(parts[0], level).items() if v} if parts else {}
            theirs = _client_stats(client[i]["stat_sets"][0], level) if client[i]["stat_sets"] else {}
            said += [f"level {level}: {k} is {ours.get(k, 0):g} in PoB, {theirs.get(k, 0):g} in the game" for k in sorted(ours.keys() | theirs.keys())
                     if abs(ours.get(k, 0) - theirs.get(k, 0)) > NEAR * max(1.0, abs(theirs.get(k, 0)))]
        spirit = (gem_catalogue.level_of(skills[i].get("levels"), 1) or {}).get("spiritReservationFlat") or 0
        real = (client[i].get("static", {}).get("reservations") or {}).get("spirit")   # minions list theirs elsewhere
        if real is not None and spirit != real:
            said.append(f"reserves {spirit} Spirit in PoB, {real} in the game")
        if said:
            out[g["name"]] = said
    return dict(sorted(out.items()))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("weapons")
    p.add_argument("gem")
    p = sub.add_parser("compare")
    p.add_argument("--file", type=Path, help="a skills.json you have already")
    a = ap.parse_args()
    if a.cmd == "weapons":
        if a.gem.lower() not in _pages():
            print(f"No gem called {a.gem}.")
            return 1
        print(f"{a.gem}: {weapons(a.gem) or 'any weapon, or none'}")
        return 0
    pin = next(s for s in json.loads((ROOT / "vendor/repoe-poe2.lock").read_text(encoding="utf-8"))["sources"] if s["name"] == "repoe-poe2")
    if a.file:
        text = a.file.read_text(encoding="utf-8")
    else:
        with urllib.request.urlopen(URL.format(commit=pin["commit"]), timeout=300) as r:
            text = r.read().decode("utf-8")
    found = compare(json.loads(text))
    body = {"pob": json.loads((ROOT / "vendor/pob-poe2.lock").read_text(encoding="utf-8"))["commit"], "client": pin["commit"], "client_version": pin["client_version"], "gems": found}
    DIFFERENCES.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, said in found.items():
        print(f"{name}: {'; '.join(said)}")
    print(f"{len(found)} gems differ. Wrote {DIFFERENCES.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
