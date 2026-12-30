"""Trade links that price a finished craft, whichever of its lines got which tier: `python tools/craft.py links <id>`.

Lines that do the same job in another element (flat damage to attacks, resistances) are asked for as a stack: "3 of them at the worst tier, 2 at the second, 1 at the best",
so one link covers every way the tiers can fall. The other links drop one line each, to see what that line is worth. Only builds links, never opens one. Stdlib only.
"""
from __future__ import annotations

import json
import re

import craft_buyers
import craft_market as market
import listings
import paths
import trade_link

FROM = {"roll": "", "essence": "essence", "abyss": "bone"}   # where a line comes from; from anywhere else a rune opened it
TRADE_KIND = {"Warstaff": "Quarterstaff", "CrestShield": "Crest Shield", "TowerShield": "Tower Shield", "One Hand Sword": "One-Handed Sword", "One Hand Mace": "One-Handed Mace", "Two Hand Sword": "Two-Handed Sword", "Two Hand Mace": "Two-Handed Mace"}
LOW = re.compile(r"\((-?[\d.]+)-(-?[\d.]+)\)")
FLAT = re.compile(r"adds # to # (?:physical|elemental) damage( to attacks)?$")


def category(base: str) -> str | None:
    """The trade site's own name for the kind of item a base is."""
    index = json.loads((paths.private("crafting", "sim") / "index.json").read_text(encoding="utf-8"))
    kind = next(b["kind"] for b in index["bases"] if b["name"] == base)
    options = json.loads((trade_link.DATA / "filters.json").read_text(encoding="utf-8"))["filters"]["category"]["options"]
    return next((k for k, v in options.items() if v == TRADE_KIND.get(kind, kind)), None)


def picks(base: str) -> dict:
    """Every line the base can have, as the trade site can search for it: {"kind": the trade site's category, "prefix" and "suffix": [[words, how it gets there, [[tier, its rolls, [[trade ids, least, most]]]]]]}, best tier first.
    least and most are the averages of its low and high rolls, as the trade site counts a line of two numbers. Lines the site has no search for are left out."""
    pool = json.loads((paths.private("crafting", "sim") / f"{listings.bases()[base]}.json").read_text(encoding="utf-8"))["mods"]
    stats = [r for r in trade_link.read_tsv("stats.tsv") if r["kinds"] not in ("sanctum", "skill")]
    scope = trade_link.find_item(base, trade_link.item_list(), None)[1]
    groups: dict[tuple, list] = {}
    for m in pool:
        if m["side"] in ("prefix", "suffix"):
            groups.setdefault((m["side"], re.sub(r"\s+", " ", market.shape(m["text"]).replace("|", "/")), m["src"]), []).append(m)
    out: dict[str, list] = {"prefix": [], "suffix": []}
    for (side, words, src), mine in groups.items():
        if src != "roll" and (side, words, "roll") in groups:   # the same search
            continue
        tiers = []
        for n, m in enumerate(sorted(mine, key=lambda m: -m["level"]), 1):
            try:
                asks = []
                for part in m["text"].split("\n"):
                    (ids, low, _), (_, high, _) = (trade_link.find_stat(LOW.sub(end, part), stats, scope) for end in (r"\1", r"\2"))
                    ends = [x for v in (low, high) for x in v.values()]
                    asks.append([ids, min(ends), max(ends)] if ends else [ids])
            except trade_link.NotFound:
                break
            tiers.append([n, m["text"].replace("\n", " / "), asks])
        if tiers:
            out[side].append([re.sub(r"\(?-?[\d.]+(?:-[\d.]+\))?", "#", tiers[0][1]), FROM.get(src, "rune"), tiers])
    return {"kind": category(base)} | {side: sorted(l, key=lambda x: (x[1] != "", x[0].lstrip("+#% "))) for side, l in out.items()}


def job(words: str) -> str:
    """What a line does for its wearer: flat damage is one job, whatever the kind."""
    k = craft_buyers.kind(words)
    return FLAT.sub(r"adds # to # damage\1", k)


