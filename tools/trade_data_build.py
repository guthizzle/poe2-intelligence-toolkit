#!/usr/bin/env python3
"""Build data/trade/ from the official trade site's own lists.

The trade page loads the four lists with every visit (governance/trade-access.md). The code that saved them went with the
extension's own sending on 2026-12-23, so for now the owner saves them by hand from the page's network panel: stats, items, filters, leagues.

Usage:
  python tools/trade_data_build.py <raw note of the capture> stats.json items.json filters.json leagues.json

Then update rows, date and game_version in data/trade/README.md. Stdlib only.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "trade"


def load(path: str) -> list:
    return json.loads(Path(path).read_text(encoding="utf-8"))["result"]


def stat_rows(groups: list) -> list[list[str]]:
    """[stat, text, kinds]: a stat that comes as explicit, rune ... is one row."""
    kinds: dict[tuple[str, str], list[str]] = {}
    for e in (e for g in groups for e in g["entries"]):
        kind, _, stat = e["id"].partition(".")
        have = kinds.setdefault((stat, e["text"]), [])
        if kind not in have:
            have.append(kind)
    return [[stat, text.replace("\n", "\\n"), ",".join(k)] for (stat, text), k in kinds.items()]


def write_tsv(name: str, header: list[str], rows: list[list[str]]) -> None:
    with open(OUT / name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def main() -> int:
    if len(sys.argv) != 6 or not sys.argv[1].endswith(".md"):
        print(__doc__)
        return 2
    note = Path(sys.argv[1])
    stats, items, filter_groups, leagues = map(load, sys.argv[2:])
    OUT.mkdir(parents=True, exist_ok=True)
    write_tsv("stats.tsv", ["stat", "text", "kinds"], stat_rows(stats))
    write_tsv("items.tsv", ["group", "unique", "type", "variant"],
              [[g["id"], e.get("name") or "", e["type"], e.get("disc") or ""] for g in items for e in g["entries"]])

    filters = {}
    for g in filter_groups:
        for f in g["filters"]:
            options = {o["id"]: o["text"] for o in f.get("option", {}).get("options", []) if o["id"]}
            filters[f["id"]] = {"group": g["id"], "text": f.get("text") or f["id"], "options": options or None}
    leagues = [x["id"] for x in leagues]
    (OUT / "filters.json").write_text(
        json.dumps({"leagues": leagues, "filters": filters}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    datasets.stamp("trade", [note])
    print(f"filters.json: {len(filters)} filters, leagues {leagues}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
