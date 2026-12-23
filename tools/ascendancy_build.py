"""Build data/ascendancies/ from the pinned PoB 1.0 passive tree.

Usage: python tools/ascendancy_build.py   (needs python tools/pob_sync.py first)

One page per ascendancy listing every notable (and its choice options) with
full stat text, plus an INDEX. Small +stat nodes are counted, not listed.
Abyssal Lich has no nodes of its own in the tree: it is the Lich tree with
some nodes switched, so its page is built from the switch options.
Stdlib only; reuses tools/tree_diff.py's loader.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import tree_diff  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "ascendancies"


# Text the pinned tree lacks, with where it came from. Printed as a labelled
# line, so a rebuild never drops it silently. Remove a line once PoB has it.
KEPT = {
    ("Infiltrator", "Maligaro's Perfection"): "Grants Item: Maligaro's Perfection (from PoB {old}; missing in the pinned tree)",
    ("Abyssal Lich", "Steward of Kulemak"): "Grants Skill: Abyssal Apparition (from PoB {old}; missing in the pinned tree)",
    ("Spirit Walker", "The Mhacha's Gift"): "Source conflict: PoB {old} said up to 3 Owl Feathers. poe2db (2026-12-22) shows 2 in its node entry and 3 in older text on the same page.",
}


def split_switched(nodes: dict) -> dict[str, list[dict]]:
    """Nodes per ascendancy. A node with an option named after another
    ascendancy (Lich -> Abyssal Lich) is listed for both, each with its own
    text; an option that names nothing means the node is shared unchanged."""
    by_asc: dict[str, list[dict]] = defaultdict(list)
    for n in nodes.values():
        if not isinstance(n, dict) or not n.get("ascendancyName"):
            continue
        opts = n.get("options") or {}
        switched = {k: o for k, o in opts.items() if isinstance(o, dict) and o.get("ascendancyName") == k}
        base = {**n, "options": {k: o for k, o in opts.items() if k not in switched}}
        by_asc[n["ascendancyName"]].append(base)
        for asc, o in switched.items():
            changed = bool(o.get("name"))
            by_asc[asc].append({**base, "ascendancyName": asc, "_shared": not changed,
                                "_replaces": n.get("name") if changed and o["name"] != n.get("name") else None,
                                "name": o.get("name") or n.get("name"),
                                "stats": o.get("stats") if changed else n.get("stats")})
    return by_asc


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def main() -> None:
    nodes = tree_diff.load("1_0")
    lock = json.loads((ROOT / "vendor" / "pob-poe2.lock").read_text())
    old = json.loads((ROOT / "vendor" / "pob-poe2-old.lock").read_text())["pob_version"]
    by_asc = split_switched(nodes)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    total = 0
    for asc in sorted(by_asc):
        ns = by_asc[asc]
        notables = sorted((n for n in ns if n.get("isNotable") or n.get("isKeystone")), key=lambda n: n.get("name") or "")
        choices = sorted((n for n in ns if n.get("isMultipleChoiceOption") and n not in notables), key=lambda n: n.get("name") or "")
        smalls = [n for n in ns if not (n.get("isNotable") or n.get("isKeystone") or n.get("isAscendancyStart") or n in choices)]
        total += len(notables)
        lines = ["---", f"id: D-ascendancies/{slug(asc)}", f"title: {asc} ascendancy notables, 1.0.0",
                 f"summary: Every {asc} notable with full text ({len(notables)} notables), from PoB tree 1_0.",
                 "game_version: 1.0.0", f"source: pob:{lock['commit'][:12]}:src/TreeData/1_0/tree.lua", "---", "",
                 f"# {asc}", "",
                 f"{len(notables)} notables; {len(smalls)} small nodes (+stat travel nodes, not listed).", ""]
        for n in notables:
            lines.append(f"## {n.get('name')}")
            lines.append("")
            if n.get("_replaces"):
                lines.append(f"- Replaces {n['_replaces']} on the Lich tree.")
            elif n.get("_shared"):
                lines.append("- Shared with Lich, unchanged.")
            for s in tree_diff.stats(n):
                lines.append(f"- {s}")
            for _, o in sorted((n.get("options") or {}).items()):
                if not isinstance(o, dict) or not o.get("name"):
                    continue
                st = "; ".join(tree_diff.stats(o))
                extra = " (unlocked by another node)" if o.get("unlockedBy") else ""
                kept = KEPT.get((asc, o["name"]), "").format(old=old)
                lines.append(f"- Option **{o['name']}**{extra}: {'; '.join(x for x in (st, kept) if x)}")
            if (asc, n.get("name")) in KEPT:
                lines.append(f"- {KEPT[(asc, n['name'])].format(old=old)}")
            lines.append("")
        if choices:
            lines += ["## Choice nodes", ""]
            lines += [f"- **{n.get('name')}**: {'; '.join(tree_diff.stats(n))}" for n in choices]
            lines.append("")
        (OUT / f"{slug(asc)}.md").write_text("\n".join(lines), encoding="utf-8")
        names = ", ".join(n.get("name") for n in notables)
        rows.append(f"| {asc} | [{slug(asc)}.md]({slug(asc)}.md) | {len(notables)} | {names} |")
    readme = ["---", "id: D-ascendancies", "title: Ascendancy notables, 1.0.0",
              f"summary: Full text of every 1.0 ascendancy notable and choice option, one page per ascendancy ({len(by_asc)}).",
              "game_version: 1.0.0", f"rows: {total}",
              f"source: tools/ascendancy_build.py on PoB {lock['pob_version']} ({lock['commit'][:12]}), src/TreeData/1_0/tree.lua",
              f"updated: {lock['pinned']}", "---", "",
              "Node text is from the pinned PoB's 1.0 tree. Grep a page for `## <Notable>`. Abyssal Lich is the Lich tree with switched nodes; its page says which.", "",
              "| Ascendancy | File | Notables | Notable names |", "|---|---|---|---|"] + rows + [
              "", "Rebuild: `python tools/pob_sync.py && python tools/ascendancy_build.py`."]
    (OUT / "README.md").write_text("\n".join(readme) + "\n", encoding="utf-8")
    datasets.stamp(OUT, [datasets.pin("pob-poe2")])
    print(f"{len(by_asc)} ascendancies, {total} notables")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