def tier(lines: list, text: str) -> tuple[int, int] | None:
    """Which of `lines` (a side of picks) an item's line is and its place among the tiers, best first."""
    plain = lambda t: re.sub(r"[+-]?\(?-?\d[\d.]*(?:-[\d.]+\))?", "#", t.replace("\n", " / ")).lower()
    i = next((i for i, l in enumerate(lines) if plain(l[2][0][1]) == plain(text)), None)
    if i is None:
        return None
    has = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", LOW.sub(r"\1", text))]
    low = lambda rolls: [float(x) for x in re.findall(r"\d+(?:\.\d+)?", LOW.sub(r"\1", rolls))]
    return i, next((j for j, (_, rolls, _) in enumerate(lines[i][2]) if all(h >= l for h, l in zip(has, low(rolls)))), len(lines[i][2]) - 1)


def asks(lines: dict, wanted: list[tuple[str, int, int]]) -> list[dict]:
    """The stat groups for wanted lines (side, line, tier): a stack for lines that do one job, else each by itself."""
    one = lambda a: [{"id": i, "value": {"min": a[1]}} if len(a) > 1 else {"id": i} for i in a[0]]
    sure, groups, jobs = [], [], {}
    for side, i, j in wanted:
        jobs.setdefault((side, job(lines[side][i][0])), []).append((i, j))
    for (side, does), mine in jobs.items():
        like = [l for l in lines[side] if job(l[0]) == does and len(l[2][0][2]) == 1]
        if len(like) < 2:
            for i, j in mine:
                for a in lines[side][i][2][j][2]:
                    sure += one(a) if len(a[0]) == 1 else []
                    groups += [{"type": "count", "value": {"min": 1}, "filters": one(a)}] if len(a[0]) > 1 else []
            continue
        tiers = sorted((j for _, j in mine), reverse=True)
        for k, j in enumerate(tiers):   # worst first: all of them reach the worst tier, one fewer the next
            if k and j == tiers[k - 1]:
                continue
            groups.append({"type": "count", "value": {"min": len(tiers) - k}, "filters": [f for l in like for f in one(l[2][min(j, len(l[2]) - 1)][2][0])]})
    return ([{"type": "and", "filters": sure}] if sure else []) + groups


def search(lines: dict, base: str | None, wanted: list[tuple[str, int, int]]) -> dict:
    """A trade search for an unspoiled rare with the wanted lines: on this base, or with base None on any of its kind."""
    kind = {} if base else {"category": {"option": lines["kind"]}}
    return {"query": {"status": {"option": "securable"}, **({"type": base} if base else {}), "stats": asks(lines, wanted), "filters": {"type_filters": {"filters": kind | {"rarity": {"option": "rare"}}},
            "misc_filters": {"filters": {"corrupted": {"option": "false"}, "sanctified": {"option": "false"}}}}}, "sort": {"price": "asc"}}


def words(lines: dict, wanted: list[tuple[str, int, int]]) -> str:
    return ", ".join(f"T{lines[s][i][2][j][0]} {lines[s][i][0]}" for s, i, j in wanted)


def links(base: str, texts: list[tuple[str, str]], lines: dict | None = None) -> tuple[str, list[tuple[str, str]]]:
    """(the lines with their tiers in words, [(what a link covers, address)]) for a finished item's lines that count, given as (side, text)."""
    lines, league = lines or picks(base), trade_link.default_league()
    wanted = [(s, *t) for s, text in texts if (t := tier(lines[s], text))]
    if not wanted:
        return "", []
    address = lambda b, w: trade_link.link(search(lines, b, w), league)
    out = [(f"all of it on {base}", address(base, wanted))] + ([("all of it on any base of the kind", address(None, wanted))] if lines["kind"] else [])
    seen = set()
    for n, (s, i, j) in enumerate(wanted if len(wanted) > 1 else []):
        what = job(lines[s][i][0])
        if what not in seen:
            seen.add(what)
            same = [k for k, (t, x, _) in enumerate(wanted) if t == s and job(lines[t][x][0]) == what]
            drop = max(same, key=lambda k: wanted[k][2])   # of several alike, the worst one goes
            out.append((f"without {'one ' if len(same) > 1 else ''}{lines[s][i][0] if len(same) == 1 else what}", address(base if not lines["kind"] else None, wanted[:drop] + wanted[drop + 1:])))
    return words(lines, wanted), out
