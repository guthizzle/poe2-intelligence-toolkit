#!/usr/bin/env python3
"""Refresh every price that needs no trade search: one command, from capture to a passed check.

  python tools/prices_refresh.py                      poe.ninja's economy pages and the last 6 hours of the official exchange feed
  python tools/prices_refresh.py --from <capture.jsonl>   go on from a poe.ninja capture that was already saved
  python tools/prices_refresh.py --no-feed            poe.ninja only

Steps: 1 save the capture, 2 land its raw page (only in a copy that keeps prices in Git), 3 build the dated snapshot, 4 add the
exchange's completed sales as `sold` rows, 5 list the snapshot in data/prices/README.md (same copies), 6 run tools/check.py.
Then it prints which prices behind the scored crafts are still old: those come from trade searches, which this never sends.
A failed step stops the run, keeps what was saved, and says how to go on. Nothing saved is ever overwritten. About a minute.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import land  # noqa: E402
import paths  # noqa: E402
import prices  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHOWN = ("Mirror of Kalandra", "Chaos Orb", "Exalted Orb", "Fracturing Orb", "Perfect Exalted Orb", "Orb of Annulment")


class Stop(Exception):
    """A step that failed; the message says what to do next."""


def tool(name: str, *args: str) -> str:
    """What another tool of this folder prints, or Stop with its last words."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / name), *args], capture_output=True, encoding="utf-8")
    if done.returncode:
        raise Stop(f"tools/{name} failed: {(done.stderr.strip() or done.stdout.strip())[-600:]}")
    return done.stdout


def free_suffix(folder: Path, day: str) -> str:
    """'' for the first capture of a day, then b, c...: a capture is never overwritten."""
    return next(s for s in ["", *"bcdefghijklmnopqrstuvwxyz"] if not (folder / f"{day}{s}_poeninja-economy.jsonl").exists())


def raw_page(capture: Path, meta: dict, rows: list[dict]) -> str:
    """The draft of the capture's raw entry."""
    rate, at = meta["rates_per_divine"]["Currency"], meta["retrieved"]
    price = {r["name"]: r["divine"] for r in rows if r["page"] == "currency" and r["divine"]}
    table = "\n".join(f"| {n} | {price[n]:.4g} |" for n in SHOWN if n in price)
    return f"""---
id: R-new
title: "poe.ninja economy, {at[:10]} {at[11:16]} UTC"
summary: {len(rows):,} poe.ninja prices of {meta['league']} at {at[11:16]} UTC on {at[:10]}, every economy page.
source_type: community
source_url: https://poe.ninja/poe2/economy
retrieved: {at[:10]}
game_version: {game_version()}
captured_by: tools/prices_refresh.py
---

## Capture

[{capture.name}]({capture.name}), {len(rows):,} rows, taken {at} with `python tools/prices_capture.py`. Same shape as R-0311.
1 divine = {rate['exalted']:.4g} exalted = {rate['chaos']:.4g} chaos.

| Item | Divines |
|---|---|
{table}

## Capture notes

poe.ninja's tablet and unique prices are for any roll. No trade site request was made.
"""


def game_version() -> str:
    readme = prices.PRICES / "README.md"
    found = re.search(r"^game_version: *(\S+)", readme.read_text(encoding="utf-8"), re.M) if readme.exists() else None
    return found[1] if found else "unknown"


def add_new(file: Path) -> int:
    """Add the rows that a stopped run hasn't added already. How many there were."""
    have = {(r["time"], r["key"].lower()) for p in prices.PRICES.glob("*/trade.*tsv") for r in prices.trade_rows(p)}
    lines = file.read_text(encoding="utf-8").splitlines()
    new = [x for x in lines[1:] if (x.split("\t")[0], x.split("\t")[1].lower()) not in have]
    if new:
        file.write_text("\n".join([lines[0], *new]) + "\n", encoding="utf-8")
        tool("prices.py", "add", str(file))
    return len(new)


