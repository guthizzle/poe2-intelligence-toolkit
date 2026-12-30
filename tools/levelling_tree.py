#!/usr/bin/env python3
"""Levelling tree check: each stage's tree should only add to the last one.

The owner (2026-12-21): levelling must not take passives and then refund them in a
later stage (respecs cost gold). One full respec in a campaign run is fine when
the build plays a different setup until some level; otherwise each stage
adds the most important parts first, and nodes the build can't use yet (for
example Frenzy Charge nodes before it can make charges) wait until it can.

This reads the tree specs of a PoB file, orders the stages by the "lvl N" in
their titles (or by --order), and for each step lists the nodes refunded.

  ok        nothing refunded: the new stage is a superset of the last
  refunds   some nodes refunded: a violation unless it is the one respec
  planned   exactly passives that --respec names for a level between the two stages: accepted
  respec    at least --respec-share (default 50%) of the last stage's nodes
            refunded: counts as the run's one full respec; a second is a
            violation

Usage:
  python tools/levelling_tree.py <build.xml> [--order "Levels 1-20 (lvl 20),Levels 20-40 (lvl 40),..."]
      [--respec "65=Blackflame Covenant,12345"] [--respec-share 0.5] [--json]

  --respec   a small respec you planned: a level, and each passive given back there by id or name ("65" alone: any). It counts for the
             step whose two stages' levels it lies between. ingame_build.py and `tree_weights.py stages` take the same words.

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


class BadRespec(ValueError):
    pass


def planned(words: list[str]) -> dict[int, list[str] | None]:
    """{level: the passives given back there, None for any} from "65=Blackflame Covenant,12345" and "85"."""
    out: dict[int, list[str] | None] = {}
    for w in words:
        level, named, rest = w.partition("=")
        names = [x.strip() for x in rest.split(",") if x.strip()]
        if not level.strip().isdigit() or named and not names or int(level) in out:
            raise BadRespec(f"--respec {w!r}: say LEVEL, or LEVEL=passive,passive, once a level")
        out[int(level)] = names if named else None
    return out


def ids_of(names: list[str], nodes: dict) -> set[int]:
    """The passives a respec names, by id or name, out of the whole tree. A name several passives have is refused: give the ids."""
    out = set()
    for word in map(str, names):
        found = {int(word)} & set(nodes) if word.isdigit() else {i for i, n in nodes.items() if isinstance(n, dict) and (n.get("name") or "").lower() == word.lower()}
        if len(found) != 1:
            raise BadRespec(f"no passive is called {word!r}" if not found else f"{len(found)} passives are called {word!r}: give the id, one of {', '.join(map(str, sorted(found)[:8]))}")
        out |= found
    return out


def given_back(levels: list[int | None], respecs: dict[int, list[str] | None], nodes: dict) -> tuple[dict[int, set[int]], set[int]]:
    """({place of a stage: passives given back as it begins}, places that begin with any tree) for stages of these levels, first to last.

    A respec counts for the first stage of its level or above."""
    back, anew = {}, set()
    for at, names in sorted(respecs.items()):
        n = next((n for n, level in enumerate(levels) if level and level >= at), 0)
        if not n:
            raise BadRespec(f"--respec {at}: no stage with a level under {at} comes before one of {at} or more")
        if names is None:
            anew.add(n)
        else:
            back[n] = back.get(n, set()) | ids_of(names, nodes)
    return back, anew


def not_planned(back: set, names: list[str] | None, nodes: dict) -> set:
    """Which of the passives given back no planned respec names. nodes: {the key used in back: the passive, with its "id"}."""
    if names is None:
        return set()
    said = {str(n).lower() for n in names}
    return {i for i in back if not said & {str(x).lower() for x in (i, nodes.get(i, {}).get("id", i), nodes.get(i, {}).get("name", ""))}}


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


def check(seq: list[tuple[str, set[int]]], share: float, respecs: dict[int, list[str] | None] | None = None) -> list[dict]:
    names = node_names()
    level = {t: int(m[1]) if (m := re.search(r"lvl\s*(\d+)", t, re.I)) else None for t, _ in seq}
    for at in respecs or {}:
        if not any(None not in (level[a], level[b]) and level[a] <= at <= level[b] for (a, _), (b, _) in zip(seq, seq[1:])):
            raise BadRespec(f"--respec {at}: no two stages in a row have their levels around {at}")
    out = []
    full = 0
    for (pt, prev), (t, cur) in zip(seq, seq[1:]):
        refunded = prev - cur
        frac = len(refunded) / len(prev) if prev else 0.0
        here = [w for at, w in (respecs or {}).items() if None not in (level[pt], level[t]) and level[pt] <= at <= level[t]]
        if not refunded:
            verdict = "ok"
        elif any(not not_planned(refunded, w, {i: {"name": names.get(i, "")} for i in refunded}) for w in here):
            verdict = "planned respec"
        elif frac >= share:
            full += 1
            verdict = "respec" if full == 1 else "second respec (violation)"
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
    ap.add_argument("--respec", action="append", default=[], metavar="LEVEL[=PASSIVE,PASSIVE]")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    order = [x.strip() for x in a.order.split(",")] if a.order else None
    try:
        rows = check(stages(a.build, order), a.respec_share, planned(a.respec))
    except BadRespec as e:
        print(e, file=sys.stderr)
        return 2
    bad = any("violation" in r["verdict"] for r in rows)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            line = f"{r['from']} -> {r['to']}: {r['verdict']}, +{r['added']} nodes, -{r['refunded']} refunded"
            print(line)
            if r["refunded"] and r["verdict"] != "respec":
                print("    refunded: " + ", ".join(r["refunded_nodes"]))
        print("FAIL: stages refund nodes outside one full respec" if bad else "OK: stages only add, but for a planned respec or one full one")
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main(sys.argv[1:]))
