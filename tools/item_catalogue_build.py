#!/usr/bin/env python3
"""Build data/item-bases/ and data/item-mods/ from the two raw snapshots.

Usage:
  python tools/item_catalogue_build.py research/raw/<date>_repoe-poe2-items.jsonl research/raw/<date>_poe2db-modpools.jsonl
      [--weights research/raw/<later date>_poe2db-modpools.jsonl]

Inputs:
  - repoe jsonl (tools/repoe_items_capture.py): bases, mods, essences, augments from the game client
  - poe2db jsonl (tools/poe2db_modpools.py): per-class pools with spawn weights (DropChance) and the
    special pools (Bloodmark, Breach rings, Rotmother-style "soul"/"marksman"... lists)
  - --weights: a later poe2db capture whose normal lists (prefixes, suffixes and their weights) replace the first
    one's. Since 2026-12-23 poe2db no longer names the mod ids of essences and special pools, so those lists
    still come from the first capture.

Rules used (see data/item-mods/README.md):
  - A base can roll a mod when the mod's domain is the base's domain (or "desecrated") and the first
    spawn_weights entry whose tag the base has carries weight > 0 (the game's first-match rule).
  - Categories: prefix, suffix, corrupted (generation "corrupted"), corruption-upgrade (generation
    "unique" with tag upgraded_corruption_mod), desecrated-prefix/suffix (domain "desecrated"), conquerors-prefix/suffix (domain
    "conquerors": the Bloodmark mods of the Conquerors of Wraeclast league, per poe2db's naming).
  - Essence mods come from EssenceMods by item class, not from spawn weights.
  - Tier: within one pool and category, mods of the same type+groups ordered by required level;
    T1 is the highest. "ilvl" is the mod's required level (minimum item level).
  - Weights: RePoE only has 1/0 eligibility; real weights are poe2db's DropChance for the matching
    page, matched by affix name + level + family. Unmatched = null (unknown).
Bases sharing an identical mod set form one pool (one file). Stdlib only.
"""
from __future__ import annotations

import collections
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_B = ROOT / "data" / "item-bases"
OUT_M = ROOT / "data" / "item-mods"

CAT_ORDER = ["prefix", "suffix", "corrupted", "corruption-upgrade", "desecrated-prefix", "desecrated-suffix",
             "conquerors-prefix", "conquerors-suffix"]
SPECIAL_LISTS = {  # poe2db list -> label used in pool files
"breach_otherworldly": "Breach: otherworldly",
    "breach_minion": "Breach: minion", "breach_caster": "Breach: caster", "soul": "soul tag",
    "chronomancy": "chronomancy tag", "marksman": "marksman tag", "decay": "decay tag",
    "berserking": "berserking tag", "destruction": "destruction tag", "liquid": "liquid (Delirium)",
}
GROUPS = [  # family index files: (file, title, predicate on (domain, category))
    ("equipment-prefix", "Equipment prefixes", lambda d, c: d == "item" and c == "prefix"),
    ("equipment-suffix", "Equipment suffixes", lambda d, c: d == "item" and c == "suffix"),
    ("corrupted", "Corruption implicits and corruption upgrades (all bases)",
     lambda d, c: c in ("corrupted", "corruption-upgrade")),
    ("desecrated", "Desecrated (Abyss) mods (all bases)", lambda d, c: c.startswith("desecrated")),
    ("conquerors", "Conquerors mods (Bloodmark, all bases)", lambda d, c: c.startswith("conquerors")),
    ("jewel", "Jewel prefixes and suffixes", lambda d, c: d == "misc" and c in ("prefix", "suffix")),
    ("flask-charm", "Flask and charm prefixes and suffixes", lambda d, c: d == "flask"),
    ("waystone", "Waystone prefixes and suffixes", lambda d, c: d == "area"),
    ("tablet", "Tablet prefixes and suffixes", lambda d, c: d == "tablet"),
    ("relic", "Relic prefixes and suffixes", lambda d, c: d == "sanctum_relic"),
    ("prosperos-coin", "Prospero's Coin prefixes and suffixes", lambda d, c: d == "assassin_coin"),
]


def clean(text: str) -> str:
    text = re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text or "")
    return RANGE.sub(low_to_high, text)


