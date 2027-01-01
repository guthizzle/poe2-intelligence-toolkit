#!/usr/bin/env python3
"""The seller's own items: what is being made, what is for sale at what price and for how long, and what became of the rest.

  python tools/my_listings.py save <file>        keep what the seller put on the page: each item a row of my_item in db/records.sqlite, each of its
        rolls one of my_item_roll. The file: the planner page's `items` (or
        the older page's `listings`) collection, a JSON object per line, as the artifact tool db_list writes it with as_file
  python tools/my_listings.py show [--state listed|waiting|making|check|unseen|sold|removed|all] [--crafts]        the newest saved list,
        dearest first; --crafts: only what the seller made, in every state
  python tools/my_listings.py check <notes.md>        after a read of the seller's own listings and sales: gives them to the Listings view of the
        craft planner page (projects/craft-planner/README.md). The file, named <YYYYMMDD>T<HHMM>Z-....md, holds a "## Live" and a "## Sold"
        list, a "- " line per item, whose headings name the columns: "## Live, 34: price ; name ; listed since ; base ; item level ; stats ; mods"
        and "## Sold: time UTC ; item ; price ; mods"
  python tools/my_listings.py floor <id, or part of the name> "200 divine" --said "<their words>"        the least the owner takes for it, or an augment's
        name ("Aldur's Legacy") for what that one costs at the time. `advise` refuses less, and `now` shows it
  python tools/my_listings.py advise <id, or part of the name> "14 divine" --why "..." [--after 2026-12-27T00:00Z]        the price to
        tell the seller, shown on the page beside the item. For an item waiting for a price: its id in the page's `items` collection
  python tools/my_listings.py values [part of a name] [--json]        every item for sale: what it asks and for how long, our estimate, what
        such an item sells for within a day, and what the owner's like ones sold for. Facts to judge a price by: it changes and advises nothing
  python tools/my_listings.py now        what the page shows from the last check: each item's id, price, advice
  python tools/my_listings.py item <number or part of the name>        one item's own text, as the game copied it. What such items ask:
        python tools/my_listings.py item 3 | python tools/listings.py value --item -

The seller fills the page by copying items in game (projects/my-listings/README.md). Nothing here asks the trade site.
"check" is what older notes say, not confirmed by a copy yet. "unseen" means missing from the last full check. Neither is "sold":
only the seller's own mark or their sales history says that. A cost is what the seller gave; without one it is unknown. Copies are kept in the private folder (sales/my-listings/). Stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import accounts  # noqa: E402
import money as money_tab  # noqa: E402
import outcomes  # noqa: E402
import owned  # noqa: E402
import metrics  # noqa: E402
import paths  # noqa: E402
import price_error  # noqa: E402
import price_page  # noqa: E402
import records  # noqa: E402
import sales as sold_items  # noqa: E402
from prices import Book  # noqa: E402

STATES = ["listed", "waiting", "making", "check", "unseen", "sold", "removed"]
UNIT = {"divine": "d", "chaos": "c", "exalted": "e"}
NEEDED = ("name", "text", "state", "first", "seen", "prices", "count")
OLD = timedelta(hours=24)  # after this the list may no longer be what is for sale


def folder() -> Path:
    return paths.private("sales", "my-listings")


def read(text: str, gone: bool = False) -> list[dict]:
    """The page's documents as rows. gone: also what the seller took off the page."""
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
        if lacks or row["state"] not in (*STATES, "gone"):
            raise SystemExit(f"line {n} isn't a listing: " + (f"no {', '.join(lacks)}" if lacks else f"state {row['state']!r}"))
        rows.append(row)
    return [r for r in rows if gone or r["state"] != "gone"]


