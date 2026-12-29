#!/usr/bin/env python3
"""Runs today's final check on every finished build and says which ones no longer stand as they did.

  python tools/recheck.py                      every build in the private folder that has a receipt; about 20 seconds each, 49 builds took 16 minutes
  python tools/recheck.py "Snipe" "Toad"       only those with one of these words in their path
  python tools/recheck.py --out table.md       also save the table

For after a change to the check, to PoB or to the game: a receipt says what was true on the day it was made. Each build is PASS,
CONDITIONAL (it rests on something unproven, named here) or REFUSED (with what is wrong). It changes no build and no receipt: the
build's owner fixes it and runs `python tools/task.py finish build "<file>"` again. A file that changed after its receipt is marked.
"""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_check  # noqa: E402
import metrics  # noqa: E402
import paths  # noqa: E402
import receipt  # noqa: E402
import sources  # noqa: E402
from pob_headless import PobError  # noqa: E402

ENDING = ".receipt.json"
ORDER = ("REFUSED", "CONDITIONAL", "PASS", "NOT CHECKED")


def finished(folder: Path, words: list[str]) -> list[Path]:
    """The build files with a receipt beside them."""
    files = [p.with_name(p.name.removesuffix(ENDING)) for p in sorted(folder.rglob(f"*{ENDING}"))]
    return [f for f in files if f.suffix == ".xml" and f.exists() and (not words or any(w.lower() in str(f.relative_to(folder)).lower() for w in words))]


def verdict(findings: list[dict]) -> tuple[str, list[str]]:
    """What a check comes to, and why: ids of what fails, or of what is unproven."""
    failed = receipt.open_failures({"findings": findings})
    lean = [f["id"] for f in sources.leans_on(findings)]
    return ("REFUSED", failed) if failed else ("CONDITIONAL", lean) if lean else ("PASS", [])


def short(ids: list[str], most: int = 4) -> str:
    """The checks by name, each once, however many loadouts share it."""
    names = list(dict.fromkeys(i.partition("@")[0] for i in ids))
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def one(file: Path) -> dict:
    row = {"build": file.stem, "receipt": "", "was": "", "now": "NOT CHECKED", "why": "", "dps": 0, "changed": False}
    try:
        body = receipt.read(receipt.beside(file))
        row |= {"receipt": body["id"], "was": verdict(body["findings"])[0], "changed": body.get("fingerprint") != receipt.fingerprint(file)}
        got = build_check.check(file)
        sources.explain(got["findings"], receipt.reasons(file))
        row["now"], ids = verdict(got["findings"])
        row |= {"why": short(ids), "dps": max((x["dps"] for x in got["loadouts"]), default=0)}
    except (PobError, ValueError, OSError, ET.ParseError) as e:
        row["why"] = str(e).splitlines()[0][:200] if str(e) else type(e).__name__
    return row


def table(rows: list[dict]) -> str:
    out = ["| Build | Receipt | Then | Now | Most DPS | Why |", "|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (ORDER.index(r["now"]), r["build"])):
        now = r["now"] if r["now"] == r["was"] else f"**{r['now']}**"
        why = "; ".join(x for x in (r["why"], "the file changed after its receipt" if r["changed"] else "") if x)
        out.append(f"| {r['build']} | {r['receipt']} | {r['was']} | {now} | {r['dps']:,} | {why} |".replace("\n", " "))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*", help="only builds with one of these in their path")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--at-once", type=int, default=3, help="builds checked side by side (default 3)")
    a = ap.parse_args()
    files = finished(paths.private("builds"), a.words)
    if not files:
        print("no finished build matches: only files with a receipt beside them count", file=sys.stderr)
        return 2
    rows = []
    with ProcessPoolExecutor(max(1, a.at_once), initializer=metrics.worker) as pool:
        for job in as_completed([pool.submit(one, f) for f in files]):
            rows.append(job.result())
            print(f"{len(rows)} of {len(files)}: {rows[-1]['build']}: {rows[-1]['now']}", file=sys.stderr, flush=True)
    text = table(rows)
    print(text)
    moved = sum(r["now"] != r["was"] for r in rows)
    print(f"\n{len(rows)} builds: " + ", ".join(f"{n} {s}" for s in ORDER if (n := sum(r['now'] == s for r in rows))) + f". {moved} not as on their receipt.")
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
