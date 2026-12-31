#!/usr/bin/env python3
"""Fetch the pinned RePoE PoE2 export and dat-export tables, and capture the
item-base and item-mod records as a raw jsonl snapshot.

Usage:
  python tools/repoe_items_capture.py            fetch the pins in vendor/repoe-poe2.lock, write the raw jsonl
  python tools/repoe_items_capture.py --no-fetch reuse vendor/repoe-poe2/ and vendor/dat-export/ as they are
  python tools/repoe_items_capture.py --out <file>   write that file instead (tools/get.py builds the tables from a temporary one)

Writes research/raw/<pinned date>_repoe-poe2-items.jsonl. The file is machine-made;
its raw entry (.md beside it) carries the id. A landed snapshot is never overwritten:
a second one with the same pinned date gets "-2" at the end of its name.

Lines (one JSON object each, "kind" first):
  _meta       sources, commits, sha256 of every source file, counts
  item_class  id, name, category (RePoE item_classes.json)
  base        one base item (kept classes only, see KEEP_CLASSES), fields as RePoE has them, nulls dropped. A rune-made base that
              the Verisium Anvil only makes from named uniques is "unique_only", with those uniques in "made_from": the client
              calls it released, but no rare can have it
  mod         one mod that can matter for those bases: its domain is a kept base domain, "desecrated" or "conquerors"
              and it has any positive spawn weight, or a base lists it as implicit, or an essence grants it
  essence     one EssenceMods row resolved to names (essence, target category, item classes, mod id)
  augment     one RePoE augments.json entry (runes, soul cores, idols...) with the socketable's name
Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "vendor" / "repoe-poe2.lock"

# Item classes (RePoE ids) that make up the base catalogue. Currency, gems, quest
# items, fragments, microtransactions and hidden items are left out on purpose.
KEEP_CLASSES = {
    "Amulet", "Ring", "Belt", "Helmet", "Body Armour", "Gloves", "Boots",
    "TowerShield", "Buckler", "Targe", "CrestShield", "Focus", "Quiver",
    "One Hand Sword", "Two Hand Sword", "One Hand Axe", "Two Hand Axe", "One Hand Mace", "Two Hand Mace",
    "Dagger", "Claw", "Spear", "Flail", "Wand", "Staff", "Warstaff", "Sceptre", "Bow", "Crossbow",
    "Talisman", "TrapTool", "FishingRod",
    "LifeFlask", "ManaFlask", "UtilityFlask", "Jewel", "AbyssJewel",
    "Map", "TowerAugmentation", "Relic", "SoulCore", "AssassinCoin",
}
KEEP_STATES = {"released", "unique_only"}
# Spawn tags no base carries; something added in 1.0 grants them (poe2db shows them as separate pools).
SPECIAL_TAGS = {"soul", "chronomancy", "marksman", "decay", "berserking", "destruction"}


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, text=True, capture_output=True).stdout.strip()


def fetch(src: dict) -> Path:
    """The source's folder in vendor/, holding every file of the lock at the pinned commit. Nothing is fetched twice."""
    dest = ROOT / "vendor" / src["name"]
    marker = dest / ".git" / "poe2-fetched"  # written last, so a broken download is never taken for a whole one
    want = json.dumps([src["commit"], *src["paths"]])
    if marker.exists() and marker.read_text(encoding="utf-8") == want and all((dest / p).exists() for p in src["paths"]):
        return dest
    if not (dest / ".git").exists():
        dest.mkdir(parents=True, exist_ok=True)
        git(dest, "init", "-q")
        git(dest, "remote", "add", "origin", src["repo"])
    git(dest, "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", src["commit"])
    # A whole checkout limited to these files fetches them all at once. Naming them in the checkout instead gets them one by
    # one, which is slower and fails on Windows ("unable to read sha1 file").
    git(dest, "sparse-checkout", "set", "--no-cone", *(f"/{p}" for p in src["paths"]))
    git(dest, "-c", "core.autocrlf=false", "checkout", "-q", "--force", "--detach", "FETCH_HEAD")
    marker.write_text(want, encoding="utf-8")
    return dest


def source(name: str) -> Path:
    """One source of the lock, fetched when it isn't here yet."""
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    return fetch(next(s for s in lock["sources"] if s["name"] == name))


def export() -> Path:
    """The folder of the client's own tables, fetched at the pinned commit."""
    return source("dat-export").joinpath("current", "poe2", "heuristics", "csv")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drop_nulls(obj):
    if isinstance(obj, dict):
        return {k: drop_nulls(v) for k, v in obj.items() if v is not None and v != [] and v != {}}
    if isinstance(obj, list):
        return [drop_nulls(v) for v in obj]
    return obj


def read_csv(path: Path) -> list[dict]:
    csv.field_size_limit(10**9)
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def int_list(text: str) -> list[int]:
    text = text.strip().strip("[]")
    return [int(x) for x in text.split(",") if x.strip()] if text else []


