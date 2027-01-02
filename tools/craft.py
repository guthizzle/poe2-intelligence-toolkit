#!/usr/bin/env python3
"""What to craft, how, and what to do with the item in front of you. Worked out from the game's rules, weights and saved prices; no list of crafts is read.

  python tools/craft.py find "<base>" [--bank 50]        invent routes for this base, test them on prices they never saw, save the best
  python tools/craft.py find "<base>" --want "+2 to Level of all Projectile Skills" --any "Adds 13 to 20 Fire Damage" --any ... --least 2      the way to an item you name
  python tools/craft.py find "<base>" --total "400 Energy Shield" [--total "60 Elemental Resistance"]      the same for what its lines come to together
  python tools/craft.py find "Emerald" --want ... --sells 8 --start white --start-cost 0.01      jewels, and bases without saved listings: you say what a finished one sells for
  python tools/craft.py find "<base>" --want ... --own      a piece you keep: what it costs until one is finished, failures sold and begun again
  python tools/craft.py best [--bank 50] [--slot staff]  the newest saved routes that this money can carry through bad luck, most profit a craft first, with how long each is
  python tools/craft.py show <craft id>                  one route: what to buy, each step, what to do after every miss, what it rests on
  python tools/craft.py batch <craft id>              how many of it to make at once, from what is on sale and how fast it sells, and what the usual batch makes; <id>:3 <id>:2 one shopping list for so many
  python tools/craft.py next <item.txt> [--paid 12]      an item copied in game (or - for stdin): go on, change course or sell it now
  python tools/craft.py fracture <item.txt> [--want ...]  can this item get a locked line, with what odds, and is it worth the money?
  python tools/craft.py vaal <item.txt> [--sacrifice]    what a Vaal Orb makes of it, result by result, and an Orb of Sacrifice after that
  python tools/craft.py withdraw <run or craft id> --why ...   a saved craft rests on something wrong: no list shows it again
  python tools/craft.py review <craft id> [--part craft --reviewer <name> --verdict pass --why ...]   what a separate reader gets, and saving what it said: only passed crafts are offered
  python tools/craft.py by-hand "<base>" ...             save a craft the finder can't work out yet: you give the chances, the tool the costs and the odds of the whole
  python tools/craft.py tried <craft id> --spent 14 --ended sold --brought 40 [--item <id of the sale>]     save a real try
  python tools/craft.py record                           how the real tries went beside what was worked out

A route's steps branch: at every point it says whether to go on, change course, sell or salvage, whichever is worth most from there. A miss counts for what it still
brings. Every number says what it rests on: own sales, market data, community weights or an assumption. "unproven" means no own sale of that base backs it.
Runs are saved in the records database (craft_run and the tables beside it); nothing here is written by hand. How: tools/route_finder.py. Stdlib only.
"""
from __future__ import annotations

import argparse
import itertools
import math
import re
import random
import secrets
import statistics
import subprocess
import sys
import threading
import time
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import craft_buyers
import craft_batch
import craft_market as market
import craft_plan
import craft_rules
import craft_sim
import craft_vaal
import item_value
import listings
import metrics
import paths
import records
import route_finder
import value_model

ENDS = ("sold", "kept", "salvaged", "bricked", "listed")
BUYERS = 100       # wearers of level 95 and more, of whom a few look for a better one on any day: a judgement. The owner called a craft worn by about 300 a narrow one (2026-12-30)
FRESH = 3          # days after which a run's prices are called old
PLENTY = 4         # a day: more than one crafter makes, so more buyers add nothing
SAVED = 2          # routes saved from one search
SLOTS = {"staff": "quarterstaves", "amulet": "amulets", "ring": "rings", "belt": "belts"}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"\d+% (?=increased)|(?<!\+)\b\d+(?:\.\d+)?\b", "", text.lower())).strip("-")


def craft_id(base: str, start: dict, aim: str = "") -> str:
    """The lasting id: base, rarity and the start's lines without their rolls, and what is aimed at. Skill levels keep their number."""
    own = sorted(re.sub(r"\s+", " ", x["text"].replace("\n", " ")) + (" locked" if x.get("locked") else "") for x in start["lines"])
    word = lambda t: slug(t.replace("+", "plus ") if "to Level of" not in t else t.replace("+", "p"))  # noqa: E731
    wanted = aim.removeprefix(route_finder.KEEP)
    return "--".join([slug(base), start["rarity"], *map(word, own)])[:150] + (f"--for-{word(wanted.split('; ')[0]).strip('-')[:60]}-{zlib.crc32(aim.encode()) % 65536:04x}" if aim else "")


def named(base: str, start: dict, aim: str = "") -> str:
    """A few words: what it is for, and the start's line that sets it apart. The whole start is in the row beside it."""
    def brief(text: str) -> str:
        lead = re.match(r"\+?\d+%? (?=to )", text)
        line = re.sub(r"^#%? (increased |to )?(level of (all )?)?|adds # to # ", "", market.shape(text)).replace("|", " / ")
        return (lead[0].strip() + " " if lead and "Level of" in text else "") + line
    aim = aim.removeprefix(route_finder.KEEP)
    own = sorted(start["lines"], key=lambda x: (not x.get("locked"), "to Level of" not in x["text"]))
    begin = f"{'white' if start['rarity'] == 'normal' else start['rarity']} one" + (f" with {brief(own[0]['text'])}" + (" locked" if own[0].get("locked") else "") + (f" and {len(own) - 1} more" if own[1:] else "") if own else "")
    return base + (f" for {brief(aim.split('; ')[0])}" if aim else "") + f", from a {begin}"


def bought(start: dict) -> str:
    """The start's lines in words, with the runes in it that open more ways."""
    return "; ".join([x["text"].replace("\n", " / ") + (" (locked)" if x.get("locked") else "") for x in start["lines"]] + ([f"socketed: {', '.join(start['runes'])}"] if start.get("runes") else []))


def row_of(f: route_finder.Finder, r: dict, bank: float, account: str, now: datetime) -> dict:
    """One judged plan as a row of craft_run and the rows beside it."""
    s, (sells, *_) = r["start"], market.pace(f.sales_made, f.base)
    aim = str(f.aim) if f.aim else ""
    craft = craft_id(f.base, s, aim)
    run = f"{craft}@{now:%Y%m%dT%H%M%S}"
    mine = max(sum(1 for x in f.known if str(x["id"]) in f.sold and x["base"] == f.base), len(f.sold_like_it()) if f.aim else 0)
    looked = {x["time"].date() for x in f.rows if x["base"] == f.base and market.rarity(market.lines(x, f.pairs)) == s["rarity"]}   # days somebody looked for such starts: one look found four swords, and "0.14 a day come up" was told for them
    offered = s["listed"] / min(max(len(looked), 1), 7) if s["listed"] else math.inf
    number = {p["key"]: n for n, p in enumerate(r["plan"], 1)}
    out = {"id": run, "craft": craft, "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "name": named(f.base, s | {"lines": [{"text": x[0], "locked": x[3]} for x in r["plan"][0]["item"]["lines"] if x[4] != "x"]} if r["plan"] else s, aim), "aim": aim, "base": f.base, "pool": f.pool, "item_level": max((m["level"] for m in f.lines if m["src"] == "roll" and m["level"] <= (s.get("ilvl") or f.level)), default=1), "account": account, "bank": bank,
           "start": bought(s), "start_rarity": s["rarity"], "start_cost": s["cost"],
           "start_most": s["cost"] + r["profit"], "start_listed": s["listed"], "start_seen": s["seen"], "tries": sum(r["ends"].values()), "profit": r["profit"], "error": r["error"], "typical": r["typical"], "loses": r["loses"],
           "promised": r["promised"], "spent": r["spent"], "spent_bad": r["spent_bad"], "spent_worst": r["spent_worst"], "lost_bad": r["lost_bad"], "brings": r["brings"], "uses": r["uses"],
           "proof": "sales" if mine >= 5 else "market" if r["backed"] >= 0.5 else "guess", "backed": r["backed"], "buyers_pool": {"one": "one-hand weapons"}.get(value_model.slot(f.pool), value_model.slot(f.pool)), "buyers_day": None, "sells_day": sells,
           "profit_day": r["profit"] * min(sells, offered, PLENTY), "priced_at": f"{f.priced_at:%Y-%m-%dT%H:%MZ}", "game_version": "1.0.1",
           **{k: r.get(k) for k in ("finish", "finish_error", "finish_paid", "finish_typical", "finish_bad", "finish_starts")},
           "places": [], "omens": [], "lines": [], "leads": [], "basis": basis(f, r, mine)}
    out = {k: round(v, 4) if isinstance(v, float) and math.isfinite(v) else v for k, v in out.items()}
    for n, p in enumerate(r["plan"], 1):
        do = p["do"] or {}
        out["places"].append({"n": n, "looks": p["looks"], "role": p["role"], "use": do.get("use"), "marks": marked(do.get("mark"), p["item"]["lines"]), "cost": do.get("cost"), "met": round(p["met"], 4), "worth": round(p["worth"], 3), "sells": round(p["sells"], 3), **market.strength(p["item"] if n > 1 else p["item"].get("bare", p["item"]))})
        out["omens"] += [{"n": n, "omen": o} for o in do.get("omens", ())]
        out["lines"] += [{"n": n, "at_line": k, "text": x[0], "side": x[1], "made": x[2], "locked": int(x[3]), "good": f.found["names"].get(f"{x[4]}/{x[1]}") or f.found["names"].get(x[4], "")} for k, x in enumerate(p["item"]["lines"], 1)]
        rare = sum(q for k, q in p["to"] if k not in number)
        out["leads"] += [{"n": n, "to_n": number[k], "chance": round(q, 5)} for k, q in p["to"] if k in number] + ([{"n": n, "to_n": None, "chance": round(rare, 5)}] if rare > 1e-4 else [])
    return out | {"faults": "; ".join(craft_buyers.faults(out, f.slot, sum(f.places.values()))) if not (f.aim and f.aim.own) else ""}


def marked(mark: str | None, lines: list[list]) -> str | None:
    """The line a forgemark goes on, in words. A worthless one is only an example: your item has another in its place."""
    if not mark:
        return None
    side = {text: (x[1], x[4]) for x in lines for text in [x[0]]}
    out = Counter(f"“{m}”" if side.get(m, ("", ""))[1] != "x" else side[m][0] for m in mark.split("” and “"))
    return " and ".join(m if m[0] == "“" else f"{'any' if n == 1 else n} {m}{'' if n == 1 else 'es'} you don't need" for m, n in out.items())


def rest_of(r: dict) -> str:
    """What else the start has to hold, by side: any lines do, but how many there are decides what each step can hit."""
    first = [x for x in r["places"][0]["lines"] if not x["good"]] if r["places"] else []
    n, stuck = Counter(x["side"] for x in first), Counter(x["side"] for x in first if x["locked"])   # one that can't be removed keeps a place shut, and the steps count on that
    return " and ".join(f"{k} other {s}{'es' if k > 1 else ''}" + (f" ({'all' if stuck[s] == k > 1 else stuck[s] if k > 1 else 'it is'} fractured)" if stuck[s] else "") for s, k in sorted(n.items()))


def free_of(r: dict) -> list[str]:
    """What the start may not hold, as it stops steps: a kind of line the one worked out with doesn't have."""
    has = {k for p in r["places"][:1] for x in p["lines"] for k in (("locked" if x["locked"] else ""), x["made"])}
    new = {re.sub(r"[\d.]+", "#", x["text"]) for p in r["places"][1:] for x in p["lines"] if x["good"] and market.HITS.search(x["text"])} if r.get("any_hits") else set()   # an item can't have one kind of damage line twice
    return [] if r["start_rarity"] != "rare" else [*(f"“{x}”" for x in sorted(new)), *(w for k, w in (("locked", "fractured"), ("abyss", "desecrated"), ("craft", "crafted")) if k not in has)]


def basis(f: route_finder.Finder, r: dict, mine: int) -> list[dict]:
    known = [m for m in f.lines if m["src"] == "roll"]
    share = sum("weight" in m for m in known) / (len(known) or 1)
    s, day = r["start"], f"{f.priced_at:%Y-%m-%dT%H:%MZ}"
    rows = [("start price", "market" if s["listed"] else "assumed", s["why"], "listing_seen", s["seen"]),
            ("sale price", "assumed", "you keep it. " + ("As asked for, a failure" if f.aim.no_sales else "Too few saved listings to price a failure, so it") + " counts as worth nothing", "listing_seen", day) if f.stated and f.aim.own else
            ("sale price", "assumed", f"{f.aim.sells:g} divines for a finished one, as whoever asked for this said; anything unfinished counts as worth nothing", "listing_seen", day) if f.stated else
            ("sale price", "sales" if mine >= 5 else "market", f"{f.own} saved listings of {f.base}, {sum(b['base'] == f.base for b in f.sales_made)} own sales of this base, whatever was on it. {market.sure(f.base)['words']}", "listing_seen, own_sale", day),
            ("dearer than anything listed", "assumed", f"{1 - r['backed']:.0%} of the income comes from items better than any saved listing, priced at most at the second dearest ask they beat", "listing_seen", day),
            ("odds", "community" if share > 0.5 else "assumed", f"{share:.0%} of the lines this base rolls have a community weight" + ("" if share > 0.99 else "; the rest are borrowed from a similar type or taken as ordinary"), "craft_weight", None),
            ("materials", "market", "what they sold for on the exchange, with the gold fee where it is known at 2 divines a million", "price, craft_material", f.cost_at),
            ("how fast it sells", *market.pace(f.sales_made, f.base)[1:], "own_sale", day)]
    if f.aim and f.aim.own:
        rows = [x for x in rows if x[0] not in ("dearer than anything listed", "how fast it sells")]
    if compared := other_ways(r):
        rows.append((OTHER, "worked out", compared, None, None))
    rows += beside(f, r) + rolled(r) + orders(r)
    if any("% quality, so that +3 counts as +4" in (p["looks"] or "") for p in r["plan"]):
        rows.append(("how many catalysts", "assumed", "nobody has published how much quality one adds on an amulet of item level 75 or more. About 1% each, from two guides that say a higher item level gets less. The craft stands or falls with it: use one on such an amulet and read its quality before buying the rest", None, None))
    if f.aim and f.aim.left_out:
        rows.append(("what was left out on purpose", "assumed", f.aim.left_out, None, None))
    if f.aim and f.aim.own:
        rows.append(("what finishing one is worth", "worked out", f"{f.aim.sells:.3g} divines, the cost of this plan itself: dearer steps than that are beaten by starting over. A failure is counted at " + ("nothing" if f.stated else "what it sells for, or never sold it costs what is said above") + f". For a real item: python tools/craft.py next <item> {f.aim.args()}", None, None))
        rows.append(("buying one instead", "market", f"{len(f.rivals)} saved listings already are what is wanted" + (f", from {f.rivals[0]:.3g} divines" if f.rivals else ""), "listing_seen", day))
    if f.aim and (got := f.sold_like_it()):
        paid = f.own_middle() if not f.aim.sells else None
        rows.append(("own sales of what is aimed at", "sales", like_it(got) + (f". A finished one counts as {paid:.3g}: " + ("that middle" if not f.alike[1:2] or paid < f.alike[1] else f"what the second cheapest of {len(f.alike)} saved listings like it asks, on any base of the slot") if paid else ""), "own_sale", day))
    if not (f.aim and f.aim.own) and (top := max((p for p in r["plan"] if p["role"] == "sell"), key=lambda p: p["met"] * p["sells"], default=None)):
        own = [x[0] for x in top["item"]["lines"] if x[4] != "x"]
        who, has, lacks = craft_buyers.wearer(f.slot, own)
        rows.append(("who wears one like it", "worn" if who else "assumed", (f"{who}: has {', '.join(sorted(has)) or 'none of its lines'}" + (f"; not {', '.join(sorted(lacks))}" if lacks else "")) if who else "no top player read wears a rare in this slot", "worn_item", None))
    if not f.aim and (stop := room_left(f, r)):
        rows.append((STOPS, "market" if stop[1] else "assumed", stop[0], "listing_seen", day))
    if any(p["do"] and p["do"]["use"] == "Reveal" for p in r["plan"]):
        rows.append(("bone reveals", "counted", "one of three choices is always a bone's own line; the rest counted from recorded reveals, still few" + opened_by(f, r), "bone_reveal", None))
    done = max((p for p in r["plan"] if p["role"] == "sell" and p["item"]["ready"]), key=lambda p: p["met"] * p["sells"], default=None)
    if done and (last := last_step(f, {"rarity": done["item"]["rarity"], "runes": done["item"]["runes"], "sockets": 0, "lines": [{"text": t, "side": s, "made": m, "locked": k} for t, s, m, k, _ in done["item"]["lines"]]}, done["sells"])):
        rows.append(("a last step", "assumed", last, "listing_seen", day))
    return [dict(zip(("what", "basis", "says", "ref", "seen"), x)) for x in rows]


