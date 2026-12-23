#!/usr/bin/env python3
"""Rank unreviewed curated pages by how much the rest of the harness relies on them.

Usage: python tools/review_queue.py [N]     (default 10; 0 prints all)
Use = number of other files that name the page's id or link to it. Raw
entries and INDEX files don't count. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURATED = ROOT / "research" / "curated"
SCAN = ["CLAUDE.md", "governance", "decisions", "research/curated", "research/sorted", "projects", "ledgers", "data", "tools"]


def files() -> list[Path]:
    out: list[Path] = []
    for s in SCAN:
        p = ROOT / s
        found = [p] if p.is_file() else sorted(p.rglob("*"))
        out += [f for f in found if f.suffix in (".md", ".py", ".jsonl") and f.name != "INDEX.md" and "ladder" not in f.parts]
    return out


def queue() -> list[tuple[int, str, str, str]]:
    """(uses, id, confidence, summary) for each pending page, most used first."""
    pages = {}
    for p in CURATED.glob("*/*.md"):
        if p.name == "INDEX.md":
            continue
        head = p.read_text(encoding="utf-8").split("\n---", 1)[0]
        fm = dict(re.findall(r"^([a-z_]+):\s*(.*)$", head, re.M))
        if fm.get("reviewed", "").startswith("pending"):
            pages[p] = fm
    uses = dict.fromkeys(pages, 0)
    named = {p: re.compile(rf"(?<![\w/-]){re.escape(fm['id'])}(?![\w-])") for p, fm in pages.items()}
    for f in files():
        text = f.read_text(encoding="utf-8", errors="replace")
        text = re.sub(r"research/curated/", "", text)
        links = {(f.parent / t).resolve() for t in re.findall(r"\]\(([^)#\s]+\.md)", text)}
        for p in pages:
            if f != p and (p in links or named[p].search(text)):
                uses[p] += 1
    return sorted(((uses[p], fm["id"], fm.get("confidence", "?"), fm.get("summary", "")) for p, fm in pages.items()),
                  key=lambda r: (-r[0], r[1]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("n", nargs="?", type=int, default=10, help="pages to print, 0 for all")
    n = ap.parse_args().n
    rows = queue()
    print(f"{len(rows)} pages pending review. Uses | page | confidence | summary")
    for u, pid, conf, summary in rows[: n or None]:
        print(f"{u:>4}  {pid:<40} {conf:<11} {summary}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