def list_it(readme: Path, folder: str, meta: dict, count: int, sales: int, raw_id: str) -> None:
    """The snapshot's row at the top of the README's table, and its raw id in the front matter."""
    text, at = readme.read_text(encoding="utf-8"), meta["retrieved"]
    head = "| Taken (UTC) | Folder | Holds |\n|---|---|---|\n"
    if f"| [{folder}/]" in text:
        return
    if head not in text:
        raise Stop(f"{readme}: no snapshot table to add {folder} to; add the row by hand")
    also = f", and {sales} official exchange sale prices in `{at[:10]}/trade.tsv`" if sales else ""
    text = text.replace(head, f"{head}| {at[:10]} {at[11:16]} | [{folder}/]({folder}/INDEX.md) | poe.ninja, {count:,} rows ({raw_id}){also} |\n", 1)
    text = re.sub(r" \(poe\.ninja\), ", f", {raw_id} (poe.ninja), ", text, count=1)
    readme.write_text(re.sub(r"^updated: .*$", f"updated: {at[:10]}", text, count=1, flags=re.M), encoding="utf-8")


def refresh(source: str | None, feed: bool) -> None:
    in_git = prices.PRICES.is_relative_to(ROOT / "data")
    if source:
        capture = Path(source)
    else:
        folder = ROOT / "research" / "raw" if in_git else paths.private("prices", "captures")
        day = f"{datetime.now(timezone.utc):%Y-%m-%d}"
        said = tool("prices_capture.py", "--date", day, "--suffix", free_suffix(folder, day))
        capture = Path(re.search(r"^wrote (.+) \(\d+ rows\)$", said, re.M)[1])
    meta, *rows = (json.loads(x) for x in capture.read_text(encoding="utf-8").splitlines() if x.strip())
    if meta["league"] != prices.LEAGUE:
        raise Stop(f"{capture} is from {meta['league']}, and the prices in use are {prices.LEAGUE}'s (LEAGUE_STARTS in tools/prices.py)")
    print(f"1 captured {len(rows):,} poe.ninja prices at {meta['retrieved']}: {paths.shown(capture)}")
    then = f"The capture is saved. Fix the cause, then: python tools/prices_refresh.py --from {paths.shown(capture)}"
    try:
        raw_id = "own capture"
        if in_git:
            slug = f"poeninja-economy-{meta['retrieved'][11:16].replace(':', '')}"
            page = ROOT / "research" / "raw" / f"{meta['retrieved'][:10]}_{slug}.md"
            if not page.exists():
                with tempfile.TemporaryDirectory() as tmp:
                    draft = Path(tmp) / f"{slug}.md"
                    draft.write_text(raw_page(capture, meta, rows), encoding="utf-8")
                    land.add([draft], [])
            raw_id = re.search(r"^id: (R-\d{4})", page.read_text(encoding="utf-8"), re.M)[1]
            print(f"2 landed as {raw_id}")
        built = Path(re.search(r"^wrote (.+) \(\d+ rows, \d+ pages\)$", tool("prices_build.py", str(capture), "--raw-id", raw_id), re.M)[1])
        print(f"3 built {paths.shown(built)}")
        sales = 0
        if feed:
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / "rows.tsv"
                tool("exchange_feed.py", "rows", "--out", str(file))
                sales = add_new(file)
            print(f"4 added {sales} official exchange sale prices")
        if in_git:
            list_it(prices.PRICES / "README.md", built.name, meta, len(rows), sales, raw_id)
            print("5 listed in data/prices/README.md")
    except (Stop, land.Refused) as e:
        raise Stop(f"{e}\n{then}") from None
    print("6 " + tool("check.py").strip().splitlines()[-1])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="source", help="a saved poe.ninja capture")
    ap.add_argument("--no-feed", action="store_true")
    a = ap.parse_args()
    try:
        refresh(a.source, not a.no_feed)
    except Stop as e:
        sys.exit(f"STOPPED: {e}")
    try:
        old = [x for x in tool("prices.py", "age").splitlines() if x.startswith(("TOO OLD", "old"))]
    except Stop:
        print("the prices are saved; which craft prices are old can't be listed until the game tables are built (tools/setup_toolkit.py)")
        return
    print(f"{len(old)} prices behind scored crafts are still over 12 hours old (python tools/prices.py age); they come from trade searches")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