STOPS = "why it stops with room left"


def played_out(f: route_finder.Finder, r: dict) -> dict:
    """What the finder's plays of each step against its rivals said for this start."""
    return getattr(f, "besides", {}).get(f.starts.index(r["start"]), {}) if r["start"] in getattr(f, "starts", ()) else {}


def room_left(f: route_finder.Finder, r: dict) -> tuple[str, bool] | None:
    """For what sells most with a place still free: what going on would make of it, and what saved items as good and no fuller ask. The second value: both say that stopping is right."""
    ends = [p for p in r["plan"] if p["role"] == "sell"]
    top = max(ends, key=lambda p: p["met"] * p["sells"], default=None)
    if not top or not top["item"]["ready"] or len(top["item"]["lines"]) >= sum(f.places.values()):
        return None
    shown = top["item"]
    sides = played_out(f, r)
    played = next((sides[k] for k in top.get("same", [top["key"]]) if k in sides), None)
    if played and played["mine"] == "sell":   # both ways were played on the same real items, which says more than one example of each result
        return f"played on {route_finder.RIVALS} of them: going on with {played['use']} instead brings {plain(played['less'])} div less on average after its cost", played["less"] > 0
    on = f.engine("choices", key=top["key"], plan=f.plans[f.starts.index(r["start"])][1], most=1) if r["start"] in f.starts else []
    if not on:
        return "what one more random line would bring wasn't worked out for it, as it sells for much already", False
    best, goods = on[0], route_finder.good_of(shown)
    if best["worth"] >= top["sells"]:
        return f"going on ({best['use']}) would bring {best['worth']:.3g} after its cost instead of {top['sells']:.3g}: look further", False
    rows = [(x["div"], market.lines(x, f.pairs), x) for x in f.rows if not x["corrupted"]]
    rows = [x for x in rows if market.rarity(x[1]) == "rare" and len(x[1]) <= len(shown["lines"])]
    strong = lambda x: x["dps"][1] >= market.NEARLY * shown["dps"][1] if shown["dps"][1] else not goods - route_finder.good_of(x)  # noqa: E731
    level = lambda x: Counter({c: n for c, n in route_finder.good_of(x).items() if "." in str(c)})  # noqa: E731
    looks = f.engine.look([{"rarity": "rare", "lines": o, **market.socketed(x)} for _, o, x in rows]) if rows else []
    asks = sorted(d for (d, *_), x in zip(rows, looks) if strong(x) and not level(shown) - level(x))
    said = f"the best way on ({best['use']}) leaves {best['worth']:.3g} after its cost instead of {top['sells']:.3g}, since most lines it can add are worth nothing to a buyer. {len(asks)} saved items as good with as much room" + (f" ask {', '.join(plain(a) for a in asks[:4])}" if asks else "")
    return said, len(asks) >= 2 and asks[1] >= 0.8 * top["sells"]


OTHER = "other first steps"
BESIDE = "the other way at step"   # and the number of the place
ROLLED = "by its damage at 20% quality, place"   # and the number of the place
ORDER = "which line to take at a reveal, place"   # and the number of the place
KINDS = {"bone": "desecrating", "fracture": "fracturing", "exalt": "adding a line", "chaos": "swapping a line", "essence": "an essence", "alloy": "an alloy", "annul": "taking a line off", "reforge": "reforging", "basic": "a basic orb", "other": "anything else"}


def plain(n: float) -> str:
    """Three figures, and never 1.59e+03."""
    return f"{n:.0f}" if n >= 100 else f"{n:.3g}"


def beside(f: route_finder.Finder, r: dict) -> list[tuple]:
    """What the best other step would bring at the places a craft often comes to, both played out on the same real items."""
    out, sides = [], played_out(f, r)
    for n, p in enumerate(r["plan"], 1):
        got = next((sides[k] for k in p.get("same", [p["key"]]) if k in sides), None)
        if not got or not p["do"] or got["mine"].split("|")[0] != p["do"]["use"]:
            continue
        many = next((a[0].count("|") for a in got["all"] if a[0].split("|")[0] == got["use"] and a[0] != got["mine"]), 0) if got["use"] == p["do"]["use"] else 0
        other, sure = " with ".join([f"{got['use']} on {many} line{'s' * (many > 1)}" if many else got["use"], *([" and ".join(got["omens"])] if got["omens"] else [])]), got["less"] > 2 * got["error"]
        out.append((f"{BESIDE} {n}", "worked out", f"Tested against the next best step, {route_finder.RIVALS} items each: {other} instead " + (f"brings {got['less']:.2g} div less on average" if sure else f"brings {got['less']:.2g} div less on average, little enough to be chance" if got["less"] > 0 else "brings about the same after its cost") + ".", None, None))
    return out


def rolled(r: dict) -> list[tuple]:
    """What each finished place sells for by how much damage it rolled, where that matters."""
    return [(f"{ROLLED} {n}", "market", "; ".join(f"{dps} damage per second: {plain(brings)} div" for dps, brings in p["rolled"]), None, None) for n, p in enumerate(r["plan"], 1) if p.get("rolled")]


def orders(r: dict) -> list[tuple]:
    """What every line a reveal can show is worth, on items from the weakest to the strongest met there: "<line>: <damage per second>=<div> ...", "~" before one that counts for nothing."""
    return [(f"{ORDER} {n}", "worked out", " | ".join(("~" if none else "") + text.replace("\n", " / ") + ": " + " ".join(f"{dps:.0f}={plain(b)}" for dps, b in l) for text, none, l in o), None, None)
            for n, p in enumerate(r["plan"], 1) if (o := p.get("order"))]


def other_ways(r: dict) -> str:
    """What the best first step of each other kind makes a craft, as the owner wants desecrating and fracturing weighed on every one (2026-12-30)."""
    first = r["plan"][0] if r["plan"] else {}
    ways, cost = first.get("ways") or [], r["start"]["cost"]
    if len(ways) < 2 or not first.get("do"):
        return ""
    mine = " + ".join([first["do"]["use"], *first["do"]["omens"]])
    others = [w for w in ways if w["use"] != mine]
    said = [f"{KINDS[w['kind']]} ({w['use']}) {w['gives'] - cost:+.1f}" for w in others if w in others[:3] or w["kind"] in ("bone", "fracture")]
    missing = [f"{KINDS[k]} can't be done on it" for k in ("bone", "fracture") if k not in {w["kind"] for w in ways}]
    return f"div a craft with another first step, as far as each was searched, against {first['worth'] - cost:+.1f} with {mine}: " + "; ".join([*said, *missing])


def opened_by(f: route_finder.Finder, r: dict) -> str:
    """What the chance rests on for a line that only comes with a rune in the socket."""
    ends = {market.shape(x[0]) for p in r["plan"] if p["role"] == "sell" for x in p["item"]["lines"] if x[4] != "x"}
    ids = {m["id"] for m in f.lines if m["src"] not in ("roll", "abyss", "essence") and market.shape(m["text"]) in ends}
    return "".join(f". The rune's line has no published odds: {why}" for why in dict.fromkeys(w for i, w in craft_rules.tables().execute("select modifier_id, why from craft_opener_weight") if i in ids))


