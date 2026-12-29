#!/usr/bin/env python3
"""Tier every gear base for a NeverSink-style (FilterBlade) PoE2 filter.

Inputs
  --filter   a NeverSink/FilterBlade .filter (read only, never modified)
  --bases    data/item-bases/bases.jsonl (D-item-bases)
  --usage    optional usage.json from sample_usage.js: list of characters
             {"c": ascendancy, "w": weight, "i": [[slot, rarity, base, ilvl], ...]}
  --against  optional tiers.csv of an earlier run: prints the bases the filter has in another tier than that run proposed
Outputs (in --out)
  tiers.csv          one row per base: class, drop level, current tier, usage, proposed tier
  tiers.md           per-class summary of changes
  <name>.filter      copy of the filter with the shared base-tier lists rewritten

Rule, --mode global (default): a base's tier comes from how many characters
wear it as rare or magic: t1 3000+, t2 1000+, t3 300+, t4 50+ (of ~124k);
jewellery j1 15000+, j2 6000+, j3 500+. Fewer -> untiered. The low-base cap
below still applies, and martial weapon bases that drop below level 45 are
untiered unless they grant a skill (low base damage, no endgame use).

Rule, --mode per-class: within each item class, sort bases by rare+magic usage.
A base starts in the tier where the cumulative share before it falls:
under 40% -> t1, 70% -> t2, 90% -> t3, 99.5% -> t4. Bases under 0.3% of
their class, or past 99.5%, keep t4 if they were tiered, else they are left
untiered (the filter's catch-alls handle them).
Jewellery: j1 40%, j2 75%, j3 99.5%. Gear bases that drop below level 45
are capped at t3 unless they grant a skill or have an implicit, or are
jewellery or quivers: players wear them as low-requirement stat sticks. Without --usage the current tiers are
kept, so the output equals the input.
"""
import argparse, collections, csv, json, re, sys
from pathlib import Path

GEAR, JEWEL = ("t1", "t2", "t3", "t4"), ("j1", "j2", "j3")
JEWEL_CLASSES = {"Rings", "Amulets", "Belts"}
CUTS = [(0.40, "t1"), (0.70, "t2"), (0.90, "t3"), (0.995, "t4")]
JCUTS = [(0.40, "j1"), (0.75, "j2"), (0.995, "j3")]
LOW_BASE = 45       # gear bases that drop below this are capped at t3 (worn as low-requirement stat sticks)
LOW_EXEMPT = JEWEL_CLASSES | {"Quivers"}
# Martial weapons: base damage scales with drop level, so a low-level base has
# no endgame use (players keep one only as a weapon-swap skill holder). The owner,
# 2026-12-20: drop them unless the base grants a skill. Caster weapons (wands,
# staves, sceptres) keep the t3 cap above.
MARTIAL = {"Bows", "Claws", "Crossbows", "Daggers", "Flails", "One Hand Axes",
           "One Hand Maces", "One Hand Swords", "Quarterstaves", "Spears",
           "Talismans", "Traps", "Two Hand Axes", "Two Hand Maces", "Two Hand Swords"}
MIN_SHARE = 0.003
# Global mode (default): tier on how many characters wear the base at all, so a
# niche class (bucklers) can't get top tier just by leading its own small class.
GEAR_MIN = [(3000, "t1"), (1000, "t2"), (300, "t3"), (50, "t4")]
JEWEL_MIN = [(15000, "j1"), (6000, "j2"), (500, "j3")]   # a base worn by under 0.3% of its class gets no tier from usage


def read_filter(path):
    lines = open(path, encoding="utf-8", newline="").read().splitlines(keepends=True)
    return lines


def tier_of(tag):
    """The base tier a rule's tag stands for: t1 to t4 for gear, j1 to j3 for jewellery, else None."""
    if m := re.match(r"rr (t[1-4])(_|$)", tag):
        return m[1]
    m = re.match(r"rr->jewellery(?:eg)? t([1-3])$", tag)
    return f"j{m[1]}" if m else None


def tier_lists(lines):
    """{tier: (its bases, every line that holds the same list)}. The rules for rare gear say which list is which tier, whatever its length."""
    groups = collections.defaultdict(list)  # frozenset(bases) -> [line idx]
    tiers = collections.defaultdict(set)    # tier -> the lists its rules hold
    tag = None
    for i, ln in enumerate(lines):
        if re.match(r"^#?\s*(Show|Hide|Minimal)\b", ln) and (m := re.search(r"\$type->(\S+)(?:\s+\$tier->(\S+))?", ln)):
            tag = f"{m[1]} {m[2] or ''}"
        elif not ln.strip():
            tag = None
        elif tag and ln.lstrip("#\t ").startswith("BaseType"):
            bases = frozenset(re.findall(r'"([^"]+)"', ln))
            groups[bases].append(i)
            if tier := tier_of(tag):
                tiers[tier].add(bases)
    if mixed := [t for t, found in tiers.items() if len(found) > 1]:
        sys.exit(f"the filter's rules for {', '.join(sorted(mixed))} hold different lists of bases, so none can be called the tier's: make them the same in FilterBlade first")
    if missing := [t for t in (*GEAR, *JEWEL) if t not in tiers]:
        sys.exit(f"no rule tagged $type->rr or $type->rr->jewellery holds the bases of {', '.join(missing)}: NeverSink renamed his rules, so tier_of() needs their new names")
    return {t: (sorted(b), groups[b]) for t in sorted(tiers) for b in tiers[t]}


