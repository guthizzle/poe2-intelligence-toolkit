#!/usr/bin/env python3
"""Levelling tree check: each stage's tree should only add to the last one.

The owner (2026-12-21): levelling must not take passives and then refund them in a
later act (respecs cost gold). One full respec in a campaign run is fine when
the build plays a different setup until some level; otherwise each stage
adds the most important parts first, and nodes the build can't use yet (for
example Frenzy Charge nodes before it can make charges) wait until it can.

This reads the tree specs of a PoB file, orders the stages by the "lvl N" in
their titles (or by --order), and for each step lists the nodes refunded.

  ok        nothing refunded: the new stage is a superset of the last
  refunds   some nodes refunded: a violation unless it is the one respec
  respec    at least --respec-share (default 50%) of the last stage's nodes
            refunded: counts as the run's one full respec; a second is a
            violation

Usage:
  python tools/levelling_tree.py <build.xml> [--order "Acts 1-2 (lvl 25),Acts 3-4 (lvl 45),..."]
      [--respec-share 0.5] [--json]

Exit code 1 if any step breaks the rule. Ascendancy nodes are included
(ascendancy points are never refunded in practice either). Stdlib only;
node names come from the pinned PoB tree through tools/tree_path.py.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def node_names() -> dict[int, str]:
    try:
        import tree_path

        nodes = tree_path.load_tree()
    except (Exception, SystemExit):  # tree not fetched: ids only
        return {}
    out = {}
    for i, n in nodes.items():
        if isinstance(n, dict):
            out[int(i)] = str(n.get("name") or n.get("dn") or i)
    return out


def stages(xml_path: Path, order: list[str] | None) -> list[tuple[str, set[int]]]:
    root = ET.parse(xml_path).getroot()
    specs = []
    for s in root.iter("Spec"):
        title = s.get("title") or "default"
        alloc = {int(x) for x in (s.get("nodes") or "").split(",") if x.strip().isdigit()}
        specs.append((title, alloc))
    by_title = {t: a for t, a in specs}
    if order:
        missing = [t for t in order if t not in by_title]
        if missing:
            raise SystemExit(f"no tree spec titled {missing}; titles: {[t for t, _ in specs]}")
        return [(t, by_title[t]) for t in order]
    lvl = []
    for t, a in specs:
        m = re.search(r"lvl\s*(\d+)", t, re.I)
        if m:
            lvl.append((int(m.group(1)), t, a))
    if len(lvl) < 2:
        raise SystemExit("fewer than two specs with 'lvl N' in the title: pass --order")
    return [(t, a) for _, t, a in sorted(lvl, key=lambda x: x[0])]


def check(seq: list[tuple[str, set[int]]], share: float) -> list[dict]:
    names = node_names()
    out = []
    respecs = 0
    for (pt, prev), (t, cur) in zip(seq, seq[1:]):
        refunded = prev - cur
        frac = len(refunded) / len(prev) if prev else 0.0
        if not refunded:
            verdict = "ok"
        elif frac >= share:
            respecs += 1
            verdict = "respec" if respecs == 1 else "second respec (violation)"
        else:
            verdict = "refunds (violation)"
        out.append({
            "from": pt, "to": t, "verdict": verdict, "added": len(cur - prev),
            "refunded": len(refunded), "refunded_share": round(frac, 2),
            "refunded_nodes": sorted(names.get(i, str(i)) for i in refunded),
        })
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--order", help="comma-separated spec titles, first stage first")
    ap.add_argument("--respec-share", type=float, default=0.5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    order = [x.strip() for x in a.order.split(",")] if a.order else None
    rows = check(stages(a.build, order), a.respec_share)
    bad = any("violation" in r["verdict"] for r in rows)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            line = f"{r['from']} -> {r['to']}: {r['verdict']}, +{r['added']} nodes, -{r['refunded']} refunded"
            print(line)
            if r["refunded"] and r["verdict"] != "respec":
                print("    refunded: " + ", ".join(r["refunded_nodes"]))
        print("FAIL: stages refund nodes outside one full respec" if bad else "OK: stages only add (or one full respec)")
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main(sys.argv[1:]))
