#!/usr/bin/env python3
"""Refresh every price that needs no trade search: one command, from capture to prices that were read back.

  python tools/prices_refresh.py                      poe.ninja's economy pages and the last 6 hours of the official exchange feed
  python tools/prices_refresh.py --from <capture.jsonl>   go on from a poe.ninja capture that was already saved
  python tools/prices_refresh.py --no-feed            poe.ninja only

Steps: 1 save the capture, 2 build the dated snapshot, 3 add the exchange's completed sales as `sold` rows, 4 read back what was saved.
Everything goes to the private folder (tools/paths.py), so there is nothing to commit.
Then it prints which prices behind the scored crafts are still old: those come from trade searches, which this never sends.
The rest of the copy isn't checked (tools/check.py does that), so a fault elsewhere never makes a refresh fail.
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
import metrics  # noqa: E402
import paths  # noqa: E402
import prices  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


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


def add_new(file: Path) -> int:
    """Add the rows that a stopped run hasn't added already. How many there were."""
    have = {(r["time"], r["key"].lower()) for rows in prices.saved("sales").values() for r in rows}
    lines = file.read_text(encoding="utf-8").splitlines()
    new = [x for x in lines[1:] if (x.split("\t")[0], x.split("\t")[1].lower()) not in have]
    if new:
        file.write_text("\n".join([lines[0], *new]) + "\n", encoding="utf-8")
        tool("prices.py", "add", str(file))
    return len(new)


def read_back(built: Path, captured: int) -> int:
    """How many prices of the new snapshot every tool now sees. The exchange's rows were checked one by one when prices.py added them."""
    got = [r for file, rows in prices.saved("prices").items() if file.parent.name == built.name for r in rows if float(r["divine"] or 0) > 0]
    if not got or prices.leagues(prices.PRICES / built.name) != {prices.LEAGUE}:
        raise Stop(f"{paths.shown(built)} was built from {captured} prices, but {len(got)} of {prices.LEAGUE}'s can be read back")
    return len(got)


def refresh(source: str | None, feed: bool) -> None:
    if source:
        capture = Path(source)
    else:
        folder = paths.prices() / "captures"
        day = f"{datetime.now(timezone.utc):%Y-%m-%d}"
        said = tool("prices_capture.py", "--date", day, "--suffix", free_suffix(folder, day))
        capture = Path(re.search(r"^wrote (.+) \(\d+ rows\)$", said, re.M)[1])
    meta, *rows = (json.loads(x) for x in capture.read_text(encoding="utf-8").splitlines() if x.strip())
    if meta["league"] != prices.LEAGUE:
        raise Stop(f"{capture} is from {meta['league']}, and the prices in use are {prices.LEAGUE}'s (LEAGUE_STARTS in tools/prices.py)")
    print(f"1 captured {len(rows):,} poe.ninja prices at {meta['retrieved']}: {paths.shown(capture)}")
    metrics.count(prices=len(rows))
    then = f"The capture is saved. Fix the cause, then: python tools/prices_refresh.py --from {paths.shown(capture)}"
    try:
        built = Path(re.search(r"^wrote (.+) \(\d+ rows, \d+ pages\)$", tool("prices_build.py", str(capture)), re.M)[1])
        print(f"2 built {paths.shown(built)}")
        if feed:
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / "rows.tsv"
                tool("exchange_feed.py", "rows", "--out", str(file))
                sales = add_new(file)
                metrics.count(exchange_rows=sales)
            print(f"3 added {sales} official exchange sale prices")
            if paths.private("app", "wombgifts", "prices.json").exists():
                tool("wombgifts.py", "prices")  # what the Wombgifts tab counts with
        print(f"4 read back {read_back(built, len(rows))} prices")
    except Stop as e:
        raise Stop(f"{e}\n{then}") from None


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
