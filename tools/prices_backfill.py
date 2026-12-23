#!/usr/bin/env python3
"""Earlier days of a league from poe.ninja's own daily history, marked as backfilled.

  python tools/prices_backfill.py capture [--min-volume 100] [--min-divine 1] [--min-listed 20]
        fetch the daily history of every exchange item trading that much and every unique worth
        that much; writes research/raw/<date>_poeninja-league-history.jsonl (1.2 s a call)
  python tools/prices_backfill.py build <capture.jsonl> --raw-id R-NNNN
        write data/prices/backfill/<capture date>.tsv for tools/prices.py history

Backfilled rows only fill averages for days before the first real snapshot. They never set a price.
Chaos and exalted have no page of their own on poe.ninja, so their daily rates come from the pairs of
heavily traded items. Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import statistics
import sys
import time
import urllib.error
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import prices  # noqa: E402
from prices_capture import BASE, EXCHANGE, STASH, get  # noqa: E402

COLUMNS = ["time", "key", "divine", "volume_or_listed", "league", "source"]
PAUSE = 1.2


def capture(a) -> None:
    lg, today = urllib.parse.quote_plus(a.league), dt.datetime.now(dt.timezone.utc)
    out = paths.prices() / "captures" / f"{today:%Y-%m-%d}_poeninja-league-history.jsonl"
    if out.exists():
        sys.exit(f"{out} exists; raw is immutable")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows, failed = [], []

    def fetch(url: str, name: str):
        time.sleep(PAUSE)
        try:
            return get(url)
        except (urllib.error.URLError, TimeoutError) as e:
            failed.append(f"{name}: {e}")
            return None

    for page, kind in EXCHANGE.items():
        j = fetch(f"{BASE}/exchange/current/overview?league={lg}&type={kind}", page) or {}
        items = {i["id"]: i for i in j.get("items", [])}
        for ln in j.get("lines", []):
            if (ln.get("volumePrimaryValue") or 0) < a.min_volume or ln["id"] in ("exalted", "chaos", "divine"):
                continue
            it = items.get(ln["id"], {})
            d = fetch(f"{BASE}/exchange/current/details?league={lg}&type={kind}&id={it.get('detailsId', ln['id'])}", it.get("name", ln["id"]))
            for pair in (d or {}).get("pairs", []):
                rows.append({"key": f"{page}/{it.get('name', ln['id'])}", "pair": pair["id"],
                             "points": [[h["timestamp"][:10], h["rate"], h.get("volumePrimaryValue")] for h in pair.get("history") or []]})
    for page, kind in STASH.items():
        if page == "precursor-tablets":
            continue  # any-roll tablet prices say nothing useful
        j = fetch(f"{BASE}/stash/current/item/overview?league={lg}&type={kind}", page) or {}
        cheapest: dict[str, dict] = {}
        for ln in j.get("lines", []):
            if ln.get("primaryValue") and (ln["name"] not in cheapest or ln["primaryValue"] < cheapest[ln["name"]]["primaryValue"]):
                cheapest[ln["name"]] = ln
        for name, ln in cheapest.items():
            if ln["primaryValue"] < a.min_divine or (ln.get("listingCount") or 0) < a.min_listed:
                continue
            d = fetch(f"{BASE}/stash/current/item/history?league={lg}&type={kind}&id={ln['id']}", name)
            rows.append({"key": f"{page}/{name}", "pair": "divine", "points": [
                [f"{today - dt.timedelta(days=h['daysAgo']):%Y-%m-%d}", h["value"], h["count"]] for h in d or []]})
    with out.open("w", encoding="utf-8") as fh:
        meta = {"kind": "_meta", "league": a.league, "retrieved": f"{today:%Y-%m-%dT%H:%MZ}", "rows": len(rows), "failed": failed}
        for r in [meta, *rows]:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {out} ({len(rows)} series, {len(failed)} calls failed)")


def build(a) -> None:
    lines = [json.loads(x) for x in Path(a.src).read_text(encoding="utf-8").splitlines() if x.strip()]
    meta, rows = lines[0], lines[1:]
    today = meta["retrieved"][:10]
    out, rates = [], {"chaos": {}, "exalted": {}}
    divine = {r["key"]: {d: (v, n) for d, v, n in r["points"]} for r in rows if r["pair"] == "divine"}
    for key, days in divine.items():
        out += [(d, key, v, n) for d, (v, n) in days.items() if v and d < today]
    for r in rows:
        # The same item priced in divines and in another currency gives that currency's rate.
        for d, v, n in r["points"]:
            base = divine.get(r["key"], {}).get(d)
            if r["pair"] in rates and v and base and base[0] and (n or 0) >= 5 and (base[1] or 0) >= 5 and d < today:
                rates[r["pair"]].setdefault(d, []).append(base[0] / v)
    for unit, name in (("chaos", "currency/Chaos Orb"), ("exalted", "currency/Exalted Orb")):
        out += [(d, name, statistics.median(v), len(v)) for d, v in rates[unit].items() if len(v) >= 3]
    path = paths.prices() / "backfill" / f"{today}.tsv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(COLUMNS)
        for d, key, v, n in sorted(out):
            w.writerow([f"{d}T12:00Z", key, f"{v:.4g}", f"{n or 0:.0f}", meta["league"], a.raw_id])
    print(f"wrote {paths.shown(path)} ({len(out)} rows, {len({x[1] for x in out})} items)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("capture"); p.set_defaults(f=capture)
    p.add_argument("--league", default=prices.LEAGUE)
    p.add_argument("--min-volume", type=float, default=100)
    p.add_argument("--min-divine", type=float, default=1)
    p.add_argument("--min-listed", type=int, default=20)
    p = sub.add_parser("build"); p.set_defaults(f=build)
    p.add_argument("src"); p.add_argument("--raw-id", required=True)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