def differences(current, saved):
    """[(base, saved tier, tier in the filter)] of bases that stand in another tier than a saved tiers.csv proposed. "" is untiered."""
    return [(b, saved.get(b, ""), current.get(b, "")) for b in sorted(saved.keys() | current.keys()) if saved.get(b, "") != current.get(b, "")]


# poe.ninja "items" filter names (Rare/Magic <kind>) per D-item-bases class.
NINJA_KIND = {
    "Amulets": "Amulet", "Belts": "Belt", "Body Armours": "Body Armour", "Boots": "Boots",
    "Bows": "Bow", "Bucklers": "Buckler", "Crossbows": "Crossbow", "Daggers": "Dagger",
    "Foci": "Focus", "Gloves": "Gloves", "Helmets": "Helmet", "One Hand Maces": "One Handed Mace",
    "One Hand Swords": "One Handed Sword", "Quarterstaves": "Quarterstaff", "Quivers": "Quiver",
    "Rings": "Ring", "Sceptres": "Sceptre", "Crest Shields": "Shield", "Tower Shields": "Shield",
    "Targes": "Shield", "Spears": "Spear", "Staves": "Staff", "Talismans": "Talisman",
    "Traps": "Trap", "Two Hand Maces": "Two Handed Mace", "Two Hand Swords": "Two Handed Sword",
    "Wands": "Wand",
}


def load_ninja_slots(data, base_class):
    """{"Rare Body Armour": {"tot": n, "m": {base: characters}}, ...} -> base -> count.

    A weapon filter (e.g. Rare Bow) returns bases for both weapon slots, so a base
    only counts from the filter of its own class. Rare and Magic counts are added.
    """
    used = collections.defaultdict(float)
    for base, cls in base_class.items():
        kind = NINJA_KIND.get(cls)
        if not kind:
            continue
        for rarity in ("Rare", "Magic"):
            used[base] += data.get(f"{rarity} {kind}", {}).get("m", {}).get(base, 0)
    return used, max((v.get("tot", 0) for v in data.values()), default=0)


def load_usage(path, base_class):
    used = collections.defaultdict(float)
    chars = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(chars, dict):
        return load_ninja_slots(chars, base_class)
    for ch in chars:
        w = ch.get("w", 1.0)
        seen = set()
        for slot, rarity, base, ilvl in ch.get("i", []):
            if rarity not in ("Rare", "Magic", "RunicRare") or base not in base_class:
                continue
            key = (slot, base)
            if key in seen:
                continue
            seen.add(key)
            used[base] += w
    return used, len(chars)


def propose_global(by_class, used, cur_tier, drop, special=frozenset(), grants=frozenset()):
    out = {}
    for cls, names in by_class.items():
        mins = JEWEL_MIN if cls in JEWEL_CLASSES else GEAR_MIN
        for n in names:
            u = used.get(n, 0)
            t = next((t for m, t in mins if u >= m), "")
            if (t in ("t1", "t2") and cls not in LOW_EXEMPT and n not in special
                    and drop.get(n, 0) < LOW_BASE):
                t = "t3"
            if cls in MARTIAL and n not in grants and drop.get(n, 0) < LOW_BASE:
                t = ""
            out[n] = t
    return out