def save(rows: list[dict]) -> None:
    path = paths.private("crafts", "runs", f"{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{secrets.token_hex(3)}.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(records.json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


# --- reading ------------------------------------------------------------------------
def asked(query: str, args: tuple = ()) -> list[dict]:
    con = records.connect("craft-runs", "craft-tries", "craft-withdrawn", "craft-reviews")
    cur = con.execute(query, args)
    names = [c[0] for c in cur.description]
    return [dict(zip(names, r)) for r in cur]


# a quick search of a sweep doesn't put the full search of the same half day aside: it had a craft at 15 div that the full one had at 20, with a quarter of the places
FULL = "(select * from craft_run s where not exists (select 1 from craft_run p where p.craft = s.craft and p.tries > 2 * s.tries and p.at < s.at and julianday(s.at) - julianday(p.at) < 0.5))"
NEWEST = f"select * from craft_run r where at >= '{market.PRICED_SINCE}' and at = coalesce((select max(p.at) from craft_run p where p.craft = r.craft and julianday((select max(at) from craft_run where craft = r.craft)) - julianday(p.at) < 0.5 and p.id in (select run from craft_review group by run having sum(verdict = 'pass') >= 4 and not sum(verdict = 'fail'))), (select max(at) from {FULL} where craft = r.craft)) and id not in (select run from craft_withdrawn)"   # a withdrawn run is never shown, and no older one takes its place. One that all its readers passed isn't put aside for half a day by a newer one nobody read
CURRENT = NEWEST + " and (at = (select max(at) from craft_run where base = r.base and bank is r.bank and aim is r.aim) or (id in (select run from craft_review) and julianday((select max(at) from craft_run where base = r.base and bank is r.bank and aim is r.aim)) - julianday(at) < 0.5))"   # what the last search of the base didn't find again is out, unless readers judged it the same day: that search was from another start of the base


PASSED = {"craft": 2, "page": 2, "use": 1}   # readers of each part who have to pass a craft before it is offered; one newest "fail" keeps it back. use: one who only uses the page (review_causes.USE)
USED_SINCE = "2027-01-01T21"      # pages read before then passed without that reader, and stay passed


def reviewed(run: str) -> str:
    """"passed", "page" (the craft itself is passed, what the app shows of it isn't), "failed" or "waiting": what the readers of a saved run said, each one's newest word."""
    said, rows = {}, asked("select * from craft_review where run = ? order by at", (run,))
    for r in rows:
        said.pop((r["part"], r["reviewer"]), None)
        said[r["part"], r["reviewer"]] = r["verdict"]
    pages = [k for k in said if k[0] == "page"]   # the page is made anew by today's code: after a fix fresh readers judge it, and the readers of the old one no longer count. A fail of the craft itself stands
    said = {k: v for k, v in said.items() if k not in pages[:-PASSED["page"]] + [k for k in said if k[0] == "use"][:-PASSED["use"]]}
    crafts = [k for k in said if k[0] == "craft"]
    if "fail" in [said[k] for k in crafts] and {said[k] for k in crafts[-PASSED["craft"]:]} == {"pass"} and len(crafts) > PASSED["craft"] and by_damage(run):   # its figures and steps are made anew by today's code too
        said = {k: v for k, v in said.items() if k not in crafts[:-PASSED["craft"]]}
    if "fail" in said.values():
        own = [v for (part, _), v in said.items() if part == "craft"]
        return "page" if "fail" not in own and len(own) >= PASSED["craft"] else "failed"
    return "passed" if all(sum(part == p for p, _ in said) >= n for part, n in PASSED.items() if part != "use" or max((r["at"] for r in rows if r["part"] == "page"), default="~") >= USED_SINCE) else "waiting"


STREAK = 5   # first reviews in a row without a fault, for crafts and for their pages apart (the owner, 2027-01-02)


def with_faults() -> set[tuple[str, str]]:
    """(craft, reader) of every review of a craft or its page that named a cause, whatever its verdict: a pass with a fault in it isn't clean."""
    return {(r["review"].split("@")[0], r["reader"]) for r in asked("select review, reader from review_cause where event = 'seen' and kind like 'craft%'") if r["review"] and r["reader"]}


def streaks(rows: list[dict] | None = None, faulty: set[tuple[str, str]] | None = None) -> dict[str, tuple[int, list[tuple[str, bool]]]]:
    """For crafts and for their pages: (how many of the newest in a row had nothing wrong at their FIRST review, [(craft, clean)] oldest first). A fault of the page says nothing about the craft, and the other way
    round. Of a craft only its first readers count, as many as it needs: what passes after a fix was not right the first time. The page is one for all crafts, so each round of new readers is a review of it, as
    many as it needs, named alike but for the last letter: round7-page-a, round7-page-b, round7-use. What is still being read isn't counted yet, unless a reader failed it."""
    rows, faulty = asked("select * from craft_review order by at") if rows is None else rows, with_faults() if faulty is None else faulty
    clean = lambda r: r["verdict"] == "pass" and (r["run"].split("@")[0], r["reviewer"]) not in faulty  # noqa: E731
    first: dict[str, dict] = {}
    for r in (r for r in rows if r["part"] == "craft"):
        had = first.setdefault(r["run"].split("@")[0], {})
        if r["reviewer"] not in had and len(had) < PASSED["craft"]:
            had[r["reviewer"]] = r
    crafts = sorted((min(r["at"] for r in had.values()), c, all(map(clean, had.values()))) for c, had in first.items() if not all(map(clean, had.values())) or len(had) >= PASSED["craft"])
    rounds: dict[tuple[str, str], list[dict]] = {}
    for r in (r for r in rows if r["part"] in ("page", "use")):
        rounds.setdefault((r["run"].split("@")[0], re.sub(r"-?(page|use)?-?[a-z]?$", "", r["reviewer"])), []).append(r)
    full = lambda l: all(sum(r["part"] == p for r in l) >= PASSED[p] for p in ("page", "use") if p != "use" or l[0]["at"] >= USED_SINCE)  # noqa: E731
    pages = sorted((l[-1]["at"], craft, all(map(clean, l))) for (craft, _), l in rounds.items() if full(l) or not all(map(clean, l)))
    run = lambda l: next((i for i, x in enumerate(reversed(l)) if not x[2]), len(l))  # noqa: E731
    return {name: (run(l), [(c, ok) for _, c, ok in l]) for name, l in (("craft", crafts), ("page", pages))}


def streak_words(every: bool = False) -> str:
    """Both counts in a line, or with each first review."""
    found = streaks()
    return "First reviews in a row without a fault: " + ", ".join(f"{name}s {n} of {STREAK}" for name, (n, _) in found.items()) + ("".join(f"\n{name}s, oldest first:\n" + "\n".join(f"  {'clean' if ok else 'fault'}  {c}" for c, ok in l) for name, (_, l) in found.items()) if every else "")


def by_damage(run: str) -> bool:
    """Whether it is a weapon that sells by its damage, whose page works the craft out itself (craft_weapon.py): only its start is from the saved run."""
    return bool(asked("select 1 from craft_place where run = ? and dps is not null limit 1", (run,)))


def best(bank: float = math.inf, slot: str = "", most: int = 15, state: str = "passed") -> list[dict]:
    """Only crafts without a fault (craft_buyers.faults) that readers passed; state "waiting" gives those that still have to be read, "any" all without a fault.
    The newest run of every craft that makes money and whose bad luck (1 try in 10) this money can take. "sure" is the lower of what the plan promised and
    what its test made, because where they are far apart the higher one is mostly a price without proof. Ranked by that; how long a craft is stands beside it (craft_length). Own sales make a price
    surer, but never move a craft up or down: else only what was sold before is ever found (decision 0069). Priced beyond anything listed: last."""
    rows = [r | {"sure": min(r["profit"], r["promised"] or 0)} for r in asked(CURRENT + " and finish is null and profit > 2 * error and coalesce(faults, '') = ''") if r["spent_bad"] <= bank and (not slot or SLOTS.get(slot, slot) in (r["pool"], r["buyers_pool"]) or slot.lower() in r["base"].lower())]
    rows = [r | {"sure_day": r["profit_day"] * r["sure"] / r["profit"], "careful": careful(r)} for r in rows if r["sure"] > 0]
    if state != "any":
        rows = [r for r in rows if reviewed(r["id"]) == state]
    return sorted(rows, key=lambda r: (r["proof"] == "guess", -r["sure"]))[:most]


def careful(r: dict) -> float:
    """What a try makes if the finished items sell for a third less. Own sales brought between that and as much more than our price."""
    return min(r["profit"], r["promised"] or 0) - (0 if r["proof"] == "sales" else (r["brings"] or 0) / 3)


def route(craft: str) -> dict:
    """The newest run of a craft with its places, each with "omens" and "to". craft: its name, part of it, or the id of one run."""
    found = asked("select * from craft_run where id = ?", (craft,)) if "@" in craft else asked(NEWEST + " and craft = ?", (craft,)) or asked(NEWEST + " and craft like ? order by profit_day desc", (f"%{craft}%",))
    if not found:
        raise SystemExit(f"no saved craft {craft!r}. python tools/craft.py best lists them")
    r = found[0]
    part = lambda table: asked(f"select * from {table} where run = ? order by rowid", (r["id"],))  # noqa: E731
    omens, leads, lines = part("craft_place_omen"), part("craft_lead"), part("craft_place_line")
    places = [p | {"omens": [o["omen"] for o in omens if o["n"] == p["n"]], "to": [(x["to_n"], x["chance"]) for x in leads if x["n"] == p["n"]], "lines": [x for x in lines if x["n"] == p["n"]]} for p in part("craft_place")]
    led = {to for p in places for to, _ in p["to"]}
    if places and places[0]["n"] in led:
        places.sort(key=lambda p: p["n"] in led or p["met"] < 0.999)   # runs saved before 2026-12-30 have a step that is used again and again before the start
    on = visits(places)[places[0]["n"]] if places else {}
    for p in places:
        p["met"] = round(on.get(p["n"], 0.0), 4)   # exact: the count saved with a run stops after 300 uses, which cut long loops short
    goods, at = {p["n"]: sorted(x["good"] for x in p["lines"] if x["good"]) for p in places}, {p["n"]: p for p in places}
    ends = {tuple(goods[p["n"]]): p for p in sorted(places, key=lambda p: p["met"]) if not p["use"]}

    def sold(p: dict) -> dict:
        """The place as an end. Its price and strength are those of the items with the same good lines that were really sold in the test: its own example was only passed, and 585 damage stood beside the price of 736."""
        like = ends.get(tuple(goods[p["n"]]), {})
        return p | {"use": None, "omens": [], "marks": None, "to": [], "cost": 0.0, "role": "sell"} | {k: like[k] for k in ("sells", "dps", *market.MAIN) if like.get(k) is not None and k in p}

    def idling(places: list[dict]) -> list[dict]:
        """Without the steps that only swap one worthless line for another, or add one, before a sale: what sets the two prices apart is chance in the examples."""
        ends_ = {p["n"] for p in places if not p["use"]}
        idle = {p["n"] for p in places if p["use"] and p["use"] != "Reveal" and not r.get("finish") and p["n"] != places[0]["n"]
                and sum(q for n, q in p["to"] if n in ends_ and goods[n] == goods[p["n"]]) >= 0.9}
        return met([sold(p) if p["n"] in idle else p for p in places]) if idle else places

    def met(places: list[dict]) -> list[dict]:
        on = visits(places)[places[0]["n"]]
        return [p | {"met": round(on.get(p["n"], 0.0), 4)} for p in places if on.get(p["n"], 0.0) > 1e-7]
    blind = lambda p: sum(q for n, q in p["to"] if n in at) < 0.5   # noqa: E731   # a step whose results are mostly too rare to be saved leaves the owner with an item and no instruction
    places = idling(places)
    for _ in range(4):   # an item that sells for more than going on brings, at the prices as they are shown, is sold
        places = stronger_dearer(places)
        shown = brought_down(r, places)
        now = {p["n"] for p in shown if p["use"] and p["use"] != "Reveal" and p["n"] != shown[0]["n"] and (p["sells"] >= p["worth"] or p["sells"] > 0 and blind(p)) and p["looks"] and not r.get("finish")}
        if not now:
            break
        places = met([sold(p) if p["n"] in now else p for p in places])
    shown, spare = places if r.get("finish") else brought_down(r, places), 0.02 * shown[0]["worth"] if shown and not r.get("finish") else 0.0
    small = []   # rare places where going on earns next to nothing are sold too: each was a branch to read and a chance to go wrong, for a few hundredths of a div. All together at most 2 in 100 of what the craft makes, and none that throws away 3 div when it comes: one was sold for 8 that an orb makes worth 45
    for p in sorted((p for p in shown if p["use"] and p["use"] != "Reveal" and p["n"] != shown[0]["n"] and p["looks"] and p["sells"] >= 1 and p["worth"] - p["sells"] < 3), key=lambda p: p["met"] * (p["worth"] - p["sells"])):
        spare -= max(p["met"] * (p["worth"] - p["sells"]), 0)
        if spare < 0 or p["met"] > 0.05:
            break
        small.append(p["n"])
    if small:
        shown = brought_down(r, stronger_dearer(idling(met([sold(p) if p["n"] in small else p for p in places]))))
    r = r | {"places": shown, "basis": part("craft_basis")}
    return any_hits(r) if any(b["what"] == "start price" and market.ANY_HITS in b["says"] for b in r["basis"]) else r


def stronger_dearer(places: list[dict]) -> list[dict]:
    """A weapon never sells for less than a weaker one with the same +levels. Two prices that say so are chance in the few items they come from (15.1 div beside 692 damage, 13.4 beside 734), and
    each gets the average of both, by how often it is met: what the craft brings stays the same."""
    levels = lambda p: tuple(sorted(str(x["good"]) for x in p["lines"] if str(x["good"] or "").startswith("+")))  # noqa: E731
    kinds: dict[tuple, list[dict]] = defaultdict(list)
    for p in places:
        if not p["use"] and p.get("dps"):
            kinds[levels(p)].append(p)
    price = {}
    for ends in kinds.values():
        pools: list[tuple[float, float, list[int]]] = []   # price, how often met, places
        for p in sorted(ends, key=lambda p: p["dps"]):
            pools.append((p["sells"], max(p["met"], 1e-9), [p["n"]]))
            while len(pools) > 1 and pools[-2][0] > pools[-1][0]:
                (a, s, x), (b, t, y) = pools[-2:]
                pools[-2:] = [((a * s + b * t) / (s + t), s + t, x + y)]
        price |= {n: a for a, _, ns in pools for n in ns}
        # A line that counts makes nothing cheaper: accuracy on a bow was given 2.2 where a worthless line had 3.9.
        good = {p["n"]: Counter(str(x["good"]) for x in p["lines"] if x["good"]) for p in ends}
        for _ in ends:
            pair = next(((p, q) for p in ends for q in ends if good[q["n"]] < good[p["n"]] and price[p["n"]] < price[q["n"]] * .999), None)
            if not pair:
                break
            s, t = (max(p["met"], 1e-9) for p in pair)
            price |= dict.fromkeys((p["n"] for p in pair), (price[pair[0]["n"]] * s + price[pair[1]["n"]] * t) / (s + t))
    return [p | {"sells": price.get(p["n"], p["sells"])} for p in places]


def any_hits(r: dict) -> dict:
    """A weapon bought for its damage, whatever lines give it: those of the example are no longer named at any place, only what they come to together (dps)."""
    mine = {x["text"] for x in r["places"][0]["lines"] if market.HITS.search(x["text"])}
    for p in r["places"]:
        p["marks"] = re.sub(r"“([^”]*)”", lambda m: "its weakest damage line" if m[1] in mine else m[0], p["marks"]) if p["marks"] else p["marks"]
        for x in p["lines"]:
            if x["text"] in mine:
                x["good"], x["hit"] = "", True
    return r | {"any_hits": True}


def brought_down(r: dict, places: list[dict]) -> list[dict]:
    """The places' prices at the profit shown, and what each place is worth from what the places after it sell for. The plan picks what looks dearest, so its prices run high, and it priced a
    place by its kind while what it sells for is the average of the items met there: a page then said 141 div at the top and 130 in its table."""
    if r.get("finish") or not places or not r["promised"] or not any(p["use"] for p in places):
        return places
    on, cost, sells = visits(places), {p["n"]: p["cost"] or 0.0 for p in places}, {p["n"]: p["sells"] for p in places}
    ends, lost = {p["n"] for p in places if not p["use"]}, {p["n"]: max(0.0, 1 - sum(q for n, q in p["to"] if n in sells)) for p in places if p["use"]}
    first = on[places[0]["n"]]
    usual = sum(t * sells[n] for n, t in first.items() if n in ends) / (sum(t for n, t in first.items() if n in ends) or 1)   # results that aren't saved bring what the others do,
    had = {p["n"]: p["worth"] if p["use"] else p["sells"] for p in places}   # or what the finder had for them after this step: a good step's rare results are good ones
    rest = {p["n"]: max((p["worth"] + cost[p["n"]] - sum(q * had[n] for n, q in p["to"] if n in had)) / lost[p["n"]], 0.0) if lost[p["n"]] > 0.02 and p["worth"] else usual for p in places if p["use"]}
    brings = lambda n, k=1.0: sum(t * (k * sells[m] if m in ends else lost[m] * k * rest[m] - cost[m]) for m, t in on[n].items())  # noqa: E731
    paid = sum(t * cost[m] for m, t in first.items() if m not in ends)
    made = brings(places[0]["n"]) + paid
    share = (min(r["profit"], r["promised"]) + r["start_cost"] + paid) / made if made > 0 else 1.0
    if share <= 0:
        return places
    return [p | {"sells": p["sells"] * share, "worth": brings(p["n"], share) if p["use"] else p["sells"] * share} for p in places]


def visits(places: list[dict]) -> dict[int, dict[int, float]]:
    """How often each place is passed from each place on, itself included: {from: {place: times}}. Exact, so a loop counts for what it is."""
    names = [p["n"] for p in places]
    at, n = {name: k for k, name in enumerate(names)}, len(names)
    rows = [[float(k == j) for j in range(n)] + [float(k == j) for j in range(n)] for k in range(n)]
    for k, p in enumerate(places):
        for to, chance in p["to"] if p["use"] else ():
            if to in at:
                rows[k][at[to]] -= chance
    for k in range(n):
        top = max(range(k, n), key=lambda i: abs(rows[i][k]))
        if abs(rows[top][k]) < 1e-9:   # nothing leaves this loop: count one pass
            rows[k][k] = 1.0
        else:
            rows[k], rows[top] = rows[top], rows[k]
        by = rows[k][k]
        rows[k] = [x / by for x in rows[k]]
        for i in range(n):
            if i != k and rows[i][k]:
                by = rows[i][k]
                rows[i] = [a - by * b for a, b in zip(rows[i], rows[k])]
    return {names[k]: {names[j]: x for j, x in enumerate(rows[k][n:]) if x > 1e-9} for k in range(n)}


def rounds(places: list[dict]) -> dict[int, float]:
    """How often a step is done once an item stands at it, until it is done with it: places with the same step and the same lines that count are one."""
    kind = {p["n"]: (p["use"], tuple(p["omens"]), sum(x["locked"] for x in p["lines"]), tuple(sorted(x["good"] for x in p["lines"] if x["good"]))) for p in places if p["use"]}
    return {n: sum(times for m, times in on.items() if kind.get(m) == kind[n]) for n, on in visits(places).items() if n in kind}


# --- printing -----------------------------------------------------------------------
def money(x: float) -> str:
    return f"{x:,.0f}" if abs(x) >= 20 else f"{x:.1f}" if abs(x) >= 1 else f"{x:.2f}"


TOP = 5    # crafts of unknown value that `best` names
PROOF = {"sales": "backed by own sales", "market": "unproven: listings only", "guess": "unproven: mostly beyond what is listed"}


def paced(r: dict) -> bool:
    """Whether how fast it sells comes from own sales."""
    return any(b["what"] == "how fast it sells" and b["basis"] == "sales" for b in r["basis"])


def as_strong(r: dict, most: int = 4) -> dict[int, list[str]]:
    """{a place it is sold at: what the cheapest saved weapons of its slot ask that have as much damage and the same +levels, and those with up to a tenth less that nothing stronger undercuts}, counted alike: a reader who added up a listing's damage
    without its quality and runes took much weaker weapons for better ones."""
    pool = sorted((x for x in market.kept(r["pool"]) if x["features"].get("dps") and not x["corrupted"]), key=lambda x: x["div"]) if any(p.get("dps") for p in r["places"]) else []
    out = {}
    for p in r["places"]:
        if not p["use"] and p.get("dps") and pool:
            need = {market.shape(x["text"]).lstrip("+"): float(re.search(r"\d+", x["text"])[0]) for x in p["lines"] if "to Level of" in x["text"]}
            fits = [x for x in pool if x["features"]["dps"] >= market.NEARLY * p["dps"] and all(x["features"].get(k, 0) >= v for k, v in need.items())]
            weaker: list[dict] = []
            least = min((x["div"] for x in fits if x["features"]["dps"] >= p["dps"]), default=math.inf)
            for x in sorted((x for x in fits if x["features"]["dps"] < p["dps"]), key=lambda x: (-x["features"]["dps"], x["div"])):
                if x["div"] < (weaker[-1]["div"] if weaker else least):
                    weaker.append(x)
            picked = weaker[:3][::-1] + [x for x in fits if x["features"]["dps"] >= p["dps"]][:most]
            out[p["n"]] = [f"{x['div']:.3g} ({x['base']}, {x['features']['dps']:.0f})" for x in picked]
    return out


def pace(r: dict) -> str:
    known = next((b for b in r.get("basis") or asked("select what, basis, says from craft_basis where run = ?", (r["id"],)) if b["what"] == "how fast it sells"), None)
    return f"Sells about {r['sells_day']:.1f} a day, from {known['says']}" if known and known["basis"] == "sales" else f"How fast it sells isn't known: no own sales to go by, counted as {r['sells_day']:.1f} a day"


def together(r: dict) -> int:
    return craft_rules.together(r["start_rarity"], r["start_cost"], r["start_listed"])


def length(r: dict) -> str:
    return craft_rules.length(r["start_rarity"], r["uses"] or 0)


def headline(r: dict) -> str:
    if r.get("finish"):
        return (f"{r['name']}\n    {r['craft']}\n    {money(r['finish'])} div on average until one is finished (give or take {money(2 * r['finish_error'])}), {money(r['finish_typical'])} in the middle, 1 in 10 pays over {money(r['finish_bad'])}. "
                f"It takes {r['finish_starts']:.1f} starts of {money(r['start_cost'])}, and failures are sold on the way: without selling any it is {money(r['finish_paid'])}")
    return (f"{r['name']}\n    {r['craft']}\n    {length(r).capitalize()}, {r['uses'] or 0:.0f} uses on average. {money(r['profit'])} div a craft on average (the plan promised {money(r['promised'])}), {money(r['typical'])} in the middle, loses {r['loses']:.0%} of the time. Start {money(r['start_cost'])}" + (f", and at {money(r['start_most'])} it only breaks even" if r["profit"] > 0 else "") + ". "
            f"Spends {money(r['spent'])}, 1 in 10 over {money(r['spent_bad'])}. {pace(r)}. {PROOF[r['proof']]}" + ("" if r["proof"] == "sales" else f", {money(careful(r))} a try if they sell for a third less. UNPROVEN: {'; '.join(craft_buyers.doubts(r))}. Make one or two first") + worn_by(r))


def worn_by(r: dict) -> str:
    w = craft_buyers.wearers(r["base"], r["pool"])
    return f". Worn: a rare one of its kind by {w['all']:,} characters of level {w['level']} and more, {w['base']} of them on this base ({w['day']})" if w else ". Worn: nobody counted this slot"


def unsold(r: dict) -> str:
    """What is left when only part of the finished items ever sell, and what that is a day."""
    if r.get("finish") or not r["profit"] or not r["brings"]:
        return ""
    made = r["profit_day"] / r["profit"]   # a day
    left = {share: r["profit"] - (1 - share) * r["brings"] for share in (0.7, 0.5, 0.3)}
    return "If only part of them ever sell: " + ", ".join(f"{share:.0%} {money(x)} a try ({money(x * made)} a day)" for share, x in left.items()) + f". All of them: {money(r['profit_day'])} a day"


def example(p: dict) -> str:
    """The lines a mark on "any prefix you don't need" goes on in the plan's example."""
    many = re.search(r"(\d+|any) (prefix|suffix)(?:es)? you don't need", p["marks"] or "")
    can = [f"“{x['text']}”".replace("\n", " / ") for x in p["lines"] if many and x["side"] == many[2] and not x["good"] and not x.get("hit") and not x["locked"]]
    return f" (in this example {' or '.join(can)})" if can else ""


def steps(r: dict, least: float = 0.02) -> list[str]:
    shown, out = [p for p in r["places"] if p["met"] >= least or p is r["places"][0]], []
    others = as_strong(r) if r.get("pool") else {}
    if others:
        out.append("Damage per second is counted for every weapon alike: at 20% quality, with an iron rune in each free socket. A listing's own lines alone come to less.")
    there = {p["n"] for p in shown}
    for p in shown:
        out.append(f"{p['n']:>3}. {p['looks']}   (met {p['met']:.2f} times a try, worth {money(p['worth'])})")
        if not p["use"]:
            about = f"about {money(p['sells'])}" + (", after the cost of its catalysts" if "% quality, so that +3 counts as +4" in (p["looks"] or "") else "")
            sale = f"Sell it for {about}" if p["role"] == "sell" else f"Salvage it: sell it for {about}"
            kept = "Finished: keep it" if p["role"] == "sell" else f"Start over with a new one, and sell this for {about}"
            out.append("       " + (kept if r.get("finish") else sale) + (f". It has {p['dps']:.0f} damage per second. The cheapest saved ones on any base with its +levels ask, those a little weaker first: {', '.join(others[p['n']]) or 'none saved'}" if p["n"] in others else ""))
            continue
        out.append(f"       {'Pick the choice worth most' if p['use'] == 'Reveal' else 'Use ' + ' with '.join([p['use'], ' and '.join(p['omens'])] if p['omens'] else [p['use']])}" + (f", marking {p['marks']}{example(p)}" if p["marks"] else "") + (f" ({money(p['cost'])} div)" if p["cost"] else "") + f". Selling now: {money(p['sells'])}")
        go = sorted((x for x in p["to"] if x[0] in there), key=lambda x: -x[1])[:6]
        said, at = {n for n, _ in go}, {x["n"]: x for x in r["places"]}
        rare = [(q, at[n]["worth"] if at[n]["use"] else at[n]["sells"]) for n, q in p["to"] if n in at and n not in said]
        lost, sum_ = 1 - sum(q for _, q in go) - sum(q for q, _ in rare), sum(q for q, _ in rare)
        out.append("       then " + ", ".join([*(f"{q:.0%} to {n}" for n, q in go), *([f"{sum_:.0%} to {len(rare)} other places worth {money(sum(q * w for q, w in rare) / sum_)} on average"] if sum_ > 0.005 else []), *([f"{lost:.0%} elsewhere (ask `next`)"] if lost > 0.005 else [])]))
    if not r.get("finish"):
        ends = sorted((p for p in r["places"] if not p["use"]), key=lambda p: p["sells"])
        bands = [(a, b, [p for p in ends if a <= p["sells"] < b]) for a, b in itertools.pairwise((0, 1, 5, 10, 20, 50, 100, math.inf))]
        out.append("What it ends as, each place at its average price: " + ", ".join(f"{sum(p['met'] for p in l):.0%} sell for {f'under {b}' if not a else f'{a} or more' if b == math.inf else f'{a} to {b}'} div" for a, b, l in bands if sum(p["met"] for p in l) > 0.001))
    return out


# --- commands -----------------------------------------------------------------------
def aim_of(a) -> route_finder.Aim | None:
    totals = []
    for text in a.total:
        least, _, name = text.partition(" ")
        name = re.sub(r"^(total|maximum) | rating$", "", name.strip().lower())
        if not re.fullmatch(r"\d+(\.\d+)?%?", least) or name not in route_finder.TOTALS:
            raise SystemExit(f"--total {text!r}: a number and one of {', '.join(route_finder.TOTALS)}")
        totals.append((route_finder.TOTALS[name][0], float(least.rstrip("%"))))
    return route_finder.Aim(a.want, a.any, a.least if a.least is not None else len(a.any), a.sells, totals, getattr(a, "own", False), getattr(a, "misses_worthless", False)) if a.want or a.any or totals else None


def holds(base: str) -> int:
    """How many lines a rare of this base holds: six, four on a jewel, fewer on a few bases that say so."""
    b = craft_sim.bases().get(base.lower())
    return sum(market.places(b.get("implicits") or [], 2 if b["kind"] == "Jewel" else 3).values()) if b else 6


SOURCES = {"roll": "", "abyss": "only a bone", "essence": "essence or alloy", "blood": "only a blood material", "decay": "only by reforging"}


def base_lines(base: str, ilvl: int) -> list[dict]:
    """Every line this base can get at this item level, by any way."""
    b = craft_sim.bases().get(base.lower())      # none in a copy without the game tables
    return [m | {"pool": b["pool"]} for m in craft_sim.pool(b["pool"])["mods"] if (m["level"] or 0) <= ilvl] if b else []


def bone_lines(base: str, ilvl: int) -> list[dict]:
    return [m for m in base_lines(base, ilvl) if m["src"] == "abyss"]


def cmd_lines(a) -> int:
    """The best roll of every line a base can get, by side and by where it comes from."""
    best: dict[tuple, dict] = {}
    for m in base_lines(a.base, a.ilvl):
        k = m["side"], m["src"], market.shape(m["text"])
        best[k] = max(best.get(k, m), m, key=lambda x: x["level"] or 0)
    if not best:
        raise SystemExit(f"no base called {a.base!r}")
    for side in ("prefix", "suffix"):
        print(f"{side}es at item level {a.ilvl}, best roll of each:")
        for src in dict.fromkeys(k[1] for k in best):
            if got := [m["text"].replace("\n", " / ") for (s, x, _), m in best.items() if s == side and x == src]:
                print(f"  {SOURCES.get(src, f'only with a {src} rune in the socket') or 'ordinary'}: " + "; ".join(got))
    return 0


def half_done(a, aim: route_finder.Aim) -> list[str]:
    """What a finished item to keep still leaves out: lines nobody named, and the line only a bone gives. The search stops at what was named, so what isn't named is never made
    (the owner, 2026-12-30: crafts that stop half way, and none of them desecrates)."""
    full, named, bones = holds(a.base), len(aim.must) + aim.least, bone_lines(a.base, a.ilvl)
    out = [] if named >= full or aim.totals else [f"it names {named} of {full} lines"]
    if bones and not {market.shape(re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", m["text"])) for m in bones} & {market.shape(x) for x in aim.must + aim.of}:
        out.append("it names no line that only a bone gives")
    if any((m["pool"] or "").startswith("boots") for m in bones) and not any("Movement Speed" in x for x in aim.must):
        out.append("boots need movement speed, and --want names none")
    return out


def cmd_find(a) -> int:
    aim = aim_of(a)
    if a.own and not aim:
        raise SystemExit("--own needs the finished item: --want, --any or --total")
    if a.misses_worthless and not a.own:
        raise SystemExit("--misses-worthless goes with --own")
    if a.own and a.sells:
        raise SystemExit("--own works out itself what a finished one is worth: leave --sells out")
    short = half_done(a, aim) if a.own else []
    if short and not a.short:
        by = {s: list(dict.fromkeys(m["text"].replace("\n", " / ") for m in bone_lines(a.base, a.ilvl) if m["side"] == s)) for s in ("prefix", "suffix")}
        raise SystemExit(f"HALF A CRAFT: {' and '.join(short)}. The search stops once the item has what you name, so name all of it: --want for what it must have, and --any (often) with --least for the rest, "
                         f"3 prefixes and 3 suffixes in all.\nOnly a bone gives these:\n" + "\n".join(f"  {s}: {'; '.join(x) or 'none'}" for s, x in by.items())
                         + f"\nAll lines: python tools/craft.py lines \"{a.base}\"\nIf less is really better here (one of these helps nothing, or costs more than it is worth): --short \"<why>\"")
    if a.start and a.start_cost is None:
        raise SystemExit("--start needs --start-cost: what it asks, in divines")
    if aim:
        aim.left_out = f"{'; '.join(short)}: {a.short}" if short else ""
    f, found = route_finder.find(a.base, a.ilvl, a.bank, a.places, aim=aim, say=lambda t: print(t, file=sys.stderr, flush=True), own=(a.start, a.start_cost) if a.start else None, rarity=a.rarity, deep=a.deep, fresh=a.fresh, unseen=a.unseen)
    if not found:
        f.close()
        print(f"{a.base}: no {a.rarity} start on sale")
        return 0
    found.sort(key=lambda r: bool(craft_buyers.faults(row_of(f, r, a.bank, a.account, datetime.now(timezone.utc)), f.slot, sum(f.places.values())))) if not a.own else None   # sound ones first
    pays = found[:SAVED] if a.own else [r for r in found if r["profit"] > 2 * r["error"]] or found[:1]   # the best is saved even when it loses, so that nobody looks again soon
    now = datetime.now(timezone.utc)   # one time for the whole search: a newer search of the base replaces all of it
    rows = [row_of(f, r, a.bank, a.account, now) for r in {craft_id(f.base, r["start"], str(aim or "")): r for r in reversed(pays)}.values()][::-1][:SAVED]   # two starts can share an id: the better one
    f.close()
    if not a.dry:
        for row, r in ((row, r) for row in rows for r in pays if r.get("whole") and row["start_cost"] == r["start"]["cost"] and craft_id(f.base, r["start"], str(aim or "")) == row["craft"]):
            craft_plan.save(row["id"], r["whole"])
        save(rows)
        to_app()
    metrics.count(routes=len(found), saved=len(rows))
    metrics.quality(profit=rows[0]["profit"], promised=rows[0]["promised"])
    if a.own:
        if not rows[0]["finish"]:
            print(f"No try finished it from {len(found)} kinds of start: ask for less, or name a start of your own (--start). Saved, so that nobody looks again soon")
            return 0
        print("\n".join(map(headline, rows)))
        if short:
            print(f"NOT A FULL CRAFT, say so with it: {aim.left_out}")
        if not aim.no_sales and rows[0]["finish"] < rows[0]["finish_paid"] / 2:
            print("WARNING: most of this is paid for by failures sold at what listings ask, which nobody may pay. The safer number, with a plan made for it: the same command with --misses-worthless")
        print(f"Buying one: {len(f.rivals)} saved listings already are it" + (f", from {money(f.rivals[0])} div" if f.rivals else ""))
        print(f"With the real item: python tools/craft.py next <item> {aim.args()}")
        return 0
    print("\n".join(headline(r) + (f"\n    NOT OFFERED: {r['faults']}" if r["faults"] else "\n    No fault found by the tool. Now separate readers have to pass it: governance/jobs/craft.md") for r in rows))
    if aim:
        sure = max(found, key=lambda r: r["met"])
        print("Tries that end as the item you named: " + ", ".join(f"{r['met']:.0%} from {bought(r['start']) or 'a white one'}, {money(r['spent'])} spent" for r in ([found[0]] if found[0] is sure else [found[0], sure])))
    if rows[0]["profit"] <= 2 * rows[0]["error"]:
        print(f"No route for {a.base} makes money at today's prices. Saved, so that nobody looks again soon.")
    return 0


def saved_counts() -> tuple[Counter, set[str]]:
    return Counter(i["base"] for i in market.every()), {b["name"] for b in craft_sim.bases().values()}


def priced_bases() -> list[str]:
    """Every base with enough saved listings to price what comes out, in an order that says nothing about them."""
    counts, bases = saved_counts()
    return sorted((b for b in bases if counts[b] >= route_finder.ENOUGH), key=lambda b: zlib.crc32(b.encode()))


LONG, DEEP = 1500, 3   # places, and how many starts are searched once more alone: about five minutes a base


def cmd_sweep(a) -> int:
    """Looks through every base there are prices for, on equal terms: a short search of each, in an order that says nothing, then a long one of the best."""
    counts, bases = saved_counts()
    can = priced_bases()
    if a.fresh:
        here = {i["base"] for i in market.every() if not i["corrupted"] and datetime.now(timezone.utc) - i["time"] <= timedelta(hours=a.fresh)}
        can = [b for b in can if b in here]
    print(f"{len(can)} bases have {route_finder.ENOUGH} saved listings or more. {len(bases) - len(can)} have fewer and can't be priced: {sum(0 < counts[b] < route_finder.ENOUGH for b in bases)} of them have some.", flush=True)

    turn = threading.Lock()   # the threads share one connection to the records, and that answers one at a time

    gain = lambda r: r["profit"]

    def one(base: str, places: int, deep: int = 0) -> tuple[str, dict | None]:
        t = time.time()
        got = subprocess.run([sys.executable, __file__, "find", base, "--bank", str(a.bank), "--places", str(places), "--fresh", str(a.fresh), *([] if a.fresh else ["--unseen"]), *(["--deep", str(deep)] if deep else [])], capture_output=True, text=True, encoding="utf-8")
        with turn:
            rows = [r for r in asked(CURRENT + " and base = ? and bank = ?", (base, a.bank)) if not r["aim"]] if not got.returncode else []
            r = max(rows, key=gain, default=None)
            print(f"{base}: " + (f"{money(r['profit'])} div each, {length(r)}, {r['craft']}" + (f" ({r['faults']})" if r["faults"] else "") if r else "failed: " + ([x for x in got.stderr.strip().splitlines() if not x.startswith("WARNING: this copy")] or ["?"])[-1][:200]) + f" [{time.time() - t:.0f} s]", flush=True)
        return base, r

    def known(base: str) -> tuple[str, dict | None]:
        """What a search of the last --keep hours saved for it, or else a new one: a sweep that was stopped goes on where it was."""
        since = (datetime.now(timezone.utc) - timedelta(hours=a.keep)).strftime("%Y-%m-%dT%H:%MZ")
        with turn:
            best_ = max(asked(CURRENT + " and base = ? and bank = ? and aim is null and at >= ?", (base, a.bank, since)) if a.keep else [], key=gain, default=None)
        return (base, best_) if best_ else one(base, a.quick)

    with ThreadPoolExecutor(a.workers) as pool:
        first = {} if a.openings_only else dict(pool.map(known, can))
        import craft_targets
        # The bases whose finished items ask most over what making one should cost. Searched without an aim: with one, a miss counts as the cheapest thing with its lines, and so the staff that pays came out as a loss (2027-01-01)
        opened = list(dict.fromkeys(o["base"] for o in craft_targets.best(can, craft_rules.goal("craft"), a.bank)))[:a.openings]
        print(f"\nThe {len(opened)} bases with the widest openings (tools/craft_targets.py), each searched for long:", flush=True)
        wide = dict(pool.map(lambda b: one(b, LONG, DEEP), opened))
        best = sorted((b for b, r in first.items() if r and r["profit"] > 0 and b not in wide), key=lambda b: -gain(first[b]))[:a.deep]
        print(f"\nLonger searches of the best {len(best)}:", flush=True)
        list(pool.map(lambda b: one(b, LONG, DEEP), best))
    return 0


def by_kind(rows: list[dict]) -> list[dict]:
    """The best craft of each kind of item, as crafts of one kind share their buyers."""
    first = {}
    for r in rows:
        first.setdefault(r["buyers_pool"], r)
    return list(first.values())


def method(r: dict) -> tuple:
    """What is done in a craft, whatever it is done to: the start's rarity and its usual materials. A weapon finished for its damage is one method on every base: the page chooses among the same steps each time."""
    import craft_weapon
    return (r["start_rarity"], "a weapon with +levels finished for its damage") if craft_weapon.can(r) else (r["start_rarity"], *sorted({p["use"] for p in r["places"] if p["use"] and p["met"] >= 0.25 and p["use"] != "Reveal"}))


def by_method(rows: list[dict]) -> str:
    """Which of these are one method on several bases: a list that counted them as several crafts failed two readers (2027-01-01)."""
    same: dict[tuple, list[str]] = {}
    for r in rows:
        same.setdefault(method(r if r.get("places") else route(r["craft"])), []).append(r["base"])
    many = [f"ONE METHOD, {len(l)} bases: {', '.join(l)}. Tell the owner it is one craft in {len(l)} places, never {len(l)} crafts" for l in same.values() if len(l) > 1]
    return "\n".join([f"{len(same)} different methods in this list." * bool(rows), *many])


def cmd_best(a) -> int:
    if a.kinds:
        rows = by_kind(best(a.bank, a.slot, 10_000, "any"))
        print("\n".join(f"{headline(r)}\n    Readers: {reviewed(r['id'])}" for r in rows) + f"\n{len(rows)} kinds of item with a craft no tool finds a fault in. Only those readers passed may be offered.")
        return 0
    rows, wait = best(a.bank, a.slot), best(a.bank, a.slot, state="waiting")
    print("\n".join(map(headline, rows)) or "no craft that fits was passed by its readers. python tools/craft.py find \"<base>\" looks for more")
    if rows:
        print(by_method(rows) + "\nA weapon's figures here are the finder's own, which look at no cheaper rival on sale and run high. What counts: python tools/craft.py batch <id>")
    if wait:
        print(f"NOT OFFERED YET, as {PASSED['craft']} separate readers of the craft and {PASSED['page']} of its page have to pass it (governance/jobs/craft.md): " + ", ".join(r["craft"] for r in wait))
    if top := sorted((r for r in asked(CURRENT + " and finish is null and spent <= ? and instr(faults, ?)", (a.bank, craft_buyers.UNKNOWN.split(",")[0])) if not a.slot or a.slot.lower() in r["base"].lower()), key=lambda r: -r["brings"])[:TOP]:
        print("WORTH A PRICE CHECK, as most of what they make is better than anything saved and nobody here knows what it brings (`links <craft>`; a price goes in with --sells): "
              + ", ".join(f"{r['craft']} (costs {money(r['spent'])}, counted at {money(r['brings'])})" for r in top))
    pools = {r["buyers_pool"] for r in rows}
    print(f"{len(rows)} crafts, {len(pools)} pools of buyers: crafts of one pool share its buyers, so their sales a day don't add up.")
    if late := [r["craft"] for r in rows if r["start_seen"] and (datetime.now(timezone.utc) - records_time(r["start_seen"])).days >= FRESH]:
        print(f"WARNING: the start of {len(late)} was last seen on sale {FRESH} days ago or more, so look at its price before buying: " + ", ".join(late))
    if old := [r["craft"] for r in rows if (datetime.now(timezone.utc) - records_time(r["priced_at"])).days >= FRESH]:
        print(f"WARNING: prices of {len(old)} are {FRESH} days old or more: find them again first")
    return 0


def records_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def bought_words(r: dict) -> list[str]:
    """What to buy: the lines that count, and how many others of each side it holds."""
    return [f"Buy: {r['start_rarity']} {r['base']}, item level {r['item_level']}+" + (f", with {'; '.join(x['text'].replace(chr(10), ' / ') + (' (locked)' if x['locked'] else '') for x in r['places'][0]['lines'] if x['good']) or 'nothing that counts'}" + (f"; at least {r['places'][0]['dps']:.0f} damage per second at 20% quality, from whatever lines" if r.get("any_hits") else "") if r["start"] else "") + (f"; and {rest}, whatever they are" if (rest := rest_of(r)) else "") + (f", none of its lines {' or '.join(no)}" if (no := free_of(r)) else "") + f". {r['start_listed']} like it were listed, last seen {r['start_seen'] or 'never'}." + (" Without a rune socket it needs an Artificer's Orb first, under 0.01 div." if {p["use"] for p in r["places"]} & {n for n, in craft_rules.tables().execute("select rune from craft_opener")} else "")]


def judged(r: dict) -> str:
    """The faults saved with a run and what its readers said: without them a run with three faults looked clean."""
    state = {"passed": "Readers passed it", "failed": "READERS FAILED IT: don't offer it", "page": "Readers of the craft passed it, those of its page didn't: say so beside it", "waiting": "NOT READ YET: no result to hand over before two readers of the craft and two of its page pass it"}[reviewed(r["id"])]
    said = [f"  {x['part']}, {x['reviewer']}: {x['verdict']}" + (f", {x['why']}" if x["why"] else "") for x in asked("select * from craft_review where run = ? order by at", (r["id"],))]
    return "\n".join([f"FAULTS: {r['faults']}" if r.get("faults") else "Faults found by the tool: none", state, *said])


def cmd_show(a) -> int:
    r = route(a.craft)
    print(headline(r))
    print(judged(r))
    print("\n".join(bought_words(r)))
    print(f"{unsold(r)}\nSteps (numbers are places the item can be at):")
    print("\n".join(steps(r)))
    print("Rests on:\n" + "\n".join(f"  {b['what']} [{b['basis']}]: {b['says']}" + (f" ({b['seen']})" if b["seen"] else "") for b in r["basis"] if not b["what"].startswith(ORDER)))   # hundreds of lines each: the page and craft_follow.py read them
    return 0


def cmd_links(a) -> int:
    """Price checks of what a craft ends as, likeliest first: the owner opens them, no tool does."""
    import craft_links
    r = route(a.craft)
    ends = sorted((p for p in r["places"] if not p["use"] and p["role"] == "sell"), key=lambda p: -p["met"])
    lines, shown = craft_links.picks(r["base"]), set()
    for p in ends:
        said, links = craft_links.links(r["base"], [(x["side"], x["text"]) for x in p["lines"] if x["good"]], lines)
        if links and said not in shown and len(shown) < a.ends:
            shown.add(said)
            print(f"{said} (sells for about {money(p['sells'])} div here)\n" + "\n".join(f"  [{what}]({url})" for what, url in links))
    if not shown:
        print("no result of this craft has a line the trade site can search for")
    return 0


def last_step(f: route_finder.Finder, start: dict, now: float) -> str:
    """Whether to sanctify an item that sells for `now` as it is, in words, or "" when that can't be said."""
    s = f.sanctified(start)
    if not s or now <= 0:
        return ""
    now = max(now, f.value(f.prices, f.engine.look([start]))[0])   # this very item: its place can hold weaker ones, and sanctifying then looked like a gain
    pays, worse = s["brings"] - s["cost"] > 1.03 * now, sum(b - s["cost"] < now for b in s["all"]) / len(s["all"])
    return (f"sanctifying it ({route_finder.SANCTIFY} + Divine Orb, {money(s['cost'])} div) {'pays on average' if pays else 'does not pay'}: it then sells for {money(s['brings'])} on average and {money(s['typical'])} in the middle instead of {money(now)}, and {worse:.0%} end worse off"
            + (f". Its +levels go up {s['up']:.0%} and down {s['down']:.0%} of the time" if s["up"] else "") + ". Nothing can be crafted on it afterwards")


def like_it(got: list[tuple[str, float, list[str]]]) -> str:
    """The owner's own sales of finished items like this, in words."""
    where, div = ", ".join(f"{n} {b}" for b, n in Counter(b for b, _, _ in got).most_common()), [d for _, d, _ in got]
    return f"{len(got)}, on any base of the slot ({where}): {min(div):.3g} to {max(div):.3g} divines, {statistics.median(div):.3g} in the middle. Each: " + "; ".join(f"{d:.3g} with {', '.join(has)}" for _, d, has in sorted(got, key=lambda x: x[1]))


def cmd_next(a) -> int:
    aim = aim_of(a)
    if a.own and not (aim and a.sells):
        raise SystemExit("--own needs the finished item and --sells: what finishing one costs. `find ... --own` prints the whole command")
    text = sys.stdin.read() if a.item == "-" else Path(a.item).read_text(encoding="utf-8")
    item, _ = listings.read_item(text)
    if item["corrupted"]:
        raise SystemExit("It is corrupted, so nothing more can be done to it. Price it: python tools/item_value.py")
    f = route_finder.Finder(item["base"], int((re.search(r"Item Level: (\d+)", text) or [0, 82])[1]), say=lambda t: print(t, file=sys.stderr, flush=True), honest=False, held=text, aim=aim)
    start = f.engine("read", text=text) | {"cost": 0.0, "listed": 0, "seen": None, "why": "the item itself"}
    if aim and aim.met(f.engine.look([start])[0]):
        print("FINISHED: it has everything you named.")
        f.close()
        return 0
    f.look_around([start], a.places, keep=1)
    r, do = f.judged(0, 800), f.engine("choices", start=start, plan=f.plans[0][1], most=4)
    now = f.sell.get(f.keys[0], 0.0)
    print(f"As it is: {route_finder.words(f.engine.look([start])[0])}\nSelling it now: about {money(now)} div")
    if aim and not a.own and (got := f.sold_like_it()):
        print(f"Own sales of what you named: {like_it(got)}." + ("" if a.sells else f" If a finished one will sell like those, say so: --sells {statistics.median(d for _, d, _ in got):.3g}"))
    if not do or f.plans[0][2] <= now + 0.02:
        print("START OVER with a new one and sell this: finishing it costs more than a new one does." if a.own else "SELL IT: nothing you can do to it is worth more on average.")
    else:
        d = do[0]
        ahead = (f"About {money(aim.sells - r['brings'] + r['spent'])} div more until one is finished, starting over included; starting over now would be {money(aim.sells - now)}." if a.own else
                 f"Going on brings {money(r['brings'] - r['spent'])} after costs on average, {money(r['typical'])} in the middle; 1 in 10 spends over {money(r['spent_bad'])}.")
        print(f"GO ON: {' with '.join([d['use'], ' and '.join(d['omens'])] if d['omens'] else [d['use']])}" + (f", marking “{d['mark']}”" if d["mark"] else "") + f" ({money(d['cost'])} div). {ahead}")
        print("Next best: " + "; ".join(f"{' + '.join([x['use'], *x['omens']])} {money(x['worth'])}" for x in do[1:]))
    if last := last_step(f, start, now):
        print(f"As a last step: {last}")
    if a.paid:
        print(f"What was paid ({money(a.paid)}) doesn't change this: it is spent either way.")
    f.close()
    return 0


def last_steps(base: str, hours: float, bank: float) -> list[dict]:
    """Every rare of a base that was for sale in the last hours and has a place free, with the one bone or exalt that brings most on it when the result is sold at once. Prices are the lower of two
    halves of the listings; the line to take is picked by the other half, so that no luckily high price picks itself."""
    f = route_finder.Finder(base)
    try:
        since, fixed, out = datetime.now(timezone.utc) - timedelta(hours=hours), market.sanctified(), []
        for r in f.rows:
            own = market.lines(r, f.pairs)
            if r["base"] != base or r["corrupted"] or r["time"] < since or r["div"] > bank or r.get("id") in fixed or market.rarity(own) != "rare" or any(sum(x["side"] == s for x in own) > n for s, n in f.places.items()):
                continue
            start = {"rarity": "rare", "lines": own, **market.socketed(r), "ilvl": int(r.get("ilvl") or f.level), "cost": r["div"]}
            ways = f.engine("lasts", start=start)
            if not ways:
                continue
            shown = f.engine.look([start]) + [e for w in ways for e in w["ends"]]
            picks, tests = f.value(f.prices, shown), f.value(f.judge, shown)
            if min(picks[0], tests[0]) > route_finder.TWICE * r["div"] + 1:   # the prices are wrong about that kind of item, and any step on it would look like a profit
                continue
            at, best = 1, None
            for w in ways:
                pick, test = (v[at:at + len(w["ends"])] for v in (picks, tests))
                at += len(w["ends"])
                took = [(max(ends, key=pick.__getitem__), p) for ends, p in w["sets"]]
                brings = min(sum(v[i] * p for i, p in took) for v in (pick, test))
                least = [min(pick[i], test[i]) for i in range(len(pick))]
                paid = r["div"] + w["cost"]
                ends = Counter()
                for i, p in took:
                    ends[w["ends"][i]["lines"][-1][0].replace("\n", " / ")] += p
                row = {"ask": r["div"], "lines": [x["text"].replace("\n", " / ") + " (locked)" * x["locked"] for x in own], "use": " with ".join([w["use"], *w["omens"]]), "cost": w["cost"], "profit": brings - paid, "now": min(picks[0], tests[0]),
                       "loses": sum(p for i, p in took if least[i] < paid), "nets": [[p, least[i] - paid] for i, p in took], "base": base, "ends": ends.most_common(3), "time": r["time"]}
                if best is None or row["profit"] > best["profit"]:
                    best = row
            out.append(best)
        return sorted(out, key=lambda x: -x["profit"])
    finally:
        f.close()


def one_load(rows: list[dict]) -> str:
    """The best of these half-finished rares that go into one inventory together with what is used on them, and what the usual load makes: a very fast craft counts as a whole."""
    load: list[dict] = []
    for r in sorted(rows, key=lambda r: -r["profit"]):
        kinds = {x for y in [*load, r] for x in y["use"].split(" with ")}
        if craft_batch.fits([y["base"] for y in [*load, r]], [[k, 1.0] for k in kinds]):
            load.append(r)
    if len(load) < 2:
        return "Too few pay for a load of them."
    made = craft_batch.drawn([r["nets"] for r in load])
    usual, least = made[len(made) // 2], craft_batch.rule("total")
    return (f"One inventory of the best {len(load)} ({', '.join(f'{n} {b}' for b, n in Counter(r['base'] for r in load).most_common())}): costs {money(sum(r['ask'] + r['cost'] for r in load))}, the usual load makes {money(usual)} by the finder's prices, "
            f"1 in 10 less than {money(made[len(made) // 10])}. {'ENOUGH if those prices hold: search finished ones first, they fell to a fiftieth on 2027-01-02' if usual >= least else 'NOT ENOUGH'}: a very fast craft has to make about {least:g} in all.")


def cmd_finish(a) -> int:
    """Half-finished rares one step from done: which of those on sale pay, and for how much. A short craft lives off many such starts, not off one."""
    since = datetime.now(timezone.utc) - timedelta(hours=a.fresh)
    fresh, found = Counter(r["base"] for r in market.every() if r["time"] >= since and not r["corrupted"] and r["div"] <= a.bank), []
    for base in a.base or sorted((b for b in priced_bases() if fresh[b] >= 5), key=lambda b: -fresh[b]):   # with fewer, no search for its starts was made
        try:
            rows = last_steps(base, a.fresh, a.bank)
        except SystemExit as e:
            print(f"{base}: {e}")
            continue
        pays = [r for r in rows if r["profit"] >= a.least]
        found += pays
        print(f"{base}: {len(rows)} with a place free seen in the last {a.fresh:g} h, {len(pays)} make {a.least:g} div or more" + (f", {statistics.median(r['profit'] for r in pays):.1f} in the middle" if pays else f"; the best {rows[0]['profit']:+.1f}" if rows else ""), flush=True)
        for r in pays[:a.show]:
            print(f"  {r['profit']:+.1f} div, loses {r['loses']:.0%}: pay {money(r['ask'])} (sells as it is for {money(r['now'])}), then {r['use']} ({money(r['cost'])})\n      {'; '.join(r['lines'])}\n      most often: " + ", ".join(f"{t} {p:.0%}" for t, p in r["ends"]))
    print(one_load(found))
    print("Before you build on one: what do finished ones ask today (a search of them), and is the start still there?")
    return 0


def cmd_fracture(a) -> int:
    """Every way to lock a line, its odds, and what the item is worth to you with each line locked, going on or selling, beside leaving it as it is."""
    text = sys.stdin.read() if a.item == "-" else Path(a.item).read_text(encoding="utf-8")
    item, _ = listings.read_item(text)
    if item["corrupted"]:
        raise SystemExit("It is corrupted, so no line can be locked any more")
    f = route_finder.Finder(item["base"], int((re.search(r"Item Level: (\d+)", text) or [0, 82])[1]), say=lambda t: print(t, file=sys.stderr, flush=True), honest=False, held=text, aim=aim_of(a))
    start = f.engine("read", text=text) | {"cost": 0.0, "listed": 0, "seen": None, "why": "the item itself"}
    ways = f.engine("locks", start=start)
    orb = next((w for w in ways if w["use"] == "Fracturing Orb"), None)
    locked = [start | {"lines": [x | {"locked": n == y["at"]} for n, x in enumerate(start["lines"])]} for y in (orb["lines"] if orb else [])]
    f.look_around([start, *locked], a.places, keep=1 + len(locked))
    worth = [f.judged(n, 500)["profit"] if n in f.plans else 0.0 for n in range(1 + len(locked))]   # they cost nothing here, so it is all that is left after what is still to pay
    worth = [max(w, f.sell.get(k, 0.0)) for w, k in zip(worth, f.keys)]
    print(f"As it is: {route_finder.words(f.engine.look([start])[0], f.places)}\nWorth without a new lock, at its best use or sold: {money(worth[0])} div")
    for w in ways:
        print(f"{w['use']} ({money(w['cost'])} div): " + (f"no. {w['no']}" if w["no"] else "yes, on a line you pick, but the lock is the random line of that side that replaces it" if w["picks"] else f"yes, on a random one of {len(w['lines'])} lines"))
    if locked:
        for y, v in zip(orb["lines"], worth[1:]):
            print(f"  {y['chance']:.0%} locks {y['text']!r}: worth {money(v)}")
        mean = statistics.fmean(worth[1:]) - orb["cost"]
        print(f"{'WORTH IT' if mean > worth[0] + 0.02 else 'NOT WORTH IT'}: with the orb {money(mean)} div on average after its cost, without it {money(worth[0])}")
    if any(w["picks"] and not w["no"] for w in ways):
        print("Marks are part of what the item is worth above: `next` says when to use one.")
    f.close()
    return 0


def cmd_vaal(a) -> int:
    """What a Vaal Orb makes of a copied item, result by result, and what an Orb of Sacrifice makes of each enchanted one."""
    text = sys.stdin.read() if a.item == "-" else Path(a.item).read_text(encoding="utf-8")
    item, _ = listings.read_item(text)
    if re.search(r"^(Mirrored|Sanctified)$", text, re.M) or not re.search(r"^Rarity: Rare", text, re.M):
        raise SystemExit("this works out a rare that isn't mirrored or sanctified; uniques: crafting/corruption")
    orb = craft_vaal.ORBS.get(craft_vaal.kind_of(item["base"]))
    cost = {n: p + market.gold().get(n, 0) for n, p in craft_sim.material_prices()["div"].items()}
    if item["corrupted"]:
        lines = [t for m, t, _ in map(listings.split_mod, item["mods"]) if m == "E"]
        known = {market.shape(line): line for line, _ in craft_vaal.enchantments(item["base"])}
        now = craft_vaal.price(item)
        print(f"As it is: about {money(now or 0)} div")
        bare = item | {"mods": [m for m in item["mods"] if listings.split_mod(m)[0] != "E"]}
        for line in lines:
            if got := craft_vaal.sacrificed(bare, known.get(market.shape(line), "")):
                print(f"{orb} ({money(cost.get(orb, 0))} div): {line} becomes {got[0]}, and one random line that isn't fractured goes: worth {money(got[1] or 0)} on average")
            else:
                print(f"{orb}: nothing is known to upgrade {line!r}")
        return 0
    level = int((re.search(r"Item Level: (\d+)", text) or [0, 82])[1])
    needs = ["Vaal Orb", *(["Omen of Corruption"] if a.omen else []), *([orb] if a.sacrifice else [])]
    if missing := [n for n in needs if n not in cost]:
        print(f"WARNING: no saved price of {', '.join(missing)}, so it counts as free: python tools/craft_sim.py show")
    worth = craft_vaal.beside(item)
    now, found = craft_vaal.price(item) or 0.0, craft_vaal.results(item, level, a.omen, worth)
    paid = sum(cost.get(n, 0) for n in needs[:2 if a.omen else 1])
    print(f"Sold as it is: about {money(now)} div. After a Vaal Orb{' with the Omen of Corruption' if a.omen else ''} ({money(paid)} div):")
    total = 0.0
    for r in found:
        best, more = r.price or 0.0, ""
        if r.line and a.sacrifice and (up := craft_vaal.sacrificed(item, r.line, worth)):
            after = (up[1] or 0) - cost.get(orb, 0)
            more, best = f"; with {orb} ({money(cost.get(orb, 0))}) {up[0]} and a line less: {money(up[1] or 0)}", max(best, after)
        total += r.chance * best
        print(f"  {r.chance:4.0%} {r.line or r.kind}: {money(r.price or 0)}{more}")
    print(f"On average {money(total - paid)} after its cost, {'more' if total - paid > now else 'less'} than now; {sum(r.chance for r in found if (r.price or 0) < now):.0%} of the results are worth less as they come. Nothing can be crafted on it afterwards.")
    print("Rests on: each kind of result as likely as the next [assumed: guides say about 25% each, nobody has counted; crafting/corruption], each enchantment alike [game tables], prices from item_value.py, each result against the same item corrupted and unchanged: asks, not sales. "
          "One more socket is counted as worth nothing by itself." + (" What an Orb of Sacrifice does is likely, not proven [S-0571]." if a.sacrifice else ""))
    return 0


CAUSES_OF = {"craft": "craft", "page": "craft-page", "use": "craft-use"}      # the list of causes (review_causes.py) of each part
ASKS = {"craft": """Can the start be bought today at that price, and do finished ones of that strength really ask and sell for what the plan says? What would a good crafter do with this base instead: another start, a bone, a fracture, an essence, selling earlier, going further?
Does every step do what the plan says by the game's rules, and does every result, a miss too, have the best next step?""",
        "page": """Somebody has the item in hand, or the three lines of a reveal before them: does the page always tell what to do with THIS item? Try it with items of your own, weak and strong, and with offers that seldom come up.
Of two items that differ in one roll the better one is never worth less, and one item gets one answer by every road. Can the base be bought from the page alone, and do its costs, chances and prices agree with the plan and with each other?"""}


NEAR_COPY, TODAY, RIVALS = 0.9, 1.0, 3   # of each roll; days; so many near copies on sale say what it sells for


def rivals(r: dict) -> tuple[list[float], dict]:
    """What near copies of the item the craft brings most with ask, cheapest first, on every base of its kind, and that place. A near copy has each of its good lines at nine tenths of the roll at least."""
    sold = [p for p in r["places"] if not p["use"] and p["role"] == "sell"]
    top = max(sold, key=lambda p: p["met"] * p["sells"])
    want = [(market.shape(x["text"]).lstrip("+"), size(x["text"])) for x in top["lines"] if x["good"]]
    now = datetime.now(timezone.utc)
    has = lambda x: {k.lstrip("+"): size(v) for k, v in x["words"].items()}  # noqa: E731
    near = [x for x in market.kept(r["pool"]) if not x["corrupted"] and (now - x["time"]).total_seconds() < FRESH * 86400]
    return sorted(x["div"] for x in near if (own := has(x)) is not None and all(own.get(k, 0) >= NEAR_COPY * v for k, v in want)), top


def size(text: str) -> float:
    n = [float(v) for v in re.findall(r"\d+(?:\.\d+)?", text.split("\n")[0].split(" / ")[0])]
    return sum(n) / len(n) if n else 1.0


def unsourced(r: dict) -> str:
    """A number nobody has a source for, on which what the craft costs depends. 7 catalysts to 34% quality was made up, and the 34 they take ate the profit of an amulet (2027-01-01)."""
    row = next((b for b in r["basis"] if b["what"] == "how many catalysts" and b["basis"] == "assumed"), None)
    return f"it rests on a number nobody has a source for, {row['what']}: {row['says']}" if row else ""


def unpriced(r: dict) -> str:
    """Why what the craft brings most with has no price that can be trusted: too few like it were on sale."""
    top = max((p for p in r["places"] if not p["use"] and p["role"] == "sell"), key=lambda p: p["met"] * p["sells"])
    got = market.sure(r["base"], [x["text"] for x in top["lines"]], top.get("dps"))
    return got["words"] if got["level"] == "none" else ""


def too_few(r: dict) -> str:
    """Fewer wearers than could buy what is made, by the line of the finished item that the fewest wear."""
    import craft_page   # imports this file
    line, n = min(craft_page.wanted_by(r), key=lambda x: x[1], default=("", math.inf))
    return f"only {n} characters of level 95 and more wear {line} on such an item at all: too few buyers" if n < BUYERS else ""


def stronger_bases(r: dict) -> str:
    """Bases of the same kind that hit as hard, on which the same craft makes more or was never looked for: an imperial sword failed as the same one started cheaper on a messer (2027-01-01)."""
    bases, hits = craft_sim.bases(), lambda b: sum(map(sum, b["hit"].values())) * b["rate"]  # noqa: E731
    own = bases[r["base"].lower()]
    if not own.get("hit") or not any(p.get("dps") for p in r["places"]):
        return ""
    aim, out = levels_of(r["craft"]), []
    for b in bases.values():
        if b["pool"] != own["pool"] or b["kind"] != own["kind"] or b["name"] == own["name"] or not b.get("hit") or hits(b) < hits(own):
            continue
        runs = [x for x in asked("select craft, at, promised from craft_run where base = ? and start_rarity = ? and id not in (select run from craft_withdrawn) order by at", (b["name"], r["start_rarity"])) if levels_of(x["craft"]) == aim]
        looked = asked("select max(at) as at from craft_run where base = ?", (b["name"],))[0]["at"]
        if not looked or (datetime.now(timezone.utc) - records_time(looked)).total_seconds() > FRESH * 86400:
            out.append(f"{b['name']} hits as hard and was not searched in the last {FRESH} days")
        elif runs and runs[-1]["promised"] > 1.1 * (r["promised"] or 0):
            out.append(f"the same craft makes {runs[-1]['promised']:.1f} on a {b['name']}, and {r['promised']:.1f} on this one")
    return "; ".join(out)


def levels_of(craft: str) -> tuple[str, ...]:
    return tuple(x for x in craft.split("--")[2:] if "to-level-of" in x)


def unready(r: dict, made: dict) -> list[str]:
    """Why no reader gets this craft yet. Eight of the first 17 failed on prices nobody had looked up, or paid only on average (2027-01-01). made: it as the app's page has it, whose figures count."""
    out, kind, now = [], length(r), datetime.now(timezone.utc)
    least = craft_rules.goal(kind)
    last, listed = (made.get("seen"), made.get("listed")) if made.get("calc") else (r["start_seen"], r["start_listed"])   # a weapon's page is made from what is on sale now, not when it was found
    old = (now - records_time(last)).total_seconds() / 86400 if last else math.inf
    if old > TODAY or not listed:
        out.append("nobody has looked today what the start costs: " + (f"last seen {old:.0f} days ago" if listed else "none was ever seen on sale") + ". Ask for a search of it (craft_starts.py)")
    if not made.get("calc"):   # a weapon's page is made from today's asks as it is
        asks, top = rivals(r)
        if len(asks) < RIVALS:
            out.append(f"only {len(asks)} near copies of the finished item are saved from the last {FRESH} days, on any base: ask for a search of them")
        elif asks[1] < 0.8 * top["sells"]:
            out.append(f"near copies of the finished item ask {asks[0]:g} and {asks[1]:g} div, and the plan sells it at {top['sells']:.1f}")
    out += [x for x in (unsourced(r), unpriced(r), too_few(r), stronger_bases(r)) if x]
    b = made.get("batch")   # several made at once, as the owner makes them: then the usual batch counts, not the usual one (he wants to make several at a time; decided 2027-01-01)
    if b and craft_batch.pays(b, made.get("uses"), least):
        if b["third"] < 0:
            out.append(f"{b['n']} made together lose money if all sell for a third less: {b['third']:.1f} div each")
        return out
    if min(made["sure"], made["middle"]) < least:
        out.append(f"a {kind} craft has to make {least:g} div on average and with ordinary luck: this one makes {made['sure']:.1f} and {made['middle']:.1f}" + (f", and {b['n']} made together usually {b['each']:.1f} each, {b['total']:.0f} in all" if b else ""))
    if (made.get("third") or 0) < 0 or made.get("third") is None and careful(r) < 0:
        out.append(f"it loses money if the finished items sell for a third less: {made.get('third') if made.get('third') is not None else careful(r):.1f} div")
    return out


def cmd_review(a) -> int:
    """Save what one reader said, or print what a reader gets: what to ask of it, and the craft without the finder's reasons."""
    import review_causes
    r = route(a.craft)
    if not a.verdict:
        by = [x["verdict"] for x in asked("select verdict, max(at) from craft_review where run = ? and part = 'craft' group by reviewer", (r["id"],))]
        ready = by.count("pass") >= PASSED["craft"]
        if a.part in ("page", "use") and not ready and not a.anyway:   # the owner, 2027-01-02: the page may be read on any older craft until it passes
            raise SystemExit(f"Not yet: whether the craft is worth making comes first. {by.count('pass')} of {PASSED['craft']} readers of the craft passed it")
        a.part = a.part or ("page" if ready else "craft")
        import craft_page   # imports this file
        import prices
        import craft_weapon
        made = craft_page.page([r | {"sure": min(r["profit"], r["promised"] or 0), "sure_day": 0.0}], [], prices.Book().rate("c"))["crafts"][0]
        if not a.anyway and (why := unready(r, made)):
            raise SystemExit("NOT READY FOR READERS:\n- " + "\n- ".join(why) + "\nFind another craft, or say why this one is read all the same: --anyway \"<why>\"")
        if held := review_causes.gate(CAUSES_OF[a.part], r["craft"]):
            raise SystemExit(held)
        if a.part == "use":
            print(f"{r['name']}. What its one reader gets who uses the page:\n\n{review_causes.USE_HOW}\n" + "\n".join(f"- {k}: {v}" for k, v in review_causes.USE.items()) + f"\n{review_causes.USE_FAILS}\n\nAnswer first: would you use this instead of a notepad, "
                  f"and why? Then the eight, VERDICT: pass or fail, one line for each cause, the worst first: <the cause, what it does to you, what you counted> | <the one change that ends the whole kind> | {review_causes.FORM}, then what works and has to stay, and slips in one line.\n"
                  f"Only when your verdict stands, read on.\n\n{review_causes.known_text('craft-use')}")
            return 0
        said = lambda part: subprocess.run([sys.executable, str(Path(__file__).with_name("last_read.py")), "brief", part], capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()  # noqa: E731   run, not imported: it reads receipts, which read crafts
        print("\n\n".join(f"What a reader of the {part} gets first:\n{said(part)}\n{asks}" for part, asks in ASKS.items() if a.part in (None, part)) + "\n")
        if craft_weapon.can(r):   # its figures and steps are the page's: the finder's plan names other starts and higher prices, and a reader would take them for the craft's
            print((craft_weapon.batch_words(r, made["batch"], made["uses"]) + "\n\nOne of them alone, and every step:\n" if made.get("batch") else "") + craft_weapon.told(r))
        else:
            print(r["name"] + "\n" + "\n".join(bought_words(r) + steps(r)) + f"\nClaimed: {money(min(r['profit'], r['promised']))} div profit on average, {money(r['typical'])} in the middle, loses {r['loses']:.0%} of the time, spends {money(r['spent'])} and 1 in 10 over {money(r['spent_bad'])}")
        print(f"\nAnswer with WORTH: yes or no, VERDICT: pass or fail, and one line for each cause: <the cause> | <where> | {review_causes.FORM}. Only when your verdict stands, read on.\n\n{review_causes.known_text(CAUSES_OF[a.part])}")
        return 0
    if not (a.reviewer and a.part and a.why):
        raise SystemExit("--verdict needs --part, --reviewer and --why")
    if a.verdict == "fail" and not a.found:
        raise SystemExit(f"a fail names its causes: --found \"<the cause> | {review_causes.FORM}\" for each, as the reader sorted them. So does a pass with a fault in it, which then doesn't count as clean")
    if a.part == "use":
        a.why = f"{a.why} {review_causes.used(a.use, a.verdict)}"
    found = [review_causes.sorted_found(CAUSES_OF[a.part], x) for x in a.found]
    was = reviewed(r["id"])
    records.add("craft-reviews", {"run": r["id"], "at": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}", "reviewer": a.reviewer, "part": a.part, "verdict": a.verdict, "why": a.why})
    now = reviewed(r["id"])
    if "passed" in (was, now) and was != now:   # the app shows passed ones alone, and writing them takes a minute
        to_app()
    print(f"saved. {r['craft']}: {now}")
    if found:
        print(review_causes.saw(CAUSES_OF[a.part], r["craft"], review_causes.version_of(r["id"], "craft*.py"), found, a.reviewer))
    return 0


def cmd_withdraw(a) -> int:
    found = asked("select id, craft from craft_run where ? in (id, craft) and id not in (select run from craft_withdrawn)", (a.run,))
    if not found:
        raise SystemExit(f"no saved run or craft is called {a.run!r}, or it is withdrawn already")
    records.add("craft-withdrawn", *({"run": r["id"], "at": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}", "why": a.why} for r in found))
    to_app()
    print(f"withdrew {len(found)} run{'s' if len(found) > 1 else ''} of {found[0]['craft']}")
    return 0


def cmd_batch(a) -> int:
    """One shopping list for several crafts made together, and how far the profit of the whole batch spreads."""
    import craft_page
    import craft_weapon
    import prices
    for craft in [x for x in a.crafts if not re.search(r":\d+$", x)]:   # no number given: as many as are on sale and sell
        r = route(craft)
        c = craft_page.page([r | {"sure": min(r["profit"], r["promised"] or 0), "sure_day": 0.0}], [], prices.Book().rate("c"))["crafts"][0] if craft_weapon.can(r) else {}
        print(craft_weapon.batch_words(r, b, c["uses"]) if (b := c.get("batch")) else f"{r['name']}: no batch can be worked out. It isn't a weapon that sells by its damage, or fewer than two of its bases are on sale and sell in {craft_weapon.SELLS_IN} days. Say how many: {craft}:3")
    asks = [(x.rpartition(":")[0], int(x.rpartition(":")[2])) for x in a.crafts if re.search(r":\d+$", x)]
    if not asks:
        return 0
    bill, all_in, made, spread = {}, 0.0, 0.0, 0.0
    for craft, n in asks:
        r = route(craft)
        for p in r["places"]:
            for x in [p["use"], *p["omens"]] if p["use"] and p["use"] != "Reveal" else []:
                bill[x] = bill.get(x, 0.0) + n * p["met"]
        all_in, made, spread = all_in + n * r["spent"], made + n * min(r["profit"], r["promised"]), spread + n * r["error"] ** 2 * r["tries"]
        print(f"{n} x {r['name']}: {n * r['start_cost']:,.1f} div for {r['start_rarity']} {r['base']}, item level {r['item_level']}+" + (f", with {r['start']}" if r["start"] else ""))
    print("Materials for average luck, over all of them:")
    print("\n".join(f"  {math.ceil(k - 0.05):>4} {x}" for x, k in sorted(bill.items(), key=lambda b: -b[1]) if k >= 0.05))
    print("  and a few of what only a rare turn needs: `show` and `next` say what")
    worst = made - 1.28 * math.sqrt(spread)
    print(f"All together: spends {money(all_in)} div on average, starts included, and makes {money(made)}. 1 batch in 10 makes less than about {money(worst)}. Buy half of the materials first: some items end early.")
    return 0


def cmd_tried(a) -> int:
    r = route(a.craft)
    now = datetime.now(timezone.utc)
    records.add("craft-tries", {"id": f"try-{now:%Y%m%dT%H%M%S}-{secrets.token_hex(2)}", "craft": r["craft"], "run": r["id"], "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "account": a.account, "spent": a.spent, "ended": a.ended,
                                "brought": "" if a.brought is None else a.brought, "item_id": a.item or "", "item": a.lines or "", "note": a.note or ""})
    to_app()
    print(f"saved a try of {r['craft']}")
    return 0


def played(places: list[dict], start: float, brings: list[float], runs: int = 20000) -> dict:
    """The money side of a craft that goes from place to place with known chances until one with nothing left to do, sold at one of `brings`."""
    dice, spent, met = random.Random(1), [], [0] * len(places)
    for _ in range(runs):
        paid, n = start, 1
        while (p := places[n - 1])["use"]:
            met[n - 1] += 1
            paid, n = paid + p["cost"], dice.choices([x for x, _ in p["to"]], [c for _, c in p["to"]])[0]
        met[n - 1] += 1
        spent.append(paid)
    made = sorted(dice.choice(brings) - s for s in spent)
    spent.sort()
    worth = [statistics.mean(brings)] * len(places)   # of standing at a place: what the sale brings less what is still to pay
    for _ in range(5000):
        worth = [sum(c * worth[x - 1] for x, c in p["to"]) - p["cost"] if p["use"] else w for p, w in zip(places, worth)]
    return {"tries": runs, "profit": statistics.mean(made), "error": statistics.stdev(made) / math.sqrt(runs), "typical": made[runs // 2], "loses": sum(x < 0 for x in made) / runs, "promised": statistics.mean(made),
            "spent": statistics.mean(spent), "spent_bad": spent[9 * runs // 10], "spent_worst": spent[99 * runs // 100], "lost_bad": min(0.0, made[runs // 10]), "brings": statistics.mean(brings), "met": [m / runs for m in met], "worth": worth}


def could_exist(base: str, level: int, lines: str, unlisted: str = "") -> None:
    """Stops a finished item typed in by hand that affix_check.py says can't be: two modifiers of one group, a fourth prefix, a roll above its item level. A line that no list has for the base stops it too, unless the caller says why it is there (a tablet, an unlisted modifier)."""
    import affix_check
    found = affix_check.check_item("\n".join(["Rarity: RARE", "Finished", base, f"Item Level: {level}", "Implicits: 0", *(x.strip() for x in lines.split(";") if x.strip())]))
    if unlisted:
        print("".join(f"{how}: {why}. The caller says: {unlisted}\n" for how, why in found if how != "FAIL"), end="")
    if bad := [why for how, why in found if how == "FAIL" or not unlisted]:
        raise SystemExit("the finished item can't exist: " + "; ".join(bad) + ". Give --sell its lines as the game writes them, with ; between them, or say with --unlisted why a line is right that no list has")


def cmd_by_hand(a) -> int:
    """A craft the finder can't work out yet, saved like its finds: the chances are the caller's, prices and play are the tool's."""
    pool, now = listings.bases().get(a.base) or "", datetime.now(timezone.utc)
    if not pool:
        raise SystemExit(f"{a.base} isn't a base")
    index = craft_sim.material_prices()
    cost = {n: p + market.gold().get(n, 0) for n, p in index["div"].items()}
    could_exist(a.base, a.ilvl, a.sell, a.unlisted)
    places = []
    for n, step in enumerate([*a.step, a.sell], 1):
        looks, use, omens, to = [x.strip() for x in (step.split("|") + ["", "", ""])[:4]]
        omens = [o.strip() for o in omens.split(",") if o.strip()]
        if missing := [x for x in [use, *omens] if x and x not in cost]:
            raise SystemExit(f"no price for {', '.join(missing)}: name it as the exchange does")
        places.append({"n": n, "looks": looks, "use": use or None, "omens": omens, "cost": sum(cost[x] for x in [use, *omens] if x), "to": [(int(x.split(":")[0]), float(x.split(":")[1])) for x in to.split(",")] if to else [(n + 1, 1.0)]})
    used = list(dict.fromkeys(x for p in places for x in [p["use"], *p["omens"]] if x))
    if bad := craft_rules.impossible([a.base], a.ilvl, list(map(craft_rules.key_of, used)), []):
        raise SystemExit("this can't be made: " + "; ".join(bad))
    for name in used:
        if adds := craft_rules.adds(name, pool):
            print(f"{name} adds: {' or '.join(adds)}")
    money_side = played(places, a.start_cost, a.brings)
    met, worth, start = money_side.pop("met"), money_side.pop("worth"), {"rarity": "rare", "lines": [{"text": x.strip()} for x in a.start.split(";")]}
    craft, day = craft_id(a.base, start) + "--by-hand", f"{now:%Y-%m-%dT%H:%MZ}"
    run, (sells, *paced) = f"{craft}@{now:%Y%m%dT%H%M%S}", (a.sells_day, "assumed", "typed by whoever saved it") if a.sells_day else market.pace(market.own_sales(pool), a.base, min(5, round(statistics.mean(a.brings) / 2, 1)))
    row = {"id": run, "craft": craft, "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "name": a.name, "base": a.base, "pool": pool, "item_level": a.ilvl, "account": a.account, "bank": None, "start": a.start, "start_rarity": "rare", "start_cost": a.start_cost,
           "start_most": a.start_cost + money_side["profit"], "start_listed": a.listed, "start_seen": day, **money_side, "uses": sum(met) - 1, "proof": a.proof, "backed": 1.0, "buyers_pool": value_model.slot(pool), "buyers_day": None,
           "sells_day": sells, "profit_day": money_side["profit"] * min(sells, PLENTY), "priced_at": day, "game_version": "1.0.1",
           "places": [{"n": p["n"], "looks": p["looks"], "role": "go on" if p["use"] else "sell", "use": p["use"], "marks": None, "cost": p["cost"] if p["use"] else None, "met": m, "worth": w, "sells": 0.0 if p["use"] else money_side["brings"]} for p, m, w in zip(places, met, worth)],
           "omens": [{"n": p["n"], "omen": o} for p in places for o in p["omens"]], "leads": [{"n": p["n"], "to_n": n, "chance": c} for p in places if p["use"] for n, c in p["to"]],
           "lines": [{"n": 1, "at_line": k, "text": x["text"], "side": "prefix", "made": "roll", "locked": 0, "good": x["text"]} for k, x in enumerate(start["lines"], 1)]
                    + [{"n": p["n"], "at_line": k, "text": x.strip(), "side": "", "made": "roll", "locked": 0, "good": ""} for p in places[1:] for k, x in enumerate(p["looks"].split(";"), 1)],
           "basis": [{"what": "worked out by hand", "basis": "assumed", "says": a.says, "ref": "", "seen": day}, {"what": "sale price", "basis": "sales" if a.proof == "sales" else "market", "says": f"the average of {len(a.brings)} prices", "ref": "own_sale" if a.proof == "sales" else "listing_seen", "seen": day},
                     {"what": "materials", "basis": "market", "says": "what they sold for on the exchange, with the gold fee", "ref": "price, craft_material", "seen": index["at"]},
                     {"what": "how fast it sells", "basis": paced[0], "says": paced[1], "ref": "own_sale", "seen": day}]}
    if not a.dry:
        save([{k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()}])
        to_app()
    print(headline(row))
    print(unsold(row))
    return 0


def tries() -> list[dict]:
    """Every real try, with what was worked out for it."""
    return asked("select t.id, t.craft, t.at, t.account, t.spent, t.ended, t.brought, t.item, t.note, r.profit, r.spent as said_spent, r.brings as said_brings, r.name from craft_try t left join craft_run r on r.id = t.run order by t.at")


def to_app() -> None:
    """The app's copy of the saved crafts. Not having it written never stops a craft."""
    done = subprocess.run([sys.executable, str(Path(__file__).with_name("craft_page.py"))], capture_output=True, text=True, encoding="utf-8")   # run, not imported: the page asks for this file
    if done.returncode:
        print(f"the app's crafts weren't written ({(done.stderr.strip().splitlines() or ['no reason given'])[-1]}): python tools/craft_page.py", file=sys.stderr)


def cmd_record(a) -> int:
    rows = tries()
    done = [r for r in rows if r["brought"] is not None]
    for r in rows:
        print(f"{r['at'][:16]}  {r['name'] or r['craft']}: spent {money(r['spent'] or 0)} (worked out {money(r['said_spent'] or 0)}), {r['ended']}" + (f" for {money(r['brought'])} (worked out {money(r['said_brings'] or 0)})" if r["brought"] is not None else ""))
    print(f"{len(rows)} tries" + (f", {len(done)} with a result: {money(sum(r['brought'] - (r['spent'] or 0) for r in done))} div made, {money(sum(r['profit'] or 0 for r in done))} worked out" if done else ". None saved yet: `tried` saves one"))
    return 0




def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find")
    f.add_argument("base")
    f.add_argument("--bank", type=float, default=300.0)
    f.add_argument("--ilvl", type=int, default=82)
    f.add_argument("--places", type=int, default=1500, help="how many places to look at; more takes longer and finds longer routes")
    f.add_argument("--rarity", choices=("normal", "magic", "rare"), default="", help="only from starts of this kind: rare ones after a new search for them (craft_starts.py), as the others cost the same as before")
    f.add_argument("--deep", type=int, default=0, metavar="N", help="search the N best starts once more, each alone with as many places as all had together: twice as good a plan for a craft whose misses can be worked on")
    f.add_argument("--start", help="start from this and nothing else: a rare's lines with their rolls, ; between them, (locked) after a fractured one, (crafted) after a crafted one; \"magic: <lines>\" or \"white\"")
    f.add_argument("--start-cost", type=float)
    f.add_argument("--unseen", action="store_true", help="also from starts that no saved listing offers, each counted at 1 div: how far the profit carries says what one may cost. What pays gets a search (craft_starts.py --craft <id>)")
    f.add_argument("--account", default="main")
    f.add_argument("--dry", action="store_true", help="don't save")
    f.add_argument("--short", metavar="WHY", help="with --own: why the finished item needs fewer than all its lines, or none that only a bone gives")
    u = sub.add_parser("lines", help="every line a base can get, and which only a bone gives")
    u.add_argument("base")
    u.add_argument("--ilvl", type=int, default=82)
    e = sub.add_parser("sweep", help="every base there are prices for, on equal terms: a short search of each, one aimed at each of the dearest finished items, then a long one of the best (hours: run it in the background)")
    e.add_argument("--bank", type=float, required=True)
    e.add_argument("--quick", type=int, default=300, help="places looked at for each base")
    e.add_argument("--deep", type=int, default=16)
    e.add_argument("--openings", type=int, default=20, help="how many bases get a long search first because their finished items ask far more than making one should cost (tools/craft_targets.py)")
    e.add_argument("--keep", type=float, default=0, help="bases searched in the last so many hours keep what was found then: to go on after a stop")
    for q in (e, f):
        q.add_argument("--fresh", type=float, default=0, metavar="HOURS", help="only half-finished items of the very base that were for sale in the last so many hours, after a new search for them (craft_starts.py): most crafts fell because their start was gone")
    e.add_argument("--openings-only", action="store_true", help="only those: the bases were searched already")
    e.add_argument("--workers", type=int, default=3)
    d = sub.add_parser("finish", help="half-finished rares on sale that one bone or exalt makes worth selling: every one seen in the last hours, each with its own profit")
    d.add_argument("base", nargs="*", help="none: every base there are prices for")
    d.add_argument("--fresh", type=float, default=24, metavar="HOURS")
    d.add_argument("--bank", type=float, default=300.0)
    d.add_argument("--least", type=float, default=2.0, help="the profit worth showing")
    d.add_argument("--show", type=int, default=5)
    k = sub.add_parser("fracture", help="can a copied item get a locked line, with what odds, and is it worth it")
    k.add_argument("item", help="a file with the item as copied in game, or - for stdin")
    k.add_argument("--places", type=int, default=900)
    n = sub.add_parser("next")
    n.add_argument("item")
    n.add_argument("--paid", type=float)
    n.add_argument("--places", type=int, default=900)
    for x in (f, n):
        x.add_argument("--own", action="store_true", help="you keep the finished item: a failure is sold and begun again, and the answer is what it costs until one is finished")
        x.add_argument("--misses-worthless", action="store_true", help="with --own: count a failure as worth nothing, where such items hardly sell")
    for x in (f, k, n):
        x.add_argument("--want", action="append", default=[], metavar="LINE", help="with this you name the finished item: a line it must have, with the least roll (repeat it)")
        x.add_argument("--any", action="append", default=[], metavar="LINE", help="more lines, of which it needs --least (left out: all of them)")
        x.add_argument("--least", type=int)
        x.add_argument("--total", action="append", default=[], metavar="TOTAL", help=f"what its lines must come to together, at 20%% quality with iron runes in its free sockets: \"400 Energy Shield\" (repeat it; {', '.join(route_finder.TOTALS)})")
        x.add_argument("--sells", type=float, help="what a finished one really sells for, when you know better than the saved listings")
    v = sub.add_parser("vaal", help="what a Vaal Orb makes of a copied rare, and an Orb of Sacrifice after it, each result with its chance and price")
    v.add_argument("item", help="a file with the item as copied in game, or - for stdin; a corrupted one shows only the Orb of Sacrifice")
    v.add_argument("--omen", action="store_true", help="with the Omen of Corruption: something always changes")
    v.add_argument("--sacrifice", action="store_true", help="upgrade an enchantment afterwards, where that pays (half a minute more)")
    sub.add_parser("streak", help="how many crafts, and how many of their pages, had nothing wrong at their first review, in a row")
    w = sub.add_parser("withdraw", help="a saved craft rests on something wrong: never show it again")
    w.add_argument("run")
    w.add_argument("--why", required=True)
    y = sub.add_parser("review", help="without --verdict: what a separate reader gets. With it: save what that reader said")
    y.add_argument("craft")
    y.add_argument("--anyway", metavar="WHY", help="give it to readers though its prices or its profit don't pass: say why")
    y.add_argument("--part", choices=list(PASSED), help="craft: would you spend your own money on it. page: is what the app shows clear and true. use: can a person do it with this page")
    y.add_argument("--reviewer", help="a name for this reader; the same name again replaces what it said before")
    y.add_argument("--verdict", choices=("pass", "fail"))
    y.add_argument("--why")
    y.add_argument("--use", action="append", default=[], metavar="WORD=ANSWER", help="use: how each task went, works, works with effort or fails, and what was counted")
    y.add_argument("--found", action="append", default=[], metavar="CAUSE", help="each cause of a fail as the reader sorted it: <the cause> | <bug or source> | <same: id, or new: id>")
    m = sub.add_parser("batch", help="one shopping list for several crafts made together")
    m.add_argument("crafts", nargs="+", metavar="CRAFT:COUNT")
    b = sub.add_parser("best")
    b.add_argument("--bank", type=float, default=math.inf)
    b.add_argument("--slot", default="")
    b.add_argument("--kinds", action="store_true", help="the best craft of each kind of item, read or not, with how many characters wear one")
    s = sub.add_parser("show")
    s.add_argument("craft")
    l = sub.add_parser("links", help="trade links that price what a craft ends as, whichever line got which tier")
    l.add_argument("craft")
    l.add_argument("--ends", type=int, default=3, help="how many different results, likeliest first")
    t = sub.add_parser("tried")
    t.add_argument("craft")
    t.add_argument("--spent", type=float, required=True)
    t.add_argument("--ended", choices=ENDS, required=True)
    t.add_argument("--brought", type=float)
    t.add_argument("--item")
    t.add_argument("--lines")
    t.add_argument("--note")
    t.add_argument("--account", default="main")
    h = sub.add_parser("by-hand", help="save a craft the finder can't work out yet, with its chances; the tool prices and plays it")
    h.add_argument("base")
    h.add_argument("--name", required=True)
    h.add_argument("--start", required=True, help="its lines with ; between them")
    h.add_argument("--start-cost", type=float, required=True)
    h.add_argument("--listed", type=int, required=True, help="how many such starts were on sale")
    h.add_argument("--step", action="append", required=True, help="looks | use | omen, omen | place:chance, place:chance (left out: the next place)")
    h.add_argument("--sell", required=True, help="the finished item's lines as the game writes them, with ; between them: the last place. affix_check.py has to pass them")
    h.add_argument("--unlisted", default="", help="why a line of the finished item is right that no modifier list has for the base")
    h.add_argument("--brings", type=float, nargs="+", required=True, help="what finished ones sold for, or two thirds of what they ask")
    h.add_argument("--proof", choices=list(PROOF), required=True)
    h.add_argument("--sells-day", type=float, help="how many sell a day; left out: the pace of the owner's own sales of the base, or else of its slot")
    h.add_argument("--says", required=True, help="where the chances come from")
    h.add_argument("--ilvl", type=int, default=82)
    h.add_argument("--account", default="main")
    h.add_argument("--dry", action="store_true", help="don't save")
    sub.add_parser("record")
    a = p.parse_args()
    done = {"find": cmd_find, "sweep": cmd_sweep, "lines": cmd_lines, "best": cmd_best, "batch": cmd_batch, "show": cmd_show, "links": cmd_links, "next": cmd_next, "tried": cmd_tried, "by-hand": cmd_by_hand, "fracture": cmd_fracture, "finish": cmd_finish, "vaal": cmd_vaal, "streak": lambda a: print(streak_words(True)) or 0, "withdraw": cmd_withdraw, "review": cmd_review, "record": cmd_record}[a.cmd](a)
    if step := {"show": "judge", "next": "miss", "tried": "miss"}.get(a.cmd):
        import job_guide
        job_guide.say("craft", step)
    return done


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
