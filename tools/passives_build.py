#!/usr/bin/env python3
"""Build data/passives-1_0: the full text of every main-tree passive, and the emotions that anoint it, from the pinned Path of Building.

  python tools/passives_build.py

One row per different passive: small ones with the same name and text share a row, with all their ids. Ascendancy passives are in
data/ascendancies. nodes.tsv has every node of the tree with its name and kind, the attribute nodes, sockets and ascendancies too. Needs `python tools/pob_sync.py`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import client_tables  # noqa: E402
import datasets  # noqa: E402
import tree_diff  # noqa: E402

OUT = datasets.DATA / "passives-1_0"
KINDS = ("keystone", "notable", "jewel socket", "small", "quest reward")   # of the sockets only the one that says something: Zarokh's Gift


def rows(nodes: dict) -> list[dict]:
    out: dict[tuple, dict] = {}
    for i, n in sorted(nodes.items()):
        kind = tree_diff.kind(n)
        if n.get("ascendancyName") or n.get("isOnlyImage") or kind not in KINDS or not (lines := tree_diff.text(n)):
            continue
        anoint = [v for _, v in sorted((n.get("recipe") or {}).items())]
        lock = n.get("unlockConstraint") or {}
        needs = ", ".join([*([lock["ascendancy"]] if lock.get("ascendancy") else []), *(nodes[x]["name"] for _, x in sorted((lock.get("nodes") or {}).items()) if x in nodes)])
        row = out.setdefault((n["name"], kind, lines, tuple(anoint), needs), {
            "name": n["name"], "kind": kind, "ids": [], "stats": lines.split(" | "),
            **({"anoint": anoint} if anoint else {}), **({"needs": needs} if needs else {})})
        row["ids"].append(i)
    return sorted(out.values(), key=lambda r: (KINDS.index(r["kind"]), r["name"], r["ids"]))


def nodes(tree: dict) -> list[list]:
    """[node, name, kind, ascendancy] of every place on the tree, also those that say nothing: sockets, starts, a mastery's picture."""
    return [[i, n.get("name") or "", "picture" if n.get("isOnlyImage") else tree_diff.kind(n), n.get("ascendancyName") or ""] for i, n in sorted(tree.items())]


def main() -> int:
    tree = tree_diff.load("1_0")
    found = rows(tree)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "passives.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in found), encoding="utf-8", newline="\n")
    client_tables.write_tsv(OUT / "nodes.tsv", ["node", "name", "kind", "ascendancy"], nodes(tree))
    datasets.stamp(OUT, [datasets.pin("pob-poe2")])
    print(f"{len(found)} rows, {sum(len(r['ids']) for r in found)} passives: " + ", ".join(f"{sum(r['kind'] == k for r in found)} {k}" for k in KINDS))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
