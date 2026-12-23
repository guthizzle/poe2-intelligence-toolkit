#!/usr/bin/env python3
"""Build data/uniques/ from a poe2db raw snapshot and the pinned PoB uniques.

Usage: python tools/uniques_build.py research/raw/<date>_poe2db-uniques.jsonl

Inputs:
  - the raw snapshot written by tools/poe2db_uniques.py (1.0 data, as poe2db shows it)
  - vendor/pob-poe2-old/src/Data/Uniques/*.lua (python tools/pob_sync.py --old), the "before" side of the
    0.5 -> 1.0 comparison
  - vendor/pob-poe2/src/Data/Uniques/*.lua (python tools/pob_sync.py), a second source for the 1.0 text
  - tools/uniques_known.json: second names, corrections from the official notes, and why the sources differ
Outputs (data/uniques/): uniques.jsonl, by-slot/*.md, by-mechanic/*.md, names.md,
changes-0_5-to-1_0.md, source-differences.md. README.md is hand-written; counts are printed.
Stdlib only.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import pob_sync  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "uniques"
KNOWN = ROOT / "tools" / "uniques_known.json"
SHOWN = 16  # how many of the lines only some copies have go in the by-slot page
CULTURES = ("Ezomyte", "Vaal", "Kalguuran", "Maraketh", "Karui", "Eternal", "Faridun", "Templar")

SLOTS = [  # (slot file, item classes)
    ("helmet", {"Helmets"}), ("body-armour", {"Body Armours"}), ("gloves", {"Gloves"}),
    ("boots", {"Boots"}), ("amulet", {"Amulets"}), ("ring", {"Rings"}), ("belt", {"Belts"}),
    ("weapon", {"Bows", "Crossbows", "Daggers", "Claws", "One Hand Maces", "One Hand Swords", "One Hand Axes",
                "Quarterstaves", "Sceptres", "Spears", "Staves", "Talismans", "Two Hand Maces", "Two Hand Swords",
                "Two Hand Axes", "Wands", "Flails", "Traps"}),
    ("offhand", {"Bucklers", "Crest Shields", "Tower Shields", "Targes", "Foci", "Quivers"}),
    ("jewel", {"Jewels"}), ("flask", {"Life Flasks", "Mana Flasks"}), ("charm", {"Charms"}),
    ("relic", {"Relics"}), ("tablet", {"Tablet"}),
]

# mechanic -> pattern over lower-cased mod text, flavour excluded. Word stems on purpose.
MECHANICS = {
    "poison": r"poison", "bleed": r"bleed", "ignite": r"ignit|flammab", "freeze-chill": r"freez|chill",
    "shock-electrocute": r"shock|electrocut", "chaos": r"chaos", "fire": r"\bfire", "cold": r"\bcold",
    "lightning": r"lightning", "physical": r"physical", "elemental": r"elemental",
    "withered": r"wither", "curse": r"curse|hex", "exposure": r"exposure", "impale": r"impale",
    "spirit": r"\bspirit\b", "presence-aura": r"presence|\baura", "minion": r"minion|companion|reviv",
    "totem": r"totem", "trap-hazard": r"\btrap|hazard", "spell": r"\bspell", "attack": r"\battack",
    "projectile": r"projectile|arrow|bolt", "area": r"area of effect|\barea\b", "melee": r"melee|strike",
    "critical": r"critical", "speed": r"attack speed|cast speed|skill speed", "movement": r"movement speed|sprint",
    "life": r"\blife\b", "mana": r"\bmana\b", "energy-shield": r"energy shield", "armour": r"\barmour",
    "evasion": r"evasion|evade", "block": r"\bblock", "deflect": r"deflect", "leech": r"leech",
    "recoup-regen": r"recoup|regenerat", "guard": r"\bguard\b", "resistance": r"resistance",
    "charges": r"power charge|frenzy charge|endurance charge|\bcharges?\b", "flask": r"\bflask", "charm": r"\bcharm",
    "rage": r"\brage\b", "glory": r"\bglory\b", "stun-heavy-stun": r"\bstun|daze", "armour-break": r"armour break|fully broken",
    "rune-socket": r"\brune|socket", "jewel-radius": r"radius|passives? in|passive skills? in",
    "attributes": r"strength|dexterity|intelligence|attributes", "skill-levels": r"to level of",
    "corpse": r"corpse", "warcry": r"warcry", "herald": r"herald", "mark": r"\bmark\b|\bmarks\b",
    "infusion-remnant": r"remnant|infusion", "rarity": r"rarity", "light-radius": r"light radius",
}
MECH_RE = {k: re.compile(v) for k, v in MECHANICS.items()}


RANGE = re.compile(r"\((-?\d+(?:\.\d+)?)([-—–])(-?\d+(?:\.\d+)?)\)")


def low_to_high(s: str) -> str:
    """Both sources print a range that counts down as "(50—35)% reduced"; write every range from its low end."""
    return RANGE.sub(lambda m: m[0] if float(m[1]) <= float(m[3]) else f"({m[3]}{m[2]}{m[1]})", s)


def norm_mod(s: str) -> str:
    """Loose form for comparing PoB and poe2db wording of the same mod."""
    s = low_to_high(s).lower().replace("—", "-").replace("–", "-")
    s = re.sub(r"-\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)", r"(-\2--\1)", s)  # -(20-40) == (-40--20)
    s = re.sub(r"\b1 additional\b", "an additional", s).replace("+(", "(")
    s = re.sub(r"\(hidden\)", "", s)
    s = re.sub(r"s\b", "", s)  # Slot/Slots
    s = re.sub(r"^has ", "", s)
    return re.sub(r"[^a-z0-9%+\-().]", "", s)


# Lines that say what an item is rather than what it does. One source prints them and the other keeps them elsewhere.
NOT_A_MOD = re.compile(r"^(Corrupted|Mirrored|Raven-Touched|Extra blood|Has \d+ (Augment|Jewel) Sockets?( \(Hidden\))?)$")


def mod_diff(ours: list[str], pob: dict, version: str) -> dict | None:
    """Lines only one source has. Containment, not equality: PoB splits some long mods over two lines."""
    a = [x for x in ours if not NOT_A_MOD.match(x)]
    b = [x for x in pob["mods"] if not x.startswith("Grants Skill") and not NOT_A_MOD.match(x)]
    ours_all, theirs_all = "".join(map(norm_mod, a)), "".join(map(norm_mod, b))
    only_ours = sorted(x for x in a if norm_mod(x) not in theirs_all)
    only_pob = sorted(x for x in b if norm_mod(x) not in ours_all)
    if pob["options"]:  # PoB lists every line the item may roll; poe2db shows one of them, or "[Random Curse]"
        only_pob = [x for x in only_pob if x not in pob["options"]]
        only_ours = [x for x in only_ours if not re.search(r"\[[^\]]+\]|\brandom\b|Mage's Legacy", x)]
    return {"only_in_1_0": only_ours, f"only_in_pob_{version}": only_pob} if only_ours or only_pob else None


def is_hidden(line: str) -> bool:
    """poe2db shows some internal stats (art variations etc.) as lowercase ids ending in [n]."""
    return bool(re.search(r"\[\d+\]$", line)) and line[:1].islower()


def norm_name(s: str) -> str:
    """Match key for names; drops possessive 's because the notes write
    "Icefang's Orbit" for the item poe2db and PoB call "Icefang Orbit"."""
    s = re.sub(r"^the ", "", s.lower().strip()).replace("'", "")
    return re.sub(r"[^a-z]", "", re.sub(r"s\b", "", s))


# ---------- PoB (0.5.5-era) ----------

def pob_uniques(src: Path) -> dict[str, dict]:
    """Each unique's lines as it drops in that version of PoB. `options` holds the lines only some copies have."""
    out: dict[str, dict] = {}
    if not src.exists():
        sys.exit(f"{src} missing: run python tools/pob_sync.py")
    bases = pob_base_classes()
    for f in sorted(src.glob("*.lua")):
        text = f.read_text(encoding="utf-8")
        for block in re.findall(r"\[\[\n(.*?)\]\]", text, re.S):
            lines = [l.rstrip() for l in block.split("\n") if l.strip()]
            if len(lines) < 2:
                continue
            name, base = lines[0].strip(), ""
            variants, versions, mods, options, level = [], [], [], [], ""
            for l in lines[1:]:
                m = re.match(r"^(Variant|Version): ?(.*)$", l)
                if m:
                    (variants if m.group(1) == "Variant" else versions).append(m.group(2))
                    continue
                if re.match(r"^(Selected|Has Alt|League|Source|Implicits|Limited to|Radius|Sockets|LevelReq|Crafted|"
                            r"Allow Duplicate|Base Type Id)", l):
                    continue
                m = re.match(r"^Requires Level (\d+)", l)
                if m:
                    level = m.group(1)
                    continue
                keep, choice = True, False
                for kind, labels in (("variant", variants), ("version", versions)):
                    t = re.search(r"\{" + kind + r":([\d,]+)\}", l)
                    if t and labels:
                        idx = [int(x) for x in t.group(1).split(",")]
                        now = [i for i, v in enumerate(labels, 1) if not is_old(v)]
                        keep &= any(i in now for i in idx)
                        choice |= not set(now) <= set(idx)
                text = re.sub(r"\{[^}]*\}", "", l).strip()
                if text in bases or not base and not mods:  # the first line under the name, and any other base it has had
                    base = text if keep else base
                elif keep and text:
                    mods.append(text)
                    options += [text] * choice
            if norm_name(name) in out:  # one entry per version of the item, such as Grand Spectrum in each colour
                first = out[norm_name(name)]
                base = first["base"]
                options = [x for x in first["mods"] + mods if x not in first["mods"] or x not in mods] + first["options"] + options
                mods = first["mods"] + [x for x in mods if x not in first["mods"]]
            out[norm_name(name)] = {"name": name, "base": base, "level": level, "mods": mods, "options": options, "file": f.name}
    return out