def newest() -> tuple[datetime, list[dict]]:
    if rows := records.rows("my-items"):
        return max(when(r["read_at"]) for r in rows), [r for r in rows if r["state"] != "gone"]
    files = sorted(folder().glob("2*.jsonl"))     # saved before the items were rows of the records database
    if not files:
        raise SystemExit("no list saved yet: read the page's `items` collection into a file, then `my_listings.py save <file>`")
    at = datetime.strptime(files[-1].stem, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return at, read(files[-1].read_text(encoding="utf-8"))


def rolls(text: str) -> list[dict]:
    """Each line of the copied item, read as owned.py reads the gear. An item without a copy has none."""
    try:
        return owned.read(text)["rolls"]
    except (ValueError, IndexError):
        return []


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
    rows = read(Path(a.file).read_text(encoding="utf-8-sig"), gone=True)
    if not rows:
        raise SystemExit("the file holds no listing, so nothing was saved")
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    before = {r["id"]: r for r in records.rows("my-items")}
    now = {r["id"]: {**{k: v for k, v in r.items() if k != "notice"}, "read_at": at, "rolls": rolls(r["text"]), "account": r.get("account") or before.get(r["id"], {}).get("account") or accounts.new(r["first"])} for r in rows}
    folder().mkdir(parents=True, exist_ok=True)
    path, part = folder() / "items.jsonl", folder() / f"items.{secrets.token_hex(3)}.part"
    part.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in {**before, **now}.values()), encoding="utf-8", newline="\n")
    os.replace(part, path)
    here = [r for r in rows if r["state"] != "gone"]
    print(f"saved {len(here)} items, {sum(r['state'] == 'listed' for r in here)} of them listed, as rows of my_item in the records database ({paths.shown(path)})")


def cmd_show(a) -> None:
    at, rows = newest()
    book, now = Book(), datetime.now(timezone.utc)
    state = a.state or ("all" if a.crafts else "listed")
    picked = [x for x in ordered(rows, book) if state in ("all", x[1]["state"]) and (x[1].get("craft") or not a.crafts)]
    for n, r, d in picked:
        days = ((when(r["ended"]) if r.get("ended") else now) - when(r["first"])).total_seconds() / 86400
        up = "           " if r["state"] in ("making", "check", "waiting") or r.get("loose") else f"{days:5.1f} days "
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


# --- what a check found, for the page ---

AMOUNT = re.compile(r"^~?\s*(?:b/o\s+)?(\d+(?:\.\d+)?)\s+([a-z][a-z' -]*)$", re.I)
KEPT_SALES, ADVICE_LASTS = 300, timedelta(days=3)


def money(text: str) -> dict:
    """"14 divine" as the page keeps a price."""
    m = AMOUNT.match(text.strip())
    if not m:
        raise SystemExit(f"{text!r} isn't a price like 14 divine")
    unit = m[2].strip().lower()
    return {"text": f"{m[1]} {unit}", "amount": float(m[1]), "unit": unit}


