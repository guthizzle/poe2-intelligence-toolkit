#!/usr/bin/env python3
"""Writes the saved crafts out for the Crafts section of the owner's app, because a page can't open a database itself.

  python tools/craft_page.py       write app/crafts.json.gz again (tools/craft.py find and tried do it too)
  python tools/craft_page.py --preview <craft id> ... --out <file.json.gz>    the same for crafts nobody has passed yet, for those who read the page before it is shown

The file is made from craft_run and the tables beside it, and from craft_try. Nothing is written there by hand, and nothing reads it back: an agent asks
tools/craft.py or get_crafts. A line of a place is [text, side, how it was made, locked, the least it may be to count, or empty when it doesn't help, and what it counts as]. Fields: `crafts` (as `craft.py best` ranks them, each with `buy`, `places` and `rests`) and `tries` (what real ones brought).
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft  # noqa: E402
import craft_buyers  # noqa: E402
import craft_links  # noqa: E402
import craft_rules  # noqa: E402
import craft_market as market  # noqa: E402
import listings  # noqa: E402
import metrics  # noqa: E402
import paths  # noqa: E402
import prices  # noqa: E402
import trade_link  # noqa: E402
import value_model  # noqa: E402

FILE = "app", "crafts.json.gz"
MOST = 60          # crafts in the file
SAFE = 0.5         # the most to pay leaves this much of the profit
KEEP = {"id": "craft", "name": "name", "base": "base", "rarity": "start_rarity", "level": "item_level", "cost": "start_cost", "listed": "start_listed", "seen": "start_seen", "profit": "profit", "sure": "sure", "middle": "typical",
        "loses": "loses", "spent": "spent", "bad": "spent_bad", "pool": "buyers_pool", "sells": "sells_day", "day": "sure_day", "proof": "proof", "priced": "priced_at", "at": "at"}


def asked(div: float, chaos: float) -> dict:
    """A price as the game takes it: a whole number of one currency, never more than div."""
    return {"amount": math.floor(div), "unit": "divine"} if div >= 3 else {"amount": max(math.floor(div / chaos), 1), "unit": "chaos"} if div >= chaos else {"amount": 1, "unit": "exalted"}


def least(line: dict) -> str:
    """The line as a search asks for it: the low end of what counts as good, or nine tenths of the example's roll."""
    if "to Level of" in line["text"]:   # a level more or less is another item
        return line["text"]
    if line["good"].endswith(" or better"):
        return re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", line["good"][:-len(" or better")])
    return re.sub(r"\d+(?:\.\d+)?", lambda m: str(math.floor(float(m[0]) * 0.9)), line["text"])


def buy(r: dict, chaos: float) -> dict:
    """What to look for, the most to pay, and the search with both filled in. link is None where the trade site has no such line."""
    first, most = r["places"][0], asked(r["start_cost"] + SAFE * max(r["sure"], 0), chaos)
    want = [x for x in first["lines"] if x["good"]]
    args = [*(["--category", craft_links.category(r["base"])] if anywhere(r) else [r["base"]]), "--rarity", r["start_rarity"], "--filter", f"ilvl={r['item_level']}", "--max-price", f"{most['amount']} {most['unit']}"]
    for x in want:
        for text in re.split(r" / |\n", least(x)):
            args += ["--mod", ("fractured: " if x["locked"] else "") + text]
    if r["start_rarity"] == "rare":   # how many lines of each side it holds decides what every step can hit
        for side in ("prefix", "suffix"):
            n = sum(x["side"] == side for x in first["lines"])
            args += ["--mod", f"# {side.title()} Modifiers :: {n}:{n}"]
    for word, name in (("fractured", "fractured_item"), ("desecrated", "desecrated"), ("crafted", "crafted")):
        if word in craft.free_of(r):
            args += ["--filter", f"{name}=no"]
    try:
        a = trade_link.parser().parse_args(args)
        a.league = trade_link.default_league()
        link = trade_link.link(trade_link.build(a)[0], a.league)
    except (trade_link.NotFound, OSError):
        link = None
    return {"most": most, "want": [least(x).replace("\n", " / ") + (" (locked)" if x["locked"] else "") for x in want], "rest": craft.rest_of(r), "none": craft.free_of(r), "any": anywhere(r), "link": link}


FIXED = "Adds its own fixed line. A magic item becomes rare; a full one first loses a line, of the same side when that side is full"