def propose(by_class, used, cur_tier, drop, special=frozenset()):
    out = {}
    for cls, names in by_class.items():
        cuts = JCUTS if cls in JEWEL_CLASSES else CUTS
        last = cuts[-1][1]
        tot = sum(used.get(n, 0) for n in names)
        ranked = sorted(names, key=lambda n: -used.get(n, 0))
        cum = 0.0
        for n in ranked:
            u = used.get(n, 0)
            if u > 0 and tot > 0 and u / tot >= MIN_SHARE:
                cum += u
                out[n] = next((t for c, t in cuts if (cum - u) / tot < c), "")
                if not out[n] and cur_tier.get(n):
                    out[n] = last
                if (out[n] in ("t1", "t2") and cls not in LOW_EXEMPT and n not in special
                        and drop.get(n, 0) < LOW_BASE):
                    out[n] = "t3"
            elif cur_tier.get(n):
                out[n] = last
            else:
                out[n] = ""
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--filter", required=True)
    ap.add_argument("--bases", required=True)
    ap.add_argument("--usage")
    ap.add_argument("--against", help="a saved tiers.csv to compare the filter with; then --out may be left out")
    ap.add_argument("--out")
    ap.add_argument("--mode", choices=["global", "per-class"], default="global",
                    help="global: tier on total wearers (default); per-class: tier on share within the class")
    a = ap.parse_args()
    if not (a.out or a.against):
        ap.error("say what to do: --out, --against or both")

    lines = read_filter(a.filter)
    current = tier_lists(lines)
    cur_tier = {b: t for t, (bs, _) in current.items() for b in bs}
    print("bases in each tier: " + ", ".join(f"{t} {len(bs)}" for t, (bs, _) in current.items()))
    if a.against:
        with open(a.against, encoding="utf-8", newline="") as f:
            found = differences(cur_tier, {r["base"]: r["proposed_tier"] for r in csv.DictReader(f)})
        print(f"{len(found)} bases stand in another tier than in {Path(a.against).name}:")
        for base, was, now in found:
            print(f"  {base}: {was or 'untiered'} -> {now or 'untiered'}")
    if not a.out:
        return
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    rows = [json.loads(l) for l in open(a.bases, encoding="utf-8")]
    base_class, drop, special, grants = {}, {}, set(), set()
    for r in rows:
        if r["release_state"] != "released" or r["name"].startswith("["):
            continue
        if r.get("grants") or any(i.get("text") for i in r.get("implicits", [])):
            special.add(r["name"])   # granted skill or real implicit: base matters at any level
        if r.get("grants"):
            grants.add(r["name"])
        base_class.setdefault(r["name"], r["class_name"])
        drop.setdefault(r["name"], r["drop_level"])
    tiered_classes = {base_class[b] for b in cur_tier if b in base_class}
    by_class = collections.defaultdict(list)
    for n, c in base_class.items():
        if c in tiered_classes:
            by_class[c].append(n)

    if a.usage:
        used, nchars = load_usage(a.usage, base_class)
        fn = propose_global if a.mode == "global" else propose
        new = (fn(by_class, used, cur_tier, drop, special, grants) if a.mode == "global"
               else fn(by_class, used, cur_tier, drop, special))
    else:
        used, nchars, new = {}, 0, dict(cur_tier)

    with open(out / "tiers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["base", "class", "drop_level", "current_tier", "usage_weighted", "class_share", "proposed_tier"])
        for c in sorted(by_class):
            tot = sum(used.get(n, 0) for n in by_class[c]) or 1
            for n in sorted(by_class[c], key=lambda n: (-used.get(n, 0), -drop.get(n, 0), n)):
                w.writerow([n, c, drop.get(n), cur_tier.get(n, ""), round(used.get(n, 0), 2),
                            f"{used.get(n, 0) / tot:.3f}", new.get(n, "")])

    md = [f"# Proposed base tiers\n\nUsage rows (largest slot total or characters): {nchars}. Source filter: {Path(a.filter).name}.\n"]
    for c in sorted(by_class):
        ch = [(n, cur_tier.get(n, "-"), new.get(n) or "-") for n in by_class[c]
              if (cur_tier.get(n, "") != (new.get(n) or ""))]
        if ch:
            md.append(f"\n## {c}\n\n| Base | Now | Proposed |\n|---|---|---|\n" +
                      "".join(f"| {n} | {o} | {p} |\n" for n, o, p in sorted(ch, key=lambda x: (x[2], x[0]))))
    (out / "tiers.md").write_text("".join(md), encoding="utf-8")

    # Rewrite every copy of each shared list.
    patched = list(lines)
    for t, (old, idx) in current.items():
        want = {n for n, v in new.items() if v == t}
        if not want:
            continue
        for i in idx:
            kept = [n for n in re.findall(r'"([^"]+)"', patched[i]) if n in want]
            names = kept + sorted(want - set(kept))   # keep the filter's order, append new bases
            lead = re.match(r"^(\s*#?\s*)", patched[i]).group(1)
            eol = "\r\n" if patched[i].endswith("\r\n") else "\n"
            patched[i] = f'{lead}BaseType == ' + " ".join(f'"{n}"' for n in names) + eol
    with open(out / (Path(a.filter).stem + "-basetiers.filter"), "w", encoding="utf-8", newline="") as f:
        f.write("".join(patched))
    print(f"lists found: {sorted(current)}; bases: {sum(len(v) for v in by_class.values())}; chars: {nchars}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
    import toolkit
    with toolkit.logged():
        main()