def unique_only_bases(crafts: list[dict], bases: list[dict], words: list[dict]) -> dict[str, list[str]]:
    """{base id: the uniques it is made from} of every rune-made base that no rare can have.

    One row of Expedition2VerisiumCrafts is one recipe of the Verisium Anvil: a base, the unique it must be, the new base.
    A recipe for any item names the unique "Void", the table's word for none. An empty list: no recipe makes the base at all, and
    no rare on one was seen on the ladder (R-0713). An ascendancy passive's own base (Fists of Stone) needs no recipe.
    """
    makers: dict[str, set[str]] = {}
    for r in crafts:
        makers.setdefault(bases[int(r["NewBaseType"])]["Id"], set()).add(words[int(r["UniqueName"])]["Text"])
    rune_made = {b["Id"] for b in bases if "Verisium" in (i := b["Id"].rsplit("/", 1)[-1]) and "Ascendancy" not in i}
    return {i: sorted(makers.get(i, ())) for i in sorted(rune_made) if "Void" not in makers.get(i, ())}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    srcs = {s["name"]: s for s in lock["sources"]}
    dirs = {}
    for name, src in srcs.items():
        dirs[name] = fetch(src) if not a.no_fetch else ROOT / "vendor" / name
    rp, de = dirs["repoe-poe2"], dirs["dat-export"] / "current" / "poe2" / "heuristics" / "csv"

    load = lambda rel: json.loads((rp / rel).read_text(encoding="utf-8"))
    bases = load("data/base_items.json")
    mods = load("data/mods.json")
    classes = load("data/item_classes.json")
    augments = load("data/augments.json")

    kept = {k: v for k, v in bases.items() if v["item_class"] in KEEP_CLASSES and v["release_state"] in KEEP_STATES}
    only = unique_only_bases(read_csv(de / "Expedition2VerisiumCrafts.csv"), read_csv(de / "BaseItemTypes.csv"), read_csv(de / "Words.csv"))
    for i in only.keys() & kept.keys():
        kept[i] = {**kept[i], "release_state": "unique_only", "made_from": only[i]}
    base_domains = {v["domain"] for v in kept.values()}
    implicit_ids = {i for v in kept.values() for i in v.get("implicits") or []}

    # Essences: EssenceMods rows -> names. Row numbers index Essences, BaseItemTypes, Mods, ItemClasses.
    mod_rows = [r["Id"] for r in read_csv(de / "Mods.csv")]
    bit_rows = read_csv(de / "BaseItemTypes.csv")
    ess_rows = read_csv(de / "Essences.csv")
    cat_rows = read_csv(de / "EssenceTargetItemCategories.csv")
    cls_rows = read_csv(de / "ItemClasses.csv")
    if len(mod_rows) != len(mods):
        print(f"warning: dat-export Mods.csv has {len(mod_rows)} rows, RePoE mods.json {len(mods)}", file=sys.stderr)
    essences = []
    for r in read_csv(de / "EssenceMods.csv"):
        e = ess_rows[int(r["Essence"])]
        b = bit_rows[int(e["BaseItemType"])]
        cat = cat_rows[int(r["TargetItemCategory"])]
        mod_id = mod_rows[int(r["Mod"])] if r["Mod"] else ""
        disp = mod_rows[int(r["DisplayMod"])] if r["DisplayMod"] else ""
        outcome = [mod_rows[i] for i in int_list(r["OutcomeMods"])]
        essences.append({
            "kind": "essence", "essence": b["Name"], "essence_base_id": b["Id"], "tier": int(e["Tier"] or 0),
            "target_category": cat["Id"], "target_text": cat["Text"],
            "target_classes": [cls_rows[i]["Id"] for i in int_list(cat["ItemClasses"])],
            "mod": mod_id, "display_mod": disp, "text": r["Text"],
            "outcome_mods": outcome, "outcome_weights": int_list(r["OutcomeModWeights"]),
        })
    essence_ids = {e["mod"] for e in essences} | {e["display_mod"] for e in essences} | \
        {m for e in essences for m in e["outcome_mods"]}
    essence_ids.discard("")

    def wanted(mid: str, m: dict) -> bool:
        if mid in implicit_ids or mid in essence_ids:
            return True
        if m["domain"] not in base_domains and m["domain"] not in ("desecrated", "conquerors"):
            return False
        if any(s["tag"] in SPECIAL_TAGS for s in m["spawn_weights"]):
            return True  # poe2db lists these 1.0 tag-gated pools even where the client weight is 0
        # any positive spawn weight: also keeps mods gated by tags no base carries (soul, marksman,
        # conquerors_*...) that league mechanics or currencies add
        return any(s["weight"] > 0 for s in m["spawn_weights"])

    kept_mods = {k: v for k, v in mods.items() if wanted(k, v)}

    # Raw captures never change, so a second capture on the same day gets the next free name.
    raw = ROOT / "research" / "raw"
    out = a.out or next(p for n in range(1, 100) if not (p := raw / f"{lock['pinned']}_repoe-poe2-items{f'-{n}' if n > 1 else ''}.jsonl").exists())
    files = {f"repoe-poe2/{p}": sha(rp / p) for p in srcs["repoe-poe2"]["paths"]}
    files.update({f"dat-export/{p}": sha(dirs["dat-export"] / p) for p in srcs["dat-export"]["paths"]})
    meta = {
        "kind": "_meta", "pinned": lock["pinned"], "game_version": lock["game_version"],
        "client_version": (rp / "version.txt").read_text(encoding="utf-8").strip(),
        "sources": [{k: s[k] for k in ("name", "repo", "commit", "committed")} for s in lock["sources"]],
        "sha256": files, "kept_classes": sorted(KEEP_CLASSES), "kept_release_states": sorted(KEEP_STATES),
        "counts": {"bases": len(kept), "mods": len(kept_mods), "essence_rows": len(essences),
                   "augments": len(augments), "item_classes": len(classes)},
    }
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        w = lambda obj: fh.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
        w(meta)
        for cid, c in sorted(classes.items()):
            w({"kind": "item_class", "id": cid, **drop_nulls(c)})
        for bid in sorted(kept):
            w({"kind": "base", "id": bid, **drop_nulls(kept[bid])})
        for mid in sorted(kept_mods):
            w({"kind": "mod", "id": mid, **drop_nulls(kept_mods[mid])})
        for e in essences:
            w(e)
        for aid in sorted(augments):
            a = augments[aid]
            w({"kind": "augment", "id": aid, "name": bases.get(aid, {}).get("name", ""), **drop_nulls(a)})
    print(f"wrote {out}: {meta['counts']}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