def stamp(at: datetime) -> str:
    return at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def day_time(text: str, at: datetime) -> str:
    """"12-26T15:10" of the notes with the year of the check, or of the year before for a December read in January."""
    if re.fullmatch(r"\d\d:\d\d", text.strip()):  # a time alone is the last such time before the check
        found = datetime.combine(at.date(), datetime.strptime(text.strip(), "%H:%M").time(), timezone.utc)
        return stamp(found if found <= at else found - timedelta(days=1))
    found = datetime.strptime(f"{at.year}-{text.strip().rstrip('Z')}", "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    return stamp(found if found <= at + timedelta(days=1) else found.replace(year=at.year - 1))


def lists_of(text: str) -> dict[str, list[dict]]:
    """{"live": rows, "sold": rows}: each "- " line under its heading, cut at the columns the heading names."""
    out: dict[str, list[dict]] = {}
    name, columns = "", []
    for line in text.splitlines():
        if line.startswith("## "):
            head = re.match(r"## (Live|Sold)\b[^:]*:\s*(.+;.+)$", line)
            name, columns = (head[1].lower(), [c.split("(")[0].strip().lower() for c in head[2].split(";")]) if head else ("", [])
            if name:
                out.setdefault(name, [])
        elif name and line.startswith("- "):
            cells = [c.strip() for c in re.split(r" ;(?= |$)", line[2:], maxsplit=len(columns) - 1)]
            cells = [c.rstrip(";").strip() for c in cells] + [""] * (len(columns) - len(cells))
            out[name].append(dict(zip(columns, cells)))
    return out


def item_id(row: dict, taken: set[str]) -> str:
    """The same for the same item in every check: its base, level and modifiers, without tiers, runes and price."""
    mods = sorted(re.sub(r"\s*\{[^}]*\}", "", m).strip() for m in row["mods"].split(" | ") if not m.startswith("R:"))
    first = "live-" + hashlib.sha256(json.dumps([row["base"], row["item level"], mods]).encode()).hexdigest()[:14]
    n, found = 1, first
    while found in taken:
        n += 1
        found = f"{first}-{n}"
    taken.add(found)
    return found


def kinds(text: str) -> list[str]:
    """"fractured: a / b | explicit: c" as ["F:a", "F:b", "c"], the way the Live list writes them."""
    out = []
    for part in text.split(" | "):
        kind, _, mods = part.partition(": ")
        letter = {"explicit": "", "rune": "R:", "implicit": "I:", "fractured": "F:", "crafted": "C:", "desecrated": "D:", "enchant": "E:"}.get(kind)
        out += [letter + m.strip() for m in mods.split(" / ")] if letter is not None else [part] if part else []
    return out


def merged(before: dict, text: str, at: datetime, history: list[dict] = ()) -> dict:
    """The page's file after one more check. An item keeps its first time and the prices it had; one that is gone is just gone.
    history: every rare sale (tools/sales.py)."""
    now, found, taken = stamp(at), lists_of(text), set()
    if "live" not in found:
        raise SystemExit('no "## Live" list with its columns (price ; base ; item level ; stats ; mods) in that file')
    if before.get("read_at", "") > now:
        raise SystemExit(f"the page already has a newer check, of {before['read_at']}")
    old, items = {i["id"]: i for i in before.get("items", [])}, []
    for row in found["live"]:
        row = {"mods": "", "stats": "", **row}
        if not {"price", "base", "item level"} <= set(row):
            raise SystemExit("the Live list needs the columns price, base and item level")
        price = money(row["price"].split("(")[0])
        key = item_id(row, taken)
        was = old.get(key, {})
        since = day_time(row["listed since"], at) if row.get("listed since") else was.get("first", now)
        prices = was.get("prices", [])
        if not prices or prices[-1]["text"] != price["text"]:
            prices = [*prices, {"at": now if prices else since, "text": price["text"]}]
        name = row["name"].strip("- ") if "name" in row else was.get("name")  # None: that check did not read names
        items.append({"id": key, **({} if name is None else {"name": name}), "base": row["base"], "ilvl": int(row["item level"] or 0), "stats": row["stats"], "price": price, "first": min(since, was.get("first", since)),
                      "prices": prices, "mods": [m.strip() for m in row["mods"].split(" | ") if m.strip()]})
    sales = {s["id"]: s for s in before.get("sold", [])}
    read = [(day_time(r["time utc" if "time utc" in r else "time"], at), r["item"], r["price"], kinds(r.get("mods", ""))) for r in found.get("sold", [])]
    for time, name, price, mods, account in [*((*r, accounts.MAIN) for r in read), *((r["time"], f"{r['name']} {r['base']}".strip(), r["price"], r["mods"], accounts.of(r)) for r in history if r["time"] <= now)]:
        if not AMOUNT.match(price or ""):
            continue
        key = "sale-" + hashlib.sha256(f"{time} {name} {money(price)['text']}".encode()).hexdigest()[:14]
        sales.setdefault(key, {"id": key, "at": time, "item": name, "price": money(price), "mods": mods, **({"account": account} if account != accounts.MAIN else {})})
    advice = {k: a for k, a in before.get("advice", {}).items() if at - when(a["at"]) < ADVICE_LASTS and (k in taken or not k.startswith("live-"))}
    return {"read_at": now, "items": items, "sold": sorted(sales.values(), key=lambda x: x["at"], reverse=True)[:KEPT_SALES], "advice": advice,
            **({"floors": before["floors"]} if before.get("floors") else {})}


def page_file() -> Path:
    return folder() / "page.json"


def on_page() -> dict:
    return json.loads(page_file().read_text(encoding="utf-8")) if page_file().exists() else {}


def rates() -> dict:
    """What one of each paying currency is worth in divines, for the pages that add up prices."""
    book, out = Book(), {}
    for name, one in (("chaos", lambda: book.rate("c")), ("exalted", lambda: book.rate("e")), ("mirror", lambda: book.price("currency/Mirror of Kalandra"))):
        try:
            out[name] = one()
        except (KeyError, SystemExit):  # none saved
            continue
    return out


def keep_page(page: dict) -> None:
    page["rates"] = rates() or page.get("rates", {})
    page_file().parent.mkdir(parents=True, exist_ok=True)
    page_file().write_text(json.dumps(page, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def refresh_money() -> None:
    """The Money tab of the owner's app rests on the same read. A failure there must not cost the check, which is saved by now."""
    try:
        money_tab.write()
        print("the Money tab has the new numbers")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print(f"WARNING: the Money tab keeps its old numbers ({type(e).__name__}: {e}). Try python tools/money.py", file=sys.stderr)
    try:
        got = price_error.write()
        print(f"and how far off our prices are, from {got['overall']['n']} of the owner's items")
        if got["top_old"]:
            print("the test of the top end is over a week old: python tools/price_error.py --top (4 minutes)")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print(f"WARNING: the Money tab keeps its old margins of error ({type(e).__name__}: {e}). Try python tools/price_error.py", file=sys.stderr)
    try:   # after the margins of error, which are part of what it packs
        print(f"and Price check in the app prices from {price_page.write()['listings']:,} saved listings")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print(f"WARNING: Price check in the app keeps its old prices ({type(e).__name__}: {e}). Try python tools/price_page.py", file=sys.stderr)


def cmd_check(a) -> None:
    file = Path(a.file)
    try:
        at = datetime.strptime(file.name[:14], "%Y%m%dT%H%MZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise SystemExit("name the file by the time of the read, like 20261226T1650Z-sales-and-live.md") from None
    before = on_page()
    page = merged(before, file.read_text(encoding="utf-8"), at, sold_items.saved())
    gone = {i["id"] for i in before.get("items", [])} - {i["id"] for i in page["items"]}
    keep_page(page)
    metrics.count(on_sale=len(page["items"]), sales=len(page["sold"]), gone=len(gone))
    print(f"the page has {len(page['items'])} items on sale and {len(page['sold'])} sales, read {page['read_at']}. {len(gone)} from the last check are no longer listed.")
    refresh_money()
    try:   # after the margins of error, which hold the new sales against our prices
        new = outcomes.file_misses()
        print("what we said beside what happened: python tools/outcomes.py" + (f". New tool gaps, because we keep missing: {', '.join(new)}" if new else ""))
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print(f"WARNING: what we said wasn't held against what happened ({type(e).__name__}: {e}). Try python tools/outcomes.py misses", file=sys.stderr)
    print("Next: price what waits (db_list the page's `items`, state waiting) and tell the page with `my_listings.py advise`.")


BIG_CHANGE, FRESH_HOURS = 1 / 3, 6


def big_change(page: dict, item_id: str, price: dict, base: str, search: str | None, changed: str | None) -> str:
    """What to add to the reason for a price more than a third away from the last one told (or the ask, when none was). Stops without a search for the item's kind
    of the last hours and what moved the price. On 2026-12-31 two staffs went from about 120 to 80 and 90 and back to 140 and 170 in one evening, on saved asks alone."""
    book, item = Book(), next((i for i in page["items"] if i["id"] == item_id), {})
    last = (page["advice"].get(item_id) or item).get("price")
    was, now = divines({"price": last}, book), divines({"price": price}, book)
    if not was or not now or max(was, now) < 1 or abs(now / was - 1) <= BIG_CHANGE:   # under a divine it isn't worth a search
        return ""
    if not search or not changed:
        raise SystemExit(f"{price['text']} is more than a third away from the last price, {last['text']}. Search for close matches first (governance/trade-access.md), "
                         "then add --search <visit id, or browsed> --changed \"<why the price moved since then>\"")
    import listings
    source = search if search == "browsed" else f"visit-{search}"
    seen = [r["time"] for r in listings.saved_rows() if r["source"] == source and r["state"] == "listed" and (not base or sold_items.kind(r["base"]) == sold_items.kind(base))]
    if not seen:
        raise SystemExit(f"no saved listings of {base or 'anything'} or its kind from {source!r}: `listings.py add <its file> --source visit-<id>`. A search that found nothing is no match: widen it")
    if (age := datetime.now(timezone.utc) - when(max(seen))) > timedelta(hours=FRESH_HOURS):
        raise SystemExit(f"{source} is {age.total_seconds() / 3600:.0f} hours old, and a big change needs a search of the last {FRESH_HOURS}")
    return f". Changed from {last['text']}: {changed}"


DEAR_RUNE = 5.0   # divines: below this any buyer adds the rune


def augment_price(name: str, book: Book) -> float | None:
    """Divines for one rune, soul core or other augment: what it sold for in the last hours, or else the newest saved price."""
    import exchange_feed
    try:
        now = exchange_feed.get_exchange_prices([name])["items"].get(name)
    except (Exception, SystemExit):  # noqa: BLE001  no network, or the feed doesn't know it
        now = None
    saved = (f"{kind}/{name}".lower() for kind in ("runes", "soul-cores", "idols", "abyssal-bones"))
    return now["divine"] if now else next((book.rows[k]["divine"] for k in saved if k in book.rows), None)


def floor_of(page: dict, item_id: str, book: Book) -> float | None:
    """The least the owner takes for an item, in divines: a price of theirs, or what an augment costs now. None: they set none."""
    f = page.get("floors", {}).get(item_id)
    return None if not f else augment_price(f["of"], book) if f.get("of") else divines(f, book)


def dear_runes(base: str, mods: list[str], book: Book) -> list[dict]:
    """The runes, soul cores and other augments in an item that cost DEAR_RUNE divines or more: [{"name", "line", "div"}]. They can't be taken out again, so a price made
    without them compares the item with lesser ones. On 2027-01-01 a wand with one of 220 divines was told to drop to what the same wand asks without it.
    One of Aldur's Legacies has no price of its own on the exchange: it costs at least the Aldur's Legacy that made it."""
    import craft_rules
    import db
    data, hits = Path(__file__).resolve().parent.parent / "data", []
    shape = lambda t: re.sub(r"\d+(\.\d+)?", "#", t).strip().lower()   # noqa: E731
    worn = [m[2:] for m in mods if m.startswith("R:") and not m.startswith("R:Bonded")]
    row = next((b for b in db.rows(data / "item-bases" / "bases.jsonl") if b["name"] == base), None) if worn else None
    fits = [] if not row else [r for r in db.rows(data / "item-mods" / "socketables.md") if craft_rules.socket_fits(r["Target"], row["item_class"], row["class_name"])]
    for line in worn:
        same = [r for r in fits if line.lower() in r["Grants"].lower()] or [r for r in fits if shape(line) in shape(r["Grants"])]
        for r in same:
            name = "Aldur's Legacy" if "Aldur's Legacy" in r["Limit"] else r["Socketable"]
            div = augment_price(name, book)
            if div and div >= DEAR_RUNE:
                hits.append({"name": r["Socketable"], "line": line, "div": div})
    return hits


def one_item(page: dict, which: str) -> str:
    """The id of the one item `which` names."""
    hits = [i["id"] for i in page["items"] if which == i["id"]] or [i["id"] for i in page["items"] if which.lower() in f"{i.get('name', '')} {i['base']} {i['price']['text']}".lower()]
    if not hits and re.fullmatch(r"i[0-9a-z]{5,14}", which):
        hits = [which]  # an item only the page knows
    if len(hits) != 1:
        raise SystemExit(f"{len(hits)} items match {which!r}: use an id from `my_listings.py now`, or from the page's `items` collection")
    return hits[0]


def cmd_floor(a) -> None:
    page, book = on_page(), Book()
    key = one_item(page, a.which)
    least = {"price": money(a.least)} if AMOUNT.match(a.least) else {"of": a.least}
    page.setdefault("floors", {})[key] = {**least, "said": a.said, "at": stamp(datetime.now(timezone.utc))}
    div = floor_of(page, key, book)
    if not div:
        raise SystemExit(f"no price for {a.least!r}: give an amount like \"200 divine\", or an augment by its exact name (`exchange_feed.py now \"<name>\"`)")
    said = divines(page["advice"].get(key, {}), book)
    if said is not None and said < div:
        del page["advice"][key]
    keep_page(page)
    print(f"{key} sells for {a.least} or more, {div:.1f} div now. No advice goes below it" + (", and the lower advice it had is gone" if said is not None and said < div else ""))


def cmd_advise(a) -> None:
    if money(a.price)["amount"] % 1:
        raise SystemExit(f"{a.price!r}: the game takes only whole numbers, so give it in chaos or exalted (`exchange_feed.py now \"Chaos Orb\"`)")
    page = on_page()
    if not page:
        raise SystemExit("no check on the page yet")
    hits = [one_item(page, a.which)]
    least, asked = floor_of(page, hits[0], Book()), divines({"price": money(a.price)}, Book())
    if least and asked and asked < least:
        raise SystemExit(f"the owner takes no less than {least:.1f} div for it (\"{page['floors'][hits[0]]['said']}\"): advise that or more, or nothing")
    item = next((i for i in page["items"] if i["id"] == hits[0]), {})
    base = item.get("base", "")
    left_out = [f"{d['name']} (\"{d['line']}\", about {d['div']:.0f} div alone)" for d in dear_runes(base, item.get("mods", []), Book()) if d["name"].lower() not in f"{a.why} {a.changed}".lower()]
    if left_out:
        raise SystemExit(f"{base} holds {', '.join(left_out)}, which can't be taken out, and the reason doesn't name it. Search for the same item with that line, and say in --why what those ask, or that none is listed")
    why = a.why + big_change(page, hits[0], money(a.price), base, a.search, a.changed)
    page["advice"][hits[0]] = {"price": money(a.price), "why": why, "at": stamp(datetime.now(timezone.utc)), **({"after": stamp(when(a.after))} if a.after else {})}
    keep_page(page)
    print(f"the page shows {a.price} beside {hits[0]}" + (f" from {a.after}" if a.after else ""))


def own_sales() -> list[dict]:
    """The owner's rare sales as price_match compares items, each with "div", "at" and "name"."""
    book, out = Book(), []
    for r in sold_items.saved():
        item = price_error.item_of(r["base"], r["mods"], {**(r.get("stats") or sold_items.worked_out(r["base"], r["mods"])), "corrupted": float(bool(r["corrupted"]))})
        div = sold_items.in_divines(r["price"], when(r["time"]), book)
        if item and div:
            out.append({**item, "div": div, "at": r["time"][:16] + "Z", "name": r["name"]})
    return out


def get_own_listing_values(which: str = "") -> list[dict]:
    """Every item of the last read of the owner's listings (or those with `which` in their name or base), the dearest ask first: {"id", "name", "base", "kind", "ask", "ask_div",
    "hours_at_price", "days_up", "estimate", "low", "high", "confidence" (item_value.py's own answer), "within_a_day": what such an item sells for within a day, "like_sold":
    the owner's nearest sales with the same key lines [{"div", "at", "name"}], "not_priced": why there is no estimate}. All in divines. It only sets facts side by side."""
    import item_value
    import listings
    import price_match
    page, book, out = on_page(), Book(), []
    read, sales = when(page["read_at"]) if page else None, None
    for i in page.get("items", []):
        if which.lower() not in f"{i.get('name', '')} {i['base']}".lower():
            continue
        row = {"id": i["id"], "name": i.get("name") or "", "base": i["base"], "kind": sold_items.kind(i["base"]), "ask": i["price"]["text"], "ask_div": divines(i, book),
               "hours_at_price": round((read - when(i["prices"][-1]["at"])).total_seconds() / 3600), "days_up": round((read - when(i["first"])).total_seconds() / 86400, 1),
               "estimate": None, "low": None, "high": None, "confidence": "", "within_a_day": None, "like_sold": [], "not_priced": ""}
        out.append(row)
        stats = price_error.numbers(i.get("stats") or "")
        item = price_error.item_of(i["base"], i["mods"], stats)
        if not item:
            row["not_priced"] = "tablets, jewels, uniques and plain items aren't priced this way"
            continue
        said = item_value.value({"base": item["base"], "mods": i["mods"], "corrupted": bool(stats.get("corrupted"))}, price_match.features(listings.own_mods(i["mods"]), stats))
        if said["price"]:
            row |= {"estimate": said["price"]["divine"], "low": said["price"]["low"], "high": said["price"]["high"], "confidence": said["price"]["confidence"]}
        else:
            row["not_priced"] = "too few saved listings like it"
        row["within_a_day"] = said["sales"] and said["sales"]["divine"]
        sales = own_sales() if sales is None else sales
        near = price_match.match(item, [s for s in sales if s["pool"] == item["pool"]], item_value.line_worth())["near"]
        row["like_sold"] = [{k: s[k] for k in ("div", "at", "name")} for s in near[:3]]
    return sorted(out, key=lambda r: -(r["ask_div"] or 0))


def cmd_values(a) -> None:
    rows = get_own_listing_values(a.which)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    if not rows:
        print("no such item in the last read of the listings")
        return
    n = lambda x: "-" if x is None else f"{x:,.2f}" if x < 10 else f"{x:,.0f}"   # noqa: E731
    print(f"{'asks':>8} {'hours':>6} {'days':>5}  {'as typed':>12} {'estimate':>8} {'range':>15} {'sure':>9} {'in a day':>9}   item; what the owner's like ones sold for")
    for r in rows:
        like = ", ".join(f"{n(s['div'])} on {s['at'][:10]}" for s in r["like_sold"]) or ("" if r["not_priced"] else "none like it sold")
        span = f"{n(r['low'])} to {n(r['high'])}" if r["estimate"] else ""
        print(f"{n(r['ask_div']):>8} {r['hours_at_price']:>6} {r['days_up']:>5}  {r['ask']:>12} {n(r['estimate']):>8} {span:>15} {r['confidence']:>9} {n(r['within_a_day']):>9}   {r['name']} {r['base']}; {r['not_priced'] or like}")
    print(f"Divines. hours: at this price; days: for sale. As read {on_page()['read_at']}. The estimate is item_value.py's, from asks; \"in a day\" is what our prices came to on the owner's own sales.")


def cmd_now(a) -> None:
    page, book = on_page(), Book()
    for i in page.get("items", []):
        said = page["advice"].get(i["id"])
        holds = "".join(f"  HOLDS {d['name']}, {d['div']:.0f} div alone" for d in dear_runes(i["base"], i.get("mods", []), book))
        least = floor_of(page, i["id"], book)
        holds += f"  FLOOR {page['floors'][i['id']].get('of') or 'theirs'}, {least:.1f} div now: never advise less" if least else ""
        print(f"{i['id']}  {i['price']['text']:12} {i.get('name', '')} {i['base']}, item level {i['ilvl']}, since {i['prices'][-1]['at']}{holds}" + (f"  ADVICE {said['price']['text']}: {said['why']}" if said else ""))
    for k in page.get("advice", {}):
        if not k.startswith("live-"):
            print(f"{k}  waiting for a price  ADVICE {page['advice'][k]['price']['text']}")
    print(f"{len(page.get('items', []))} items, {len(page.get('sold', []))} sales, read {page.get('read_at', 'never')}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("save"); p.add_argument("file"); p.set_defaults(f=cmd_save)
    p = sub.add_parser("show"); p.add_argument("--state", choices=[*STATES, "all"], help="listed, unless --crafts is given"); p.add_argument("--crafts", action="store_true"); p.set_defaults(f=cmd_show)
    p = sub.add_parser("item"); p.add_argument("which"); p.set_defaults(f=cmd_item)
    p = sub.add_parser("check"); p.add_argument("file"); p.set_defaults(f=cmd_check)
    p = sub.add_parser("advise"); p.add_argument("which"); p.add_argument("price"); p.add_argument("--why", required=True); p.add_argument("--after", help="show it from this time on, UTC"); p.add_argument("--search", help="for a change of more than a third: the visit that searched for close matches, or 'browsed' for ones the owner looked at"); p.add_argument("--changed", help="why the price moved that much"); p.set_defaults(f=cmd_advise)
    p = sub.add_parser("floor"); p.add_argument("which"); p.add_argument("least"); p.add_argument("--said", required=True, help="the owner's words"); p.set_defaults(f=cmd_floor)
    p = sub.add_parser("values"); p.add_argument("which", nargs="?", default="", help="part of a name or base"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_values)
    p = sub.add_parser("now"); p.set_defaults(f=cmd_now)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