# The client stores "14 to 22% reduced" as -22 to -14, so its text reads "(22-14)% reduced".
RANGE = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")


def low_to_high(m: re.Match) -> str:
    return m[0] if float(m[1]) <= float(m[2]) else f"({m[2]}-{m[1]})"


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def cell(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " / ")


def load(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def first_weight(mod: dict, tags: set[str]) -> int:
    for s in mod.get("spawn_weights", []):
        if s["tag"] in tags:
            return s["weight"]
    return 0


def category(mod: dict, base_domain: str, is_jewel: bool = False) -> str | None:
    d, g = mod["domain"], mod["generation_type"]
    if base_domain == "undefined":
        return None  # skill-made or placeholder bases: no random mods
    if g == "unique" and "upgraded_corruption_mod" in mod.get("implicit_tags", []) and "Jewel" in mod["id"]:
        # the jewel upgrades carry only a "default" spawn tag; poe2db lists them on jewels only
        return "corruption-upgrade" if is_jewel else None
    if d in ("desecrated", "conquerors") and g in ("prefix", "suffix"):
        return d + "-" + g
    if d != base_domain:
        return None
    if g in ("prefix", "suffix", "corrupted"):
        return g
    if g == "unique" and "upgraded_corruption_mod" in mod.get("implicit_tags", []):
        return "corruption-upgrade"
    return None


def main() -> int:
    args = [a for a in sys.argv[1:] if a not in ("--weights", "--debug")]
    if len(args) != 2 + ("--weights" in sys.argv):
        print(__doc__)
        return 2
    repoe, pdb = load(args[0]), load(args[1])
    if len(args) > 2:
        later = {r["page"]: r["lists"] for r in load(args[2]) if r.get("page")}
        for r in pdb:
            if "normal" in later.get(r.get("page"), {}):
                r["lists"]["normal"] = later[r["page"]]["normal"]
    meta = repoe[0]
    classes = {r["id"]: r for r in repoe if r["kind"] == "item_class"}
    bases = [r for r in repoe if r["kind"] == "base"]
    mods = {r["id"]: r for r in repoe if r["kind"] == "mod"}
    essences = [r for r in repoe if r["kind"] == "essence"]
    augments = [r for r in repoe if r["kind"] == "augment"]
    specials = [r for r in repoe if r["kind"] == "special"]
    pages = pdb[1:]
    cname = lambda cid: classes.get(cid, {}).get("name") or cid

    # ---- pools ---------------------------------------------------------------------------
    equip = [b for b in bases if b["item_class"] != "SoulCore"]
    by_base: dict[str, dict[str, list[str]]] = {}
    for b in equip:
        tags = set(b.get("tags", []))
        cats = collections.defaultdict(list)
        for mid, m in mods.items():
            c = category(m, b["domain"], b["item_class"] == "Jewel")
            if c and first_weight(m, tags) > 0:
                cats[c].append(mid)
        by_base[b["id"]] = {c: sorted(v) for c, v in cats.items()}
    sig = lambda bid: (next(b for b in equip if b["id"] == bid)["item_class"],
                       json.dumps(by_base[bid], sort_keys=True))
    base_by_id = {b["id"]: b for b in equip}
    groups = collections.defaultdict(list)
    for b in equip:
        groups[(b["item_class"], json.dumps(by_base[b["id"]], sort_keys=True))].append(b["id"])

    spawn_tags = {s["tag"] for m in mods.values() for s in m.get("spawn_weights", [])}
    pools = {}  # slug -> pool dict
    for (cls, _), bids in sorted(groups.items(), key=lambda kv: (cname(kv[0][0]), -len(kv[1]), kv[1][0])):
        cls_groups = [g for k, g in groups.items() if k[0] == cls]
        common = set.intersection(*(set(base_by_id[x].get("tags", [])) for g in cls_groups for x in g))
        mine = set.intersection(*(set(base_by_id[x].get("tags", [])) for x in bids))
        extra = sorted(t for t in mine - common if t in spawn_tags and not t.startswith("no_"))
        label_tags = extra or sorted(t for t in mine - common if not t.startswith("no_") and "basetype" not in t
                                     and t != "not_for_sale")
        name = slug(cname(cls))
        if len(cls_groups) > 1:
            label = "-".join(t.replace("_armour", "").replace("_implicit_skill", "") for t in label_tags)
            if cls in ("Jewel", "Relic", "TowerAugmentation") and len(bids) == 1:
                label = base_by_id[bids[0]]["name"]
            name += "-" + slug(label or "plain")
            if name in pools:
                name = slug(cname(cls)) + "-" + slug(base_by_id[sorted(bids)[0]]["name"])
        pools[name] = {"slug": name, "item_class": cls, "class_name": cname(cls), "bases": bids,
                       "tags": extra, "mods": by_base[bids[0]]}

    # ---- poe2db weights ------------------------------------------------------------------
    def page_for(pool) -> dict | None:
        cls = pool["item_class"]
        cands = [p for p in pages if (p.get("opt") or {}).get("ItemClassesCode") == cls]
        if not cands:
            return None
        if len(cands) == 1:
            return cands[0]
        b0 = base_by_id[pool["bases"][0]]
        for p in cands:  # one page per base (jewels, relics, tablets)
            if p["page"].replace("_", " ") == b0["name"]:
                return p
        tags = set(b0.get("tags", []))
        for p in cands:  # armour attribute pages
            if (p.get("opt") or {}).get("tags") in tags:
                return p
        return None

    def match(pmod: dict, cands: list[str]) -> str | None:
        if pmod.get("Code") in mods:
            return pmod["Code"]
        fam = set(pmod.get("ModFamilyList", []))
        lvl = int(pmod.get("Level") or 0)
        hits = [c for c in cands if clean(mods[c].get("name", "")) == pmod.get("Name") and
                mods[c].get("required_level") == lvl and (not fam or set(mods[c].get("groups", [])) == fam)]
        if len(hits) == 1:
            return hits[0]
        if pmod.get("Name") in mods:
            return pmod["Name"]
        norm = lambda t: re.sub(r"[\s\-]", "", clean(t))
        hits = [h for h in hits if norm(clean(mods[h].get("text", ""))) == norm(pmod.get("text", ""))] or hits
        if len(hits) == 1:
            return hits[0]
        by_text = [c for c in cands if clean(mods[c].get("name", "")) == pmod.get("Name")
                   and norm(clean(mods[c].get("text", ""))) == norm(pmod.get("text", ""))]
        return by_text[0] if len(by_text) == 1 else None

    stats = collections.Counter()
    unmatched = collections.defaultdict(list)
    ess_mod_names = collections.defaultdict(set)
    noweight = {}
    for pool in pools.values():
        page = page_for(pool)
        pool["poe2db_page"] = page["page"] if page else None
        pool["weights"], pool["special"], pool["essence"] = {}, {}, []
        if not page or not any(pool["mods"].values()):
            continue
        natural = [m for c in ("prefix", "suffix") for m in pool["mods"].get(c, [])]
        for pm in page["lists"].get("normal", []):
            mid = match(pm, natural)
            stats["normal_matched" if mid else "normal_unmatched"] += 1
            if not mid:
                unmatched[page["page"]].append(pm.get("Name", "") + " L" + str(pm.get("Level")) + " " + pm.get("text", "")[:50])
            # poe2db prints real weights as strings ("1000"); a bare int 1/0 is its placeholder for "no data"
            if mid and isinstance(pm.get("DropChance"), str) and pm["DropChance"].isdigit():
                pool["weights"][mid] = int(pm["DropChance"])
        poolset = set(natural)
        stats["natural_without_weight"] += len(poolset - set(pool["weights"]))
        if poolset - set(pool["weights"]):
            noweight[pool["slug"]] = sorted(clean(mods[x].get("text", ""))[:40] + " L" + str(mods[x].get("required_level")) for x in poolset - set(pool["weights"]))
        allmods = list(mods)
        for key in ("essence", "perfect_essence"):
            for pm in page["lists"].get(key, []):
                mid = pm.get("Code") if pm.get("Code") in mods else None
                if mid and any(s["weight"] > 0 for s in mods[mid].get("spawn_weights", [])) and not any(
                        first_weight(mods[mid], set(base_by_id[b].get("tags", []))) > 0 for b in pool["bases"]):
                    continue  # poe2db lists every attribute variant; keep the one these bases take
                txt = (clean(mods[mid].get("text", "")) if mid else "") or pm.get("text", "")
                pool["essence"].append((pm.get("Name", ""), pm.get("Level", ""), mid, txt))
                if mid:
                    ess_mod_names[mid].add(pm.get("Name", ""))
        pool["essence"].sort(key=lambda r: (r[0], r[2] or ""))
        for key, label in SPECIAL_LISTS.items():
            ids = []
            for pm in page["lists"].get(key, []):
                mid = match(pm, allmods)
                ids.append(mid or {"name": pm.get("Name"), "level": pm.get("Level"), "text": pm.get("text")})
            if ids:
                pool["special"][key] = ids

    for row in specials:  # a capture that knows its special lists itself (tools/pob_items_capture.py)
        for pool in pools.values():
            if set(row["bases"]) & set(pool["bases"]):
                have = pool["special"].setdefault(row["list"], [])
                have += [m for m in row["mods"] if m not in have]

    # ---- essences by class -----------------------------------------------------------------
    ess_by_class = collections.defaultdict(list)
    for e in essences:
        for cls in e["target_classes"]:
            ess_by_class[cls].append(e)

    def essence_mods(e: dict, bids: list[str]) -> list[str]:
        """The modifiers one essence can put on these bases: its own, or those of its several outcomes that they take."""
        def takes(mid: str) -> bool:
            limited = any(s["weight"] > 0 for s in mods[mid].get("spawn_weights", []))
            return not limited or any(first_weight(mods[mid], set(base_by_id[b].get("tags", []))) > 0 for b in bids)
        return [e["mod"]] if e["mod"] else [m for m in e["outcome_mods"] if m in mods and takes(m)]

    def best_first(mid: str) -> tuple[float, float]:
        """By item level. Coins are the only items whose tiers share one: there the bigger numbers come first."""
        m = mods[mid]
        return -m.get("required_level", 0), -sum(abs(s["max"]) for s in m["stats"]) if m["domain"] == "assassin_coin" else 0

    # ---- tiers ---------------------------------------------------------------------------
    def tiered(mids: list[str]) -> list[tuple[str, int, int]]:
        fam = collections.defaultdict(list)
        for mid in mids:
            m = mods[mid]
            fam[(m.get("type", ""), tuple(m.get("groups", [])))].append(mid)
        rows = []
        for key in sorted(fam, key=lambda k: clean(mods[fam[k][0]].get("text", "")).lower()):
            ms = sorted(fam[key], key=best_first)
            rows += [(mid, i + 1, len(ms)) for i, mid in enumerate(ms)]
        return rows

    # ---- write item-mods -----------------------------------------------------------------
    for d in (OUT_M / "pools", OUT_M / "families", OUT_B / "by-class"):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)

    mod_pools = collections.defaultdict(set)
    mod_tiers = collections.defaultdict(dict)
    for p in pools.values():
        for c, mids in p["mods"].items():
            for mid, t, n in tiered(mids):
                mod_pools[mid].add(p["slug"])
                mod_tiers[mid][p["slug"]] = t

    def mod_line(mid, t, n, weight=None) -> str:
        m = mods[mid]
        w = "" if weight is None else weight
        return (f"| {cell(m.get('type', ''))} | T{t}/{n} | {m.get('required_level', '')} | {cell(clean(m.get('name', '')))} "
                f"| {cell(clean(m.get('text', '')))} | {w} | `{mid}` |")

    head = "| Family | Tier | ilvl | Affix | Text | Weight | Mod id |\n|---|---|---|---|---|---|---|"
    pool_rows = []
    for p in pools.values():
        bnames = sorted({base_by_id[b]["name"] for b in p["bases"]})
        lines = [f"# {p['class_name']}" + (f" ({', '.join(p['tags'])})" if p["tags"] else ""), "",
                 f"Mod pool `{p['slug']}`, game {meta['game_version']} (client {meta['client_version']}). "
                 f"{len(p['bases'])} bases: {', '.join(bnames)}.", "",
                 "Tier T1 is the best. ilvl is the minimum item level. Weight is poe2db's spawn weight "
                 f"(page `{p['poe2db_page']}`); blank means unknown. Text ranges are (min-max).", ""]
        for c in CAT_ORDER:
            mids = p["mods"].get(c, [])
            if not mids:
                continue
            lines += [f"## {c} ({len(mids)})", "", head]
            lines += [mod_line(mid, t, n, p["weights"].get(mid)) for mid, t, n in tiered(mids)]
            lines.append("")
        ess = ess_by_class.get(p["item_class"], []) if any(p["mods"].values()) else []
        if p["essence"]:
            lines += [f"## essence ({len(p['essence'])})", "",
                      f"From poe2db page `{p['poe2db_page']}` (lists `essence` and `perfect_essence`): the mod each essence "
                      "puts on this pool's bases.", "", "| Essence | ilvl | Mod | Text |", "|---|---|---|---|"]
            for name, lvl, mid, txt in p["essence"]:
                lines.append(f"| {cell(name)} | {lvl} | `{mid or ''}` | {cell(txt)} |")
            lines.append("")
        elif ess:
            lines += [f"## essence ({len(ess)})", "", "From the client EssenceMods table for this item class "
                      "(no poe2db page for this pool).", "", "| Essence | Target | Mod | Text |", "|---|---|---|---|"]
            for e in sorted(ess, key=lambda e: e["essence"]):
                for mid in essence_mods(e, p["bases"]) or [e["mod"]]:
                    txt = clean(mods.get(mid, {}).get("text", "") if mid != e["mod"] else e["text"] or mods.get(mid, {}).get("text", ""))
                    lines.append(f"| {cell(e['essence'])} | {cell(clean(e['target_text']))} | `{mid}` | {cell(txt)} |")
            lines.append("")
        for key, ids in p["special"].items():
            lines += [f"## special: {SPECIAL_LISTS[key]} ({len(ids)})", "",
                      "Only when something adds this tag or the league mechanic applies (poe2db list `" + key + "`).", "",
                      head]
            for x in ids:
                if isinstance(x, str):
                    lines.append(mod_line(x, 1, 1))
                else:
                    lines.append(f"| | | {x['level']} | {cell(x['name'])} | {cell(x['text'])} | | (poe2db only) |")
            lines.append("")
        if p["item_class"] in {c for a in augments for c in a.get("categories", {})} or True:
            lines += ["Runes, soul cores and other socketables for this class: [../socketables.md](../socketables.md) "
                      f"(grep `{p['class_name']}`).", ""]
        (OUT_M / "pools" / f"{p['slug']}.md").write_text("\n".join(lines), encoding="utf-8")
        counts = {c: len(p["mods"].get(c, [])) for c in CAT_ORDER}
        pool_rows.append((p, counts, len(p["essence"]) or len(ess)))

    idx = ["# Mod pools", "", "One file per set of bases that roll exactly the same mods. Find a base's pool in "
           "[../../item-bases/names.md](../../item-bases/names.md).", "",
           "| Pool | Class | Tags | Bases | Prefix | Suffix | Corrupted | Upgrade | Desecrated | Conquerors | Essence | poe2db page | Weights known |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for p, c, ne in sorted(pool_rows, key=lambda r: r[0]["slug"]):
        idx.append(f"| [{p['slug']}]({p['slug']}.md) | {p['class_name']} | {', '.join(p['tags'])} | {len(p['bases'])} | "
                   f"{c['prefix']} | {c['suffix']} | {c['corrupted']} | {c['corruption-upgrade']} | "
                   f"{c['desecrated-prefix'] + c['desecrated-suffix']} | {c['conquerors-prefix'] + c['conquerors-suffix']} | {ne} | {p['poe2db_page'] or 'none'} | {len(p['weights'])}/{c['prefix'] + c['suffix']} |")
    (OUT_M / "pools" / "INDEX.md").write_text("\n".join(idx) + "\n", encoding="utf-8")

    # families: "which bases can roll mod Y"
    class_pools = collections.defaultdict(set)
    for p in pools.values():
        class_pools[p["class_name"]].add(p["slug"])

    def where(slugs: set[str]) -> str:
        parts = []
        for cls in sorted(class_pools):
            mine = slugs & class_pools[cls]
            if not mine:
                continue
            if mine == class_pools[cls]:
                parts.append(cls)
            else:
                parts.append(f"{cls} [" + ", ".join(sorted(pools[s]["slug"][len(slug(cls)) + 1:] or s for s in mine)) + "]")
        return "; ".join(parts)

    fam_files = []
    for fname, title, pred in GROUPS:
        fam = collections.defaultdict(list)
        for mid, slugs in mod_pools.items():
            m = mods[mid]
            dom = base_by_id[pools[next(iter(slugs))]["bases"][0]]["domain"]
            cat = next(c for c, v in pools[next(iter(slugs))]["mods"].items() if mid in v)
            if pred(m["domain"] if m["domain"] not in ("desecrated", "conquerors") else dom, cat):
                fam[(cat, m.get("type", ""), tuple(m.get("groups", [])))].append(mid)
        rows = []
        for (cat, typ, grp), mids in fam.items():
            ms = sorted(mids, key=best_first)
            slugs = set().union(*(mod_pools[x] for x in ms))
            lv = [mods[x].get("required_level", 0) for x in ms]
            rows.append((clean(mods[ms[0]].get("text", "")), cat, typ, len(ms), min(lv), max(lv), where(slugs), ms[0]))
        rows.sort(key=lambda r: (r[0].lower(), r[1]))
        lines = [f"# {title}", "", f"Game {meta['game_version']}. One row per mod family. Text is the top tier. "
                 "Where lists classes (all their pools) or a class with the pool tags in brackets. "
                 "Grep the text, then open the pool in [../pools/INDEX.md](../pools/INDEX.md).", "",
                 "| Text (top tier) | Kind | Family | Tiers | ilvl | Where | Top mod id |", "|---|---|---|---|---|---|---|"]
        lines += [f"| {cell(r[0])} | {r[1]} | {cell(r[2])} | {r[3]} | {r[4]}-{r[5]} | {cell(r[6])} | `{r[7]}` |" for r in rows]
        (OUT_M / "families" / f"{fname}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        fam_files.append((fname, title, len(rows)))
    fi = ["# Mod families", "", "Which bases can roll a mod: grep the text in one file below.", "",
          "| File | Families | Holds |", "|---|---|---|"]
    fi += [f"| [{f}.md]({f}.md) | {n} | {t} |" for f, t, n in fam_files]
    (OUT_M / "families" / "INDEX.md").write_text("\n".join(fi) + "\n", encoding="utf-8")

    # essences
    el = ["# Essences", "", f"Game {meta['game_version']}. Every EssenceMods row: what each essence adds to each target.", "",
          "| Essence | Tier | Target | Classes | Mod | Text |", "|---|---|---|---|---|---|"]
    for e in sorted(essences, key=lambda e: (e["essence"], e["target_category"])):
        m = mods.get(e["mod"], {})
        txt = clean(e["text"] or m.get("text", ""))
        if e["outcome_mods"]:
            txt += " (one of: " + "; ".join(clean(mods.get(o, {}).get("text", o)) for o in e["outcome_mods"]) + ")"
        el.append(f"| {cell(e['essence'])} | {e['tier']} | {cell(clean(e['target_text']))} | "
                  f"{cell(', '.join(cname(c) for c in e['target_classes']))} | `{e['mod']}` | {cell(txt)} |")
    (OUT_M / "essences.md").write_text("\n".join(el) + "\n", encoding="utf-8")

    # socketables
    sl = ["# Socketables (runes, soul cores, idols, ...)", "",
          f"Game {meta['game_version']}. What each socketable grants by target. Bonded text is the extra effect "
          "poe2db lists as \"bonded\". Grep a class name (e.g. `Body Armours`) or a socketable name.", "",
          "| Socketable | Type | Level | Limit | Target | Grants | Bonded |", "|---|---|---|---|---|---|---|"]
    for a in sorted(augments, key=lambda a: (clean(a.get("type_name", "")), a.get("required_level", 0), a["name"])):
        for cat, c in sorted(a.get("categories", {}).items()):
            tgt = c.get("target", [])
            tgt = [tgt] if isinstance(tgt, str) else tgt
            sl.append(f"| {cell(a['name'])} | {cell(clean(a.get('type_name', '')))} | {a.get('required_level', '')} | "
                      f"{cell(clean(a.get('limit', '')))} | {cell(', '.join(tgt) or cat)} | "
                      f"{cell(clean(' / '.join(c.get('stat_text', []))))} | {cell(clean(' / '.join(c.get('bonded_stat_text', []))))} |")
    (OUT_M / "socketables.md").write_text("\n".join(sl) + "\n", encoding="utf-8")

    # mods.jsonl
    used = set(mod_pools) | {m for e in essences for m in (e["mod"], *e["outcome_mods"]) if m in mods} | set(ess_mod_names) | \
        {x for p in pools.values() for ids in p["special"].values() for x in ids if isinstance(x, str) and x in mods}
    with (OUT_M / "mods.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for mid in sorted(used):
            m = mods[mid]
            fh.write(json.dumps({
                "id": mid, "affix": clean(m.get("name", "")), "domain": m["domain"], "generation_type": m["generation_type"],
                "family": m.get("type", ""), "groups": m.get("groups", []), "ilvl": m.get("required_level"),
                "text": clean(m.get("text", "")), "stats": m.get("stats", []), "mod_tags": m.get("implicit_tags", []),
                "spawn_tags": [s["tag"] for s in m.get("spawn_weights", []) if s["weight"] > 0],
                "pools": sorted(mod_pools.get(mid, [])), "tier_in_pool": mod_tiers.get(mid, {}),
                "weight_in_pool": {s: pools[s]["weights"][mid] for s in sorted(mod_pools.get(mid, [])) if mid in pools[s]["weights"]},
                "essences": sorted({e["essence"] for e in essences if mid in (e["mod"], *e["outcome_mods"])} | ess_mod_names.get(mid, set())),
            }, ensure_ascii=False) + "\n")

    # ---- write item-bases ----------------------------------------------------------------
    pool_of = {b: p["slug"] for p in pools.values() for b in p["bases"]}
    names = collections.Counter(b["name"] for b in equip)

    def props(b) -> str:
        pr = b.get("properties", {})
        out = []
        for k, lab in (("armour", "AR"), ("evasion", "EV"), ("energy_shield", "ES"), ("ward", "Ward")):
            v = pr.get(k)
            if isinstance(v, dict):
                out.append(f"{lab} {v['min']}" + (f"-{v['max']}" if v["max"] != v["min"] else ""))
        if "physical_damage_min" in pr:
            out.append(f"Phys {pr['physical_damage_min']}-{pr['physical_damage_max']}")
        if "attack_time" in pr:
            out.append(f"APS {1000 / pr['attack_time']:.2f}")
        if "critical_strike_chance" in pr:
            out.append(f"Crit {pr['critical_strike_chance'] / 100:g}%")
        if "range" in pr:
            out.append(f"Range {pr['range']}")
        if "block" in pr:
            out.append(f"Block {pr['block']}%")
        if "movement_speed" in pr and pr["movement_speed"]:
            out.append(f"Move {pr['movement_speed'] / 100:g}%")
        for k, lab in (("life_per_use", "Life"), ("mana_per_use", "Mana"), ("charges_max", "Charges"),
                       ("charges_per_use", "Per use"), ("duration", "Duration")):
            if k in pr:
                out.append(f"{lab} {pr[k]}")
        return ", ".join(out)

    def reqs(b) -> str:
        r = b.get("requirements") or {}
        parts = [f"L{r.get('level', b.get('drop_level', ''))}"]
        parts += [f"{v} {k[:3].capitalize()}" for k, v in r.items() if k != "level" and v]
        return " ".join(parts)

    def implicit_text(b) -> str:
        return " / ".join(clean(mods.get(i, {}).get("text", i)) for i in b.get("implicits") or [])

    with (OUT_B / "bases.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for b in sorted(bases, key=lambda b: (cname(b["item_class"]), b.get("drop_level", 0), b["name"])):
            fh.write(json.dumps({
                "id": b["id"], "name": b["name"], "item_class": b["item_class"], "class_name": cname(b["item_class"]),
                "domain": b["domain"], "release_state": b["release_state"], "drop_level": b.get("drop_level"),
                "requirements": b.get("requirements", {}), "properties": b.get("properties", {}),
                "implicits": [{"id": i, "text": clean(mods.get(i, {}).get("text", ""))} for i in b.get("implicits") or []],
                "tags": b.get("tags", []), "size": [b.get("inventory_width"), b.get("inventory_height")],
                "grants": b.get("skills_granted") or b.get("grants_buff"), "mod_pool": pool_of.get(b["id"]),
                "duplicate_name": names[b["name"]] > 1, **({"made_from": b.get("made_from", [])} if b["release_state"] == "unique_only" else {}),
            }, ensure_ascii=False) + "\n")

    nl = ["# Item bases by name", "", f"Game {meta['game_version']}. Grep the name; the pool file lists every mod the base can roll. "
          "`*` = more than one base has this name (see the class file for ids).", "",
          "| Base | Class | Req | Pool |", "|---|---|---|---|"]
    for b in sorted(equip, key=lambda b: (b["name"], b["id"])):
        star = "*" if names[b["name"]] > 1 else ""
        nl.append(f"| {cell(b['name'])}{star} | {cname(b['item_class'])} | {reqs(b)} | "
                  f"[{pool_of[b['id']]}](../item-mods/pools/{pool_of[b['id']]}.md) |")
    (OUT_B / "names.md").write_text("\n".join(nl) + "\n", encoding="utf-8")

    by_cls = collections.defaultdict(list)
    for b in bases:
        by_cls[b["item_class"]].append(b)
    ci = ["# Item bases by class", "", "| File | Class | Bases | Pools |", "|---|---|---|---|"]
    for cls in sorted(by_cls, key=cname):
        bl = sorted(by_cls[cls], key=lambda b: (b.get("drop_level", 0), b["name"]))
        fn = slug(cname(cls))
        lines = [f"# {cname(cls)}", "", f"Game {meta['game_version']} (client {meta['client_version']}). {len(bl)} bases. "
                 "Req is level and attributes. Pool links to the mods the base can roll.", ""]
        if cls == "SoulCore":
            lines += ["Socketables: effects per slot are in [../../item-mods/socketables.md](../../item-mods/socketables.md).", "",
                      "| Name | Req | Id |", "|---|---|---|"]
            lines += [f"| {cell(b['name'])} | {reqs(b)} | `{b['id'].split('/')[-1]}` |" for b in bl]
        else:
            lines += ["| Name | Req | Base stats | Implicit | Tags | Pool | Id |", "|---|---|---|---|---|---|---|"]
            for b in bl:
                tags = ", ".join(t for t in b.get("tags", []) if t != "default")
                st = "" if b["release_state"] == "released" else f" ({b['release_state']}{': ' + ', '.join(b['made_from']) if b.get('made_from') else ''})"
                lines.append(f"| {cell(b['name'])}{st} | {reqs(b)} | {cell(props(b))} | {cell(implicit_text(b))} | {cell(tags)} | "
                             f"[{pool_of[b['id']]}](../../item-mods/pools/{pool_of[b['id']]}.md) | `{b['id'].split('/')[-1]}` |")
        (OUT_B / "by-class" / f"{fn}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        npools = len({pool_of.get(b["id"]) for b in bl} - {None})
        ci.append(f"| [{fn}.md]({fn}.md) | {cname(cls)} | {len(bl)} | {npools} |")
    (OUT_B / "by-class" / "INDEX.md").write_text("\n".join(ci) + "\n", encoding="utf-8")

    captures = [Path(a) for a in args]
    exports = [f"{s['name']}@{s['commit'][:12]}" for s in meta["sources"]]
    datasets.stamp("item-bases", captures + exports)
    datasets.stamp("item-mods", captures + exports)

    if "--debug" in sys.argv:
        for k, v in noweight.items():
            print("NOWEIGHT", k, len(v), v[:8], file=sys.stderr)
        for k, v in unmatched.items():
            print(k, len(v), v[:6], file=sys.stderr)
    print(json.dumps({"bases": len(bases), "equip_bases": len(equip), "pools": len(pools), "mods_written": len(used),
                      "essence_rows": len(essences), "socketables": len(augments), **stats}))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
