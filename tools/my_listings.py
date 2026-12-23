#!/usr/bin/env python3
"""The seller's own items: what is being made, what is for sale at what price and for how long, and what became of the rest.

  python tools/my_listings.py save <file>        keep a copy of the My listings page's list. The file: the page's `listings`
        collection, a JSON object per line, as the artifact tool db_list writes it with as_file
  python tools/my_listings.py show [--state listed|making|check|unseen|sold|removed|all] [--crafts]        the newest saved list,
        dearest first; --crafts: only what the seller made, in every state
  python tools/my_listings.py item <number or part of the name>        one item's own text, as the game copied it. What such items ask:
        python tools/my_listings.py item 3 | python tools/listings.py value --item -

The seller fills the page by copying items in game (projects/my-listings/README.md). Nothing here asks the trade site.
"check" is what older notes say, not confirmed by a copy yet. "unseen" means missing from the last full check. Neither is "sold":
only the seller's own mark or their sales history says that. A cost is what the seller gave; without one it is unknown. Copies are kept in the private folder (sales/my-listings/). Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
from prices import Book  # noqa: E402

STATES = ["listed", "making", "check", "unseen", "sold", "removed"]
UNIT = {"divine": "d", "chaos": "c", "exalted": "e"}
NEEDED = ("name", "text", "state", "first", "seen", "prices", "count")
OLD = timedelta(hours=24)  # after this the list may no longer be what is for sale


def folder() -> Path:
    return paths.private("sales", "my-listings")


def read(text: str) -> list[dict]:
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            doc = json.loads(line)
            row = {"id": doc["id"], **doc["data"]}
        except (ValueError, KeyError, TypeError):
            raise SystemExit(f"line {n} isn't a document of the page (an object with id and data)") from None
        lacks = [k for k in NEEDED if k not in row]
        if lacks or row["state"] not in STATES:
            raise SystemExit(f"line {n} isn't a listing: " + (f"no {', '.join(lacks)}" if lacks else f"state {row['state']!r}"))
        rows.append(row)
    return rows


def newest() -> tuple[datetime, list[dict]]:
    files = sorted(folder().glob("*.jsonl"))
    if not files:
        raise SystemExit("no list saved yet: read the page's `listings` collection into a file, then `my_listings.py save <file>`")
    at = datetime.strptime(files[-1].stem, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return at, read(files[-1].read_text(encoding="utf-8"))


def when(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def divines(row: dict, book: Book, what: str = "price") -> float | None:
    """One copy's ask (or "cost", or "sale") in divines at the newest saved rates. None: not known, or a currency without a saved rate."""
    p = row.get(what) or {}
    if p.get("amount") is None:
        return None
    try:
        rate = book.price("currency/Mirror of Kalandra") if p["unit"] == "mirror" else book.rate(UNIT[p["unit"]])
    except KeyError:
        return None
    return p["amount"] * rate


def ordered(rows: list[dict], book: Book) -> list[tuple[int, dict, float | None]]:
    """Numbered dearest first over every state, so a number means the same item in `show` and `item`."""
    rows = sorted(((r, divines(r, book)) for r in rows), key=lambda x: (x[1] is None, -(x[1] or 0), x[0]["name"], x[0]["id"]))
    return [(n, r, d) for n, (r, d) in enumerate(rows, 1)]


def cmd_save(a) -> None:
    text = Path(a.file).read_text(encoding="utf-8-sig")
    rows = read(text)
    if not rows:
        raise SystemExit("the file holds no listing, so nothing was saved")
    folder().mkdir(parents=True, exist_ok=True)
    path = folder() / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.jsonl"
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"saved {len(rows)} items, {sum(r['state'] == 'listed' for r in rows)} of them listed, in {paths.shown(path)}")


def cmd_show(a) -> None:
    at, rows = newest()
    book, now = Book(), datetime.now(timezone.utc)
    state = a.state or ("all" if a.crafts else "listed")
    picked = [x for x in ordered(rows, book) if state in ("all", x[1]["state"]) and (x[1].get("craft") or not a.crafts)]
    for n, r, d in picked:
        days = ((when(r["ended"]) if r.get("ended") else now) - when(r["first"])).total_seconds() / 86400
        up = "           " if r["state"] in ("making", "check") or r.get("loose") else f"{days:5.1f} days "
        ask = "no price" if not r.get("price") else r["price"]["text"] + (" (typed in)" if r["price"].get("typed") else "")
        print(f"{n:3}  {'' if d is None else f'{d:.2f} div':>11}  {ask:22} {r['state']:8} {up} {r['name']}"
              + (f", {r['base']}" if r.get("base") else "") + (f"  x{r['count']}" if r["count"] > 1 else ""))
        more = [f"{label} {r[k]['text']}" for k, label in (("sale", "sold for"), ("cost", "cost")) if r.get(k)]
        if r.get("craft") and not r.get("cost"):
            more.append("cost unknown")
        sale, cost = divines(r, book, "sale"), divines(r, book, "cost")
        if sale is not None and cost is not None:
            more.append(f"profit {sale - cost:+.2f} div")
        if more or r.get("note"):
            print("       " + ". ".join([", ".join(more)] * bool(more) + ([r["note"]] if r.get("note") else [])))
        if len(r["prices"]) > 1:
            print("       asked before: " + ", ".join(p["text"] for p in r["prices"][:-1]))
    here = [(r, d) for _, r, d in picked if r["state"] == "listed"]
    known = [d * r["count"] for r, d in here if d is not None]
    sales = [d * r["count"] for _, r, _ in picked if (d := divines(r, book, "sale")) is not None]
    print(f"\n{len(picked)} items" + (f"; {len(here)} listed, asks add up to {sum(known):.2f} div" if here else "")
          + (f", without {len(here) - len(known)} that have no price or no saved rate" if len(known) < len(here) else "")
          + (f"; {len(sales)} sales add up to {sum(sales):.2f} div" if sales else ""))
    print(f"list copied from the page {at:%Y-%m-%d %H:%MZ}. Days count from the first copy, so an item may have been up longer.")
    if rows and now - max(when(r["seen"]) for r in rows) > OLD:
        print("OLD: nothing was copied in game for over a day, so some of these may be gone. Read the page again, or ask for a new check.")
    print("Asks aren't sales. \"check\" (last known) and \"unseen\" are neither listed nor sold until the seller confirms.")


def cmd_item(a) -> None:
    rows = ordered(newest()[1], Book())
    hits = [r for n, r, _ in rows if str(n) == a.which] or [r for _, r, _ in rows if a.which.lower() in f"{r['name']} {r.get('base', '')}".lower()]
    if len(hits) != 1:
        raise SystemExit(f"{len(hits)} items match {a.which!r}" + (": " + ", ".join(r["name"] for r in hits[:10]) if hits else ""))
    print(hits[0]["text"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("save"); p.add_argument("file"); p.set_defaults(f=cmd_save)
    p = sub.add_parser("show"); p.add_argument("--state", choices=[*STATES, "all"], help="listed, unless --crafts is given"); p.add_argument("--crafts", action="store_true"); p.set_defaults(f=cmd_show)
    p = sub.add_parser("item"); p.add_argument("which"); p.set_defaults(f=cmd_item)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