BASE_TYPE_CLASS = {"Wand": "Wands", "Staff": "Staves", "Sceptre": "Sceptres", "Bow": "Bows", "Crossbow": "Crossbows",
                   "Spear": "Spears", "Dagger": "Daggers", "Claw": "Claws", "Flail": "Flails", "Talisman": "Talismans",
                   "One Handed Mace": "One Hand Maces", "Two Handed Mace": "Two Hand Maces",
                   "One Handed Sword": "One Hand Swords", "Two Handed Sword": "Two Hand Swords",
                   "One Handed Axe": "One Hand Axes", "Two Handed Axe": "Two Hand Axes", "Quarterstaff": "Quarterstaves",
                   "Helmet": "Helmets", "Body Armour": "Body Armours", "Gloves": "Gloves", "Boots": "Boots",
                   "Amulet": "Amulets", "Ring": "Rings", "Belt": "Belts", "Quiver": "Quivers", "Focus": "Foci",
                   "Shield": "Tower Shields", "Buckler": "Bucklers", "Jewel": "Jewels", "Charm": "Charms"}


def is_old(label: str) -> bool:
    """PoB marks what an item used to be as "Pre 0.4.0", or by the version itself."""
    return bool(re.search(r"\bPre \d", label) or re.fullmatch(r"\d+\.\d+\.\d+", label))