def buyer(r: dict) -> str:
    """Who would wear what it ends as, in one sentence for the top of the page."""
    slot, sold = value_model.slot(r["pool"]), [p for p in r["places"] if not p["use"] and p["role"] == "sell"]
    if not sold:
        return ""
    own = [x["text"] for x in max(sold, key=lambda p: p["met"] * p["sells"])["lines"] if x["good"]]
    want, read = craft_buyers.kinds(own), craft_buyers.worn(slot)
    like = [i for i in read if len(want & i["kinds"]) == len(want)] or [i for i in read if 3 * len(want & i["kinds"]) >= 2 * len(want)]
    if not like:
        said = "No top player whose gear was read wears one like it, so who buys it is a guess from what is listed."
    else:
        full = len(want & like[0]["kinds"]) == len(want)
        said = f"{len(like)} of the {len(read)} top players whose gear was read wear" + ("s" if len(like) == 1 else "") + f" one with {'all' if full else 'most'} of these lines, such as " + " and ".join(f"{i['who']} ({i['ascendancy']}, {i['skill'] or 'main skill not shown'})" for i in like[:2]) + "."
    mine = next((b["says"] for b in r["basis"] if b["what"] == "own sales of what is aimed at"), "")
    if got := re.match(r"(\d+), on any base.*?: ([\d.]+) to ([\d.]+) divines, ([\d.]+) in the middle", mine):
        said += f" You sold {got[1]} like it for {got[2]} to {got[3]} div, {got[4]} in the middle."
    return said


def anywhere(r: dict) -> bool:
    """Whether the start was priced from other bases of its slot: then any of them will do, and the search asks for the slot."""
    return any(b["what"] == "start price" and "on other bases" in b["says"] for b in r["basis"])


def tells() -> dict[str, str]:
    """What each material and omen does, in the words of the crafting tables."""
    con = craft_rules.tables()
    return {n: t for n, t in [*con.execute("select name, effect from craft_material"), *con.execute("select name, effect from craft_omen"),
                              *((n, f"Goes into a rune socket; a rune already there is lost, and without a socket an Artificer's Orb comes first. From then on new lines can also be {o} ones") for n, o in con.execute("select rune, opens from craft_opener"))]}


def place(p: dict) -> dict:
    out = {"n": p["n"], "lines": [[x["text"].replace("\n", " / "), x["side"], x["made"], x["locked"], least(x).replace("\n", " / ") if x["good"] else "", x["good"]] for x in p["lines"]], "role": p["role"], "met": p["met"], "worth": p["worth"], "sells": p["sells"]}
    return out | ({"use": p["use"], "omens": p["omens"], "marks": p["marks"], "cost": p["cost"], "to": p["to"], "times": round(p.get("times", 1), 1)} if p["use"] else {})


def page(rows: list[dict], tries: list[dict], chaos: float) -> dict:
    crafts = []
    for r in rows:
        r = craft.route(r["craft"]) | {k: r[k] for k in ("sure", "sure_day")}
        often = craft.rounds(r["places"])
        for p in r["places"]:
            p["times"] = often.get(p["n"], 1)
        crafts.append({k: r[v] for k, v in KEEP.items()} | {"buyer": buyer(r), "buy": buy(r, chaos), "places": [place(p) for p in r["places"]], "rests": [[b["what"], b["basis"], b["says"]] for b in r["basis"] if b["what"] != "who wears one like it"]})
    says, used = tells(), {x for c in crafts for p in c["places"] if p.get("use") for x in (p["use"], *p["omens"])}
    return {"tells": {n: says.get(n) or (FIXED if re.search("Essence|Alloy|Liquid", n) else "") for n in used if n != "Reveal"}, "made": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "chaos": chaos, "crafts": crafts, "tries": tries}


def packed(made: dict) -> bytes:
    return gzip.compress(json.dumps(made, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)


def write() -> Path:
    with metrics.step("write the app's crafts"):
        made = page(craft.best(most=MOST), craft.tries(), prices.Book().rate("c"))
        path = paths.private(*FILE)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(packed(made))
    metrics.count(crafts=len(made["crafts"]))
    return path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--preview", nargs="+", metavar="CRAFT", help="crafts that wait for their readers")
    p.add_argument("--out", type=Path, help="where --preview goes; never the app's own file")
    a = p.parse_args()
    if a.preview:
        if not a.out:
            raise SystemExit("--preview needs --out")
        rows = [r for r in craft.best(most=10_000, state="any") if r["craft"] in a.preview]
        a.out.write_bytes(packed(page(rows, [], prices.Book().rate("c"))))
        print(f"{a.out}: {len(rows)} crafts")
        return 0
    path = write()
    print(f"{path}: {path.stat().st_size / 1000:.0f} KB")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
