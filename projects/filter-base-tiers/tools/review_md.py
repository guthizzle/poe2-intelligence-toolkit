#!/usr/bin/env python3
"""Render tiers.csv as a per-class review page: tiers with usage share and change marks."""
import csv, collections, sys
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
ORDER = ["t1", "t2", "t3", "t4", "j1", "j2", "j3"]
rank = {t: i for i, t in enumerate(ORDER)}
by = collections.defaultdict(list)
for r in rows:
    by[r["class"]].append(r)
out = [sys.argv[2] if len(sys.argv) > 2 else "# Proposed base tiers\n", "\n",
       "Marks: ▲ moved up, ▼ moved down, ✚ newly tiered (was untiered). Number = characters wearing it as rare or magic on poe.ninja (of 124,058). Tiers: t1 3000+, t2 1000+, t3 300+, t4 50+; jewellery j1 15000+, j2 6000+, j3 500+.\n"]
dropped = []
for c in sorted(by):
    rs = by[c]
    if not any(r["proposed_tier"] or r["current_tier"] for r in rs):
        continue
    out.append(f"\n## {c}\n\n| Tier | Bases |\n|---|---|\n")
    for t in ORDER:
        items = [r for r in rs if r["proposed_tier"] == t]
        if not items:
            continue
        cells = []
        for r in items:
            cur = r["current_tier"]
            mark = "✚" if not cur else ("▲" if rank[t] < rank[cur] else "▼" if rank[t] > rank[cur] else "")
            cells.append(f"{mark}{r['base']} {int(float(r['usage_weighted'])):,}")
        out.append(f"| {t} | " + ", ".join(cells) + " |\n")
    for r in rs:
        if r["current_tier"] and not r["proposed_tier"]:
            dropped.append(f"{r['base']} ({c}, was {r['current_tier']}, {float(r['class_share'])*100:.1f}%)")
if dropped:
    out.append("\n## Removed from all tiers\n\n" + "\n".join(f"- {d}" for d in dropped) + "\n")
sys.stdout.write("".join(out))