MADE_IN_CODE = {  # uniques PoB puts together in Special/Generated.lua: the file and name its modifiers have, less what it skips
    "Grip of Kulemak": ("ModItemExclusive", "PassageUnique",
                        {"PassageUniqueAmanamuReducedMovementPenalty", "PassageUniqueKurgalAbyssalWastingVolatility"}),
    "Heart of the Well": ("ModVeiled", "UniqueHeart", set()),
}


def made_in_code(src: Path) -> dict[str, list[str]]:
    """The modifiers a copy of those uniques can carry."""
    import lua_table
    out = {}
    for name, (file, prefix, skip) in MADE_IN_CODE.items():
        mods = lua_table.loads((src.parent / f"{file}.lua").read_text(encoding="utf-8"))
        out[name] = [" / ".join(re.sub(r"\s+", " ", m[i]).strip() for i in sorted(k for k in m if isinstance(k, int)))
                     for key, m in sorted(mods.items()) if key.startswith(prefix) and key not in skip]
        if not out[name]:
            sys.exit(f"{name}: Path of Building no longer has modifiers called {prefix}*")
    return out


def pob_base_classes() -> dict[str, str]:
    out = {}
    for f in (pob_sync.folder() / "src" / "Data" / "Bases").glob("*.lua"):
        for name, typ in re.findall(r'name = "([^"]+)",\s*type = "([^"]+)"', f.read_text(encoding="utf-8")):
            out[name] = BASE_TYPE_CLASS.get(typ, "")
    return out


# ---------- poe2db (1.0) ----------

def split_class(cls: str) -> tuple[str, str]:
    first, _, rest = cls.partition(" ")
    return (first, rest) if first in CULTURES and rest else ("", cls)


def slot_of(item_class: str) -> str:
    for slot, classes in SLOTS:
        if item_class in classes:
            return slot
    return "unknown"


def level_of(req: str) -> int | None:
    m = re.search(r"Level (\d+)", req)
    return int(m.group(1)) if m else None


def corrected(lines: list[str], fixes: list[dict], name: str) -> list[str]:
    """`lines` with what better sources say where the snapshot is wrong. A fix that no longer applies stops the build."""
    out = list(lines)
    for fix in fixes:
        if fix.get("old") and fix["old"] not in out:
            sys.exit(f"{KNOWN.name}: {name} no longer has {fix['old']!r}; remove or update that correction")
        if fix.get("old") and fix.get("new"):
            out[out.index(fix["old"])] = fix["new"]
        elif fix.get("old"):
            out.remove(fix["old"])
        elif fix["new"] in out:
            sys.exit(f"{KNOWN.name}: {name} already has {fix['new']!r}; remove that correction")
        else:
            out.append(fix["new"])
    return out


def build(snapshot: Path, pob_src: Path, pob_now_src: Path) -> None:
    known = json.loads(KNOWN.read_text(encoding="utf-8"))
    lines = snapshot.read_text(encoding="utf-8").splitlines()
    meta = json.loads(lines[0])["_meta"]
    raw = [json.loads(l) for l in lines[1:]]
    from_pob = bool(raw) and all(r.get("list_section") == "Path of Building" for r in raw)  # tools/pob_uniques_capture.py
    second_name = {norm_name(k): v["is"] for k, v in known["second_names"].items()}
    raw = [r for r in raw if not (r.get("missing_page") and norm_name(r.get("wanted_name", "")) in second_name)]
    notes = [n | {"name": second_name.get(norm_name(n["name"]), n["name"])} for n in meta["patch_note_entries"]]
    renamed_from = {norm_name(n["previously"]): n["name"] for n in notes if n["previously"]}
    for n in notes:  # "Aerisvane's Wings: Has been renamed to Pledge of Absolution."
        for l in n["lines"]:
            m = re.search(r"renamed to (?:the )?([A-Z][^.,;]+?)(?:[.,;]| and |$)", l)
            if m and norm_name(m.group(1)) != norm_name(n["name"]):
                renamed_from[norm_name(n["name"])] = m.group(1).strip()
    renamed_to = {norm_name(new): old for old, new in renamed_from.items()}
    note_by_name: dict[str, dict] = {}
    for n in notes:  # later entries (late additions) win
        note_by_name[norm_name(n["name"])] = n
    pob, pob_now = pob_uniques(pob_src), pob_uniques(pob_now_src)
    base_class = pob_base_classes()
    in_code = made_in_code(pob_now_src)

    rows, seen = [], set()
    note_names = {norm_name(n["name"]) for n in notes}
    absent: list[dict] = []
    for r in sorted(raw, key=lambda r: r.get("missing_page", False)):  # real pages first
        name = r.get("name") or r.get("wanted_name") or r["slug"].replace("_", " ")
        key = norm_name(name)
        if key in seen:
            continue  # same unique reached twice (list page and a patch-note spelling)
        if key in renamed_from and (r.get("missing_page") or not r.get("list_section")):
            continue  # old name of a renamed unique, e.g. Keeper's Oblation -> Benevolence
        if r.get("missing_page") and key not in note_names and not r.get("list_section"):
            absent.append({"name": name, "base": pob.get(key, {}).get("base", ""), "file": pob.get(key, {}).get("file", "")})
            continue  # a PoB 0.5 name with no 1.0 page
        seen.add(key)
        old_key = norm_name(renamed_to[key]) if key in renamed_to else key
        cls_full = (r.get("properties") or [""])[0] if r.get("base_type") else ""
        culture, item_class = split_class(cls_full)
        if not item_class and r.get("base_type"):
            item_class = base_class.get(r["base_type"], "")
        grants = [x["text"].replace("Grants Skill: ", "") for x in r.get("implicit", []) + r.get("explicit", [])
                  if x["text"].startswith("Grants Skill:")]
        implicit = [low_to_high(x["text"]) for x in r.get("implicit", []) if not x["text"].startswith("Grants Skill:")]
        explicit = [low_to_high(x["text"]) for x in r.get("explicit", []) if not x["text"].startswith("Grants Skill:")]
        cultivated = [[low_to_high(x) for x in c] for c in r.get("cultivated_mods", [])]
        hidden = [x for x in implicit + explicit if is_hidden(x)]
        implicit = [x for x in implicit if x not in hidden]
        explicit = [x for x in explicit if x not in hidden]
        fixes = [] if from_pob else known["corrections"].get(name, [])
        fixes = fixes + [f for f in known["corrections"]["*"] if not from_pob and f["old"] in implicit]
        implicit = corrected(implicit, [f for f in fixes if f.get("old") in implicit], name)
        explicit = corrected(explicit, [f for f in fixes if not f.get("cultivated") and f.get("new") not in implicit], name)
        if any(f.get("cultivated") for f in fixes):
            cultivated = [corrected(c, [f for f in fixes if f.get("cultivated")], name) for c in cultivated]
        note = note_by_name.get(key) or note_by_name.get(old_key)
        v10 = next((v for v in r.get("versions", []) if v["version"].startswith("1.0")), None)
        old_name = renamed_to.get(key, "")
        p = pob.get(key) or pob.get(old_key)

        if note and note["kind"] == "new":
            change = "new"
        elif note:
            change = note["kind"]  # reworked / rebalanced
        elif v10:
            change = "changed"
        elif p is None:
            change = "not-in-pob-0.5"
        else:
            change = "unchanged"

        q = pob_now.get(key) or pob_now.get(old_key)
        if p:  # a change to every item of a kind isn't this unique's own change
            every = {norm_mod(f["old"]): f["new"] for f in known["corrections"]["*"]}
            p = p | {"mods": [every.get(norm_mod(x), x) for x in p["mods"]]}
        pob_diff = mod_diff(implicit + explicit, p, "0_5") if p and change != "new" and explicit else None
        if p and change != "new" and p["base"] and r.get("base_type") and p["base"] != r["base_type"]:
            pob_diff = (pob_diff or {"only_in_1_0": [], "only_in_pob_0_5": []}) | {"base_in_0_5": p["base"]}
        now_diff = mod_diff(implicit + explicit, q, "1_0") if q and explicit else None
        why = known["differences"].get(name, "")
        if pob_diff and change == "unchanged":
            # No note says so, but if PoB changed its text between 0.5 and 1.0 as well, the item did change.
            # If PoB's text is the same in both, the two sources just write it differently: see source-differences.md.
            same = q and q["base"] == p["base"] and sorted(map(norm_mod, p["mods"])) == sorted(map(norm_mod, q["mods"]))
            change = "differs-from-pob" if not q else "unchanged" if same else "changed-no-note"

        if r.get("missing_page") or not explicit:
            stats = "partial" if from_pob else "not-published"
        elif any(RANGE.search(x) for x in explicit) or r.get("datamined_mods"):
            stats = "ranges"
        else:
            stats = "fixed" if name in known["fixed_text"] else "single-roll"

        text = " \n".join(implicit + explicit + grants + [l for c in cultivated for l in c]).lower()
        kw = {k.lower() for x in r.get("implicit", []) + r.get("explicit", []) for k in x.get("keywords", [])}
        mech = sorted(m for m, rx in MECH_RE.items() if rx.search(text) or any(rx.search(k) for k in kw))

        rows.append({
            "name": name, "slug": r["slug"], "slot": slot_of(item_class) if item_class else "unknown",
            "item_class": item_class, "culture": culture, "base_type": r.get("base_type") or "",
            "level": level_of(r.get("requirements", "")), "requirements": r.get("requirements", ""),
            "grants_skills": grants, "implicit": implicit, "explicit": explicit,
            "cultivated_mods": cultivated,
            "some_copies": [x for x in dict.fromkeys(in_code.get(name) or (q or {}).get("options", [])) if x not in explicit],
            "utility_lines": [x["text"] for x in r.get("other_lines", [])], "hidden_lines": hidden,
            "flavour": r.get("flavour", ""), "mechanics": mech,
            "change_0_5_to_1_0": change, "renamed_from": old_name,
            "patch_notes_1_0": ([l for l in v10["notes"][1:]] if v10 else []) or (note["lines"] if note and not note["previously"] else []),
            "stats": stats, "pob_0_5_diff": pob_diff, "pob_1_0_diff": now_diff, "difference_reason": why if now_diff else "",
            "corrections": [f["why"] for f in fixes if f["why"]],
            "second_names": [k for k, v in known["second_names"].items() if v["is"] == name],
            "released_in": ", ".join(r.get("info", {}).get("Release Version", [])),
            "on_poe2db_list": bool(r.get("list_section")),
            "source": r["url"], "note": known["not_published"].get(name, "") if stats == "not-published" else r.get("note", ""),
        })

    in_10 = {norm_name(x["name"]) for x in rows} | set(renamed_from)
    absent += [{"name": p["name"], "base": p["base"], "file": p["file"]} for k, p in pob.items() if k not in in_10]
    absent = sorted({a["name"]: a for a in absent}.values(), key=lambda a: a["name"])
    unmatched = sorted({n["name"] for n in notes if norm_name(n["name"]) not in in_10})
    if unmatched:
        print("patch-note names with no unique:", unmatched)
    rows.sort(key=lambda x: x["name"].lower())

    OUT.mkdir(parents=True, exist_ok=True)
    for sub in ("by-slot", "by-mechanic"):
        d = OUT / sub
        d.mkdir(exist_ok=True)
        for f in d.glob("*.md"):
            f.unlink()

    with (OUT / "uniques.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")

    def cell(s: str) -> str:
        return s.replace("|", "\\|").replace("\n", " ")

    tag = {"new": "new", "reworked": "reworked", "rebalanced": "rebalanced", "changed": "changed",
           "changed-no-note": "changed (no note)", "differs-from-pob": "differs?", "unchanged": "", "not-in-pob-0.5": "?"}

    # names.md
    with (OUT / "names.md").open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Uniques by name\n\nEvery 1.0 unique: slot, base, level, 1.0 change, stats coverage. "
                "Full record: `grep '\"name\": \"<Name>\"' uniques.jsonl`.\n\n"
                "| Name | Slot | Base | Lvl | 1.0 change | Stats |\n|---|---|---|---|---|---|\n")
        for x in rows:
            f.write(f"| {cell(x['name'])} | {x['slot']} | {cell(x['base_type'])} | {x['level'] or ''} | "
                    f"{x['change_0_5_to_1_0']} | {x['stats']} |\n")

    # by-slot
    by_slot = collections.defaultdict(list)
    for x in rows:
        by_slot[x["slot"]].append(x)
    for slot, xs in sorted(by_slot.items()):
        with (OUT / "by-slot" / f"{slot}.md").open("w", encoding="utf-8", newline="\n") as f:
            f.write(f"# Uniques: {slot} ({len(xs)})\n\nMods as poe2db shows them on {meta.get('retrieved', 'unknown date')}. "
                    "`—` ranges are lowest—highest.\n\n")
            for x in xs:
                head = f"## {x['name']}"
                bits = [b for b in (x["base_type"], x["culture"] and f"{x['culture']} {x['item_class']}" or x["item_class"],
                                    x["level"] and f"lvl {x['level']}", tag.get(x["change_0_5_to_1_0"]),
                                    x["stats"] != "ranges" and x["stats"]) if b]
                f.write(f"{head}\n\n{' · '.join(bits)}\n\n")
                for g in x["grants_skills"]:
                    f.write(f"- Grants: {g}\n")
                for m in x["implicit"]:
                    f.write(f"- (implicit) {m}\n")
                for m in x["explicit"]:
                    f.write(f"- {m}\n")
                if x["some_copies"]:
                    more = len(x["some_copies"]) - SHOWN
                    f.write(f"- Only some copies have: {' • '.join(x['some_copies'][:SHOWN])}"
                            f"{f' • and {more} more (`some_copies` in uniques.jsonl)' if more > 0 else ''}\n")
                if x["patch_notes_1_0"]:
                    f.write(f"- 1.0 notes: {' '.join(l.lstrip('- ').strip() for l in x['patch_notes_1_0'])}\n")
                f.write("\n")

    # by-mechanic
    by_mech = collections.defaultdict(list)
    for x in rows:
        for m in x["mechanics"]:
            by_mech[m].append(x)
    for m, xs in sorted(by_mech.items()):
        rx = MECH_RE[m]
        with (OUT / "by-mechanic" / f"{m}.md").open("w", encoding="utf-8", newline="\n") as f:
            f.write(f"# Uniques: {m} ({len(xs)})\n\nUniques with a mod matching `{MECHANICS[m]}` "
                    "(text match, so check the line). Lines shown are the matching ones.\n\n"
                    "| Name | Slot | 1.0 change | Matching lines |\n|---|---|---|---|\n")
            for x in xs:
                hits = [l for l in x["grants_skills"] + x["implicit"] + x["explicit"] if rx.search(l.lower())]
                hits += [f"(cultivated) {l}" for c in x["cultivated_mods"] for l in c if rx.search(l.lower())]
                f.write(f"| {cell(x['name'])} | {x['slot']} | {tag.get(x['change_0_5_to_1_0'])} | "
                        f"{cell(' • '.join(hits)) if hits else '(keyword only)'} |\n")

    # sub-indexes
    with (OUT / "by-slot" / "INDEX.md").open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Uniques by slot\n\nOne file per slot; each unique is a `## Name` section with its mods.\n\n"
                "| File | Uniques | Item classes |\n|---|---|---|\n")
        for slot, xs in sorted(by_slot.items()):
            classes = ", ".join(sorted({x["item_class"] for x in xs if x["item_class"]})) or "not published"
            f.write(f"| [{slot}.md]({slot}.md) | {len(xs)} | {classes} |\n")
    with (OUT / "by-mechanic" / "INDEX.md").open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Uniques by mechanic\n\nOne file per mechanic: a table of uniques with the matching mod lines. "
                "Matching is by text pattern, so check the line.\n\n| File | Uniques | Pattern |\n|---|---|---|\n")
        for m, xs in sorted(by_mech.items()):
            pattern = MECHANICS[m].replace("|", "\\|")
            f.write(f"| [{m}.md]({m}.md) | {len(xs)} | `{pattern}` |\n")

    # changes
    groups = collections.defaultdict(list)
    for x in rows:
        groups[x["change_0_5_to_1_0"]].append(x)
    with (OUT / "changes-0_5-to-1_0.md").open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Unique changes, 0.5 to 1.0.0\n\nFrom the 1.0.0 patch notes (via poe2db) and a mod diff "
                "against PoB's 0.5.5-era unique data.\n\n")
        order = [("new", "New in 1.0.0 (patch notes)"), ("reworked", "Reworked (patch notes)"),
                 ("rebalanced", "Rebalanced (patch notes)"), ("changed", "Changed (poe2db 1.0.0 history, not in the main notes list)"),
                 ("changed-no-note", "Changed without a note (the current PoB's text changed too)"),
                 ("differs-from-pob", "Mods differ from PoB 0.5.5, and the current PoB doesn't have the item to settle it"),
                 ("not-in-pob-0.5", "Not in the 1.0 notes and not in PoB's hand-written unique files (PoB generates some jewels in code and does not model tablets or relics)")]
        for key, title in order:
            xs = groups.get(key, [])
            f.write(f"## {title} ({len(xs)})\n\n")
            for x in xs:
                extra = f" (renamed from {x['renamed_from']})" if x["renamed_from"] else ""
                notes_txt = " ".join(l.lstrip("- ").strip() for l in x["patch_notes_1_0"])
                stats = "" if x["stats"] == "ranges" else f" [{x['stats']}]"
                f.write(f"- **{x['name']}**{extra} · {x['slot']}{stats}" + (f": {notes_txt}" if notes_txt else "") + "\n")
                if key in ("changed-no-note", "differs-from-pob") and x["pob_0_5_diff"]:
                    d = x["pob_0_5_diff"]
                    was = [f"base {d['base_in_0_5']}"] if "base_in_0_5" in d else []
                    now = [f"base {x['base_type']}"] if was else []
                    f.write(f"  - 1.0: {'; '.join(now + d['only_in_1_0']) or '-'}\n  - PoB 0.5: {'; '.join(was + d['only_in_pob_0_5']) or '-'}\n")
            f.write("\n")
        legacy = [x for x in rows if not x["on_poe2db_list"] and x["change_0_5_to_1_0"] not in ("new",)
                  and x["stats"] != "not-published"]
        f.write(f"## Have a poe2db page but are not on its 1.0 unique list ({len(legacy)})\n\n"
                "Possibly legacy or no longer dropping; not confirmed.\n\n")
        for x in legacy:
            f.write(f"- **{x['name']}** · {x['slot']} · first released {x['released_in'] or 'unknown'}\n")
        f.write(f"\n## In PoB 0.5.5 with no 1.0 page on poe2db ({len(absent)})\n\n"
                "Not proof of removal.\n\n")
        for p in absent:
            f.write(f"- **{p['name']}** ({p['base'] or '?'}, {p['file'] or 'not in PoB'})\n")

    apart = [x for x in rows if x["pob_1_0_diff"]]
    fixed = [x for x in rows if x["corrections"]]
    blank = [x for x in rows if x["stats"] == "not-published"]
    second = [(k, v) for k, v in known["second_names"].items()]
    with (OUT / "source-differences.md").open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Uniques where the sources differ\n\nWhat was corrected, what nobody has published, and where poe2db and the current "
                "Path of Building print different text, with the reason. Built from `tools/uniques_known.json`.\n\n"
                f"## Corrected here ({len(fixed)})\n\n")
        for x in fixed:
            f.write(f"- **{x['name']}**: {' '.join(x['corrections'])}\n")
        f.write(f"\n## Modifiers not published ({len(blank)})\n\n")
        for x in blank:
            f.write(f"- **{x['name']}**: {x['note']}\n")
        f.write(f"\n## Second names ({len(second)})\n\nThe notes use these names for items the game calls something else.\n\n")
        for k, v in second:
            f.write(f"- **{k}** is {v['is']}. {v['why']}\n")
        f.write(f"\n## poe2db and the current Path of Building differ ({len(apart)})\n\n")
        for x in apart:
            d = x["pob_1_0_diff"]
            f.write(f"- **{x['name']}** · {x['slot']}: {x['difference_reason'] or 'NOT EXPLAINED'}\n"
                    f"  - Here: {'; '.join(d['only_in_1_0']) or '-'}\n  - PoB: {'; '.join(d['only_in_pob_1_0']) or '-'}\n")
    unexplained = [x["name"] for x in apart if not x["difference_reason"]] + [x["name"] for x in blank if not x["note"]]
    if unexplained and not from_pob:
        print(f"no reason in {KNOWN.name} for:", unexplained)
    idle = sorted(set(known["differences"]) - {x["name"] for x in apart} | set(known["not_published"]) - {x["name"] for x in blank}
                  | set(known["corrections"]) - {"*"} - {x["name"] for x in rows})
    if idle and not from_pob:
        print(f"no longer needed in {KNOWN.name}:", idle)

    counts = collections.Counter(x["change_0_5_to_1_0"] for x in rows)
    print(f"{len(rows)} uniques; changes {dict(counts)}; absent-from-1.0 {len(absent)}")
    print("stats", dict(collections.Counter(x["stats"] for x in rows)))
    print("slots", dict(collections.Counter(x["slot"] for x in rows)))
    print("mechanics", {m: len(v) for m, v in sorted(by_mech.items())})


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        args = sys.argv[1:]
        if len(args) != 1:
            sys.exit(__doc__)
        build(Path(args[0]).resolve(), pob_sync.old_checkout()[0] / "src" / "Data" / "Uniques", pob_sync.folder() / "src" / "Data" / "Uniques")
        datasets.stamp("uniques", [Path(args[0]), datasets.pin("pob-poe2-old"), datasets.pin("pob-poe2")])
