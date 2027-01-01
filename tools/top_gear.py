#!/usr/bin/env python3
"""What top players wear: the exact items of creators and top ladder characters with their rolls, the most worn lines per base, and demand against supply.

  python tools/top_gear.py items Gloves [--who fubgun] [--line "projectile skills"] [--rarity Unique] [--value]
        who wears what in that slot, kind or base, line by line, and the day it was read. [above ...] marks a roll no natural modifier of that base gives, and
        what raised it. --value adds a rough price from the saved listings and the nearest listings themselves, about a minute more (for one item properly: tools/item_value.py). Agents that call tools have the same as get_top_player_gear
  python tools/top_gear.py plan                      the calls to paste into poe.ninja after tools/gear_capture.js: this is the rerun
  python tools/top_gear.py add <capture.jsonl> ...   save what the page returned (gear.text()) in the private folder, under today's date
  python tools/top_gear.py lines [Boots | "Sekhema Sandals" | Jewel] [--top 25]
        which lines level 95+ characters have on that slot or base, how common each is, and what moved since the capture before.
        Jewels are counted on the creators and ladder characters read, not on the whole ladder
  python tools/top_gear.py rank                      every target: who wears exactly that, how many are for sale, the cheapest asks, wearers per listing, and its best saved route from craft.py

  python tools/top_gear.py target <id> --name "+3 melee gloves" --item Gloves [--base "<base>"] --line "# to Level of all Melee Skills" [--finished <trade search>] [--start <another>] [--note ...]
        counts one more item from the next capture on, or changes one: give only what changes. --drop takes it out. Lines as `lines` prints them
  python tools/top_gear.py creator <name> [--drop]          reads one creator more, or no longer
  python tools/top_gear.py league "<name>" <poe.ninja's word for it, such as conquerors-of-wraeclast>      a new league

Targets and creators are in the records database (gear_target), and so is what was read (worn_look, worn_item, worn_roll, worn_count). A target's lines count wearers of any roll: the trade search has the rolls.
Counts say who wears it today, so who may want a better one; nobody here is known to be buying. Asks, not sales. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import blind
import craft
import listings
import paths
import price_match
import records
from records import plain

FOLDER = ("meta", "top-gear")
MARKS = (("imp", "I:"), ("ench", "E:"), ("fr", "F:"), ("ex", ""), ("de", "D:"), ("cr", "C:"))
MARK = {records.WORN_LINES[key]: mark for key, mark in MARKS}
PROPS = {"quality": "quality", "energy shield": "es", "armour": "ar", "evasion rating": "ev"}
KINDS = ["Ring", "Boots", "Gloves", "Amulet", "Helmet", "Body Armour", "Belt", "Two Handed Sword", "Dagger", "Sceptre", "Bow", "Wand", "Quiver", "Staff", "Focus",
         "Crossbow", "Shield", "One Handed Mace", "Two Handed Mace", "One Handed Sword", "Talisman", "Trap", "Quarterstaff", "Spear"]
NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?")
WEARS = 3000   # a base worn by at least this many at the last capture gets its own search in the next one


def captures() -> dict[str, list[dict]]:
    """{day: rows as they were read}, oldest first."""
    out: dict[str, list[dict]] = {}
    for save, rows in records.by_save("top-gear").items():
        out.setdefault(save.split("/")[-2], []).extend(rows)
    return dict(sorted(out.items()))


def newest(kind: str, days: dict[str, list[dict]]) -> tuple[str, list[dict]]:
    """(day, rows) of the last capture that has rows of this kind."""
    return next(((d, r) for d in reversed(days) if (r := [x for x in days[d] if x["kind"] == kind])), ("", []))


def targets() -> dict:
    """What the next capture reads: {"creators": [names], "league", "overview" (poe.ninja's word for the league), "targets": [{"id", "name", "item", "base", "lines", "finished", "start"}]}."""
    of = {what: [r for r in records.kept("gear-targets") if r["what"] == what and not r.get("dropped")] for what in ("creator", "league", "target")}
    league = max(of["league"], key=lambda r: r["at"], default={"id": "", "name": ""})
    return {"creators": [r["id"] for r in of["creator"]], "league": league["name"], "overview": league["id"], "targets": of["target"]}


def set_target(what: str, ident: str, **fields) -> dict:
    """Saves a target, creator or league, or changes one."""
    all_ = records.kept("gear-targets")
    row = next((r for r in all_ if (r["what"], r["id"]) == (what, ident)), None)
    if not row:
        row = {"what": what, "id": ident}
        all_.append(row)
    row |= fields
    records.keep("gear-targets", all_)
    return row


# --- who wears what --------------------------------------------------------------
def fits(what: str, slot: str, base: str, kind: str) -> bool:
    """Whether a slot (Gloves, Ring), a kind (quarterstaff, crossbows) or a base (Secured Wraps) means this item. Whole words, one or many of it."""
    words = re.sub(r"staff$", "sta(ff|ve)", re.escape(re.sub(r"(?<=[^s])s$", "", what.lower().replace(" handed", " hand").replace("staves", "staff").replace("foci", "focus"))))
    return bool(re.search(rf"\b{words}(e?s)?\b", f"{slot} | {base} | {kind.replace('-', ' ')}".lower().replace(" handed", " hand").replace("foci", "focus")))


def top_player_gear(what: str = "", who: str = "", line: str = "", rarity: str = "Rare") -> list[dict]:
    """Every item top players wore at the newest reading: creators first, then ladder characters by place. what: a slot, kind or base. who: a creator, ascendancy
    or skill. line: words of a line it must have. Each: day, who, ascendancy, level, skill, slot, name, base, item_level, corrupted, sanctified, sockets,
    lines [(kind, text)], and save, line_no, n, its place in the records."""
    con = records.connect("top-gear")
    con_rows = lambda query, args=(): (dict(zip([c[0] for c in cur.description], r)) for cur in [con.execute(query, args)] for r in cur)  # noqa: E731
    try:
        kinds = listings.bases()
    except OSError:   # a copy without the game tables still knows slots and bases
        kinds = {}
    items = [i for i in con_rows(
        "select l.day, l.what, l.creator, l.place, l.ascendancy, l.level, l.skill, i.* from worn_look l join worn_item i on i.save = l.save and i.line = l.line "
        "where l.day = (select max(day) from worn_look where what = l.what) and i.rarity = ? collate nocase order by l.what, l.creator, l.place, l.ascendancy, i.n", (rarity,))
        if (not what or fits(what, i["slot"], i["base"], kinds.get(i["base"], ""))) and who.lower() in f"{i['creator']} {i['ascendancy']} {i['skill']}".lower()]
    lines: dict[tuple, list[tuple[str, str]]] = {}
    for r in con_rows("select r.* from worn_roll r join worn_look l on l.save = r.save and l.line = r.line where l.day = (select max(day) from worn_look where what = l.what) order by r.rowid"):
        lines.setdefault((r["save"], r["line"], r["item"]), []).append((r["kind"], r["text"]))
    out = [{"who": i["creator"] or f"ladder place {i['place']} of its ascendancy", **{k: i[k] for k in ("rarity", "day", "ascendancy", "level", "skill", "slot", "name", "base", "item_level", "corrupted",
            "sanctified", "sockets", "quality", "quality_of", "save", "n")}, "line_no": i["line"], "lines": lines.get((i["save"], i["line"], i["n"]), [])} for i in items]
    return [i for i in out if all(any(w in t.lower() for _, t in i["lines"]) for w in [line.lower()] if w)]


def above_natural(i: dict) -> dict[str, str]:
    """{line: why it is higher than anything this base rolls by itself} of an item from top_player_gear. A line nobody lists a natural roll for is left out."""
    import mods
    import value_model
    pool = listings.bases().get(i["base"])
    if not pool or i["rarity"] == "Unique":
        return {}
    most, more, out = value_model.natural_most(pool), 1 + (i["quality"] or 0) / 100 if i["quality_of"] else 1, {}
    for text in (t for kind, t in i["lines"] if kind in ("explicit", "fractured", "desecrated")):
        top, has = most.get(mods.shape(text)), sum(value_model.numbers(text))
        if top and has > top + 0.01:
            by_quality = has <= top * more + 0.5 * len(value_model.numbers(text))   # the game rounds each number
            out[text] = f"above a natural {top:g}: " + ("sanctified" if i["sanctified"] else f"{i['quality']}% quality for {i['quality_of'].lower()} modifiers" if by_quality and more > 1
                                                       else "corrupted" if i["corrupted"] else "no reason shown on the item")
    return out


def jewels() -> tuple[int, dict[str, int], dict[str, int]]:
    """(rare jewels read, how many of each base, how many have each line with # for its numbers)."""
    bases, lines = Counter(), Counter()
    found = top_player_gear("Jewel")
    for i in found:
        bases[i["base"]] += 1
        lines.update({NUMBER.sub("#", t) for kind, t in i["lines"] if kind in ("explicit", "fractured", "desecrated")})
    return len(found), dict(bases.most_common()), dict(lines.most_common())


def read_on() -> dict[str, tuple[str, int]]:
    """{"creators" or "ladder": (day of the newest reading, characters in it)}."""
    rows = records.connect("top-gear").execute("select what, day, count(*) from worn_look l where day = (select max(day) from worn_look where what = l.what) group by what, day")
    return {{"character": "creators"}.get(what, what): (day, n) for what, day, n in rows if what in ("character", "ladder")}


# --- a creator's item as the pricing tools read one -----------------------------
def as_item(x: dict) -> tuple[dict, dict[str, float]]:
    base = plain(x["b"]).removeprefix("Runeforged ")
    mods = [mark + plain(t) for key, mark in MARKS for t in x.get(key, [])]
    stats: dict[str, float] = {}
    speed, hits = 0.0, {"pdps": 0.0, "edps": 0.0}
    for name, value in x.get("p", []):
        name = plain(name).lower()
        numbers = [float(n.replace(",", "")) for n in re.findall(r"[\d.,]*\d", value)]
        if not numbers:
            continue
        if name in PROPS:
            stats[PROPS[name]] = numbers[0]
        elif name == "attacks per second":
            speed = numbers[0]
        elif name.endswith("damage"):
            hits["pdps" if name.startswith("physical") else "edps"] += sum(numbers) / 2
    stats |= {k: v * speed for k, v in hits.items() if v and speed}
    return {"base": base, "mods": mods, "corrupted": bool(x.get("c"))}, price_match.features(listings.own_mods(mods), stats)


# --- supply: what the saved trade searches saw ----------------------------------
def searches() -> dict[str, dict]:
    """{search id: its newest result}: how many were listed, when, and the asks read, in divines."""
    rate: dict[str, float] = {}
    for i in listings.saved(None):
        if i["div"] and (m := re.match(r"([\d.]+) (\S+)", i["price"])) and float(m[1]):
            rate[m[2]] = i["div"] / float(m[1])
    found: dict[str, dict] = {}
    con = records.connect("trade-searches", "listings")
    for ident, listed, seen in con.execute("select id, listed, seen_at from trade_search order by seen_at"):
        found[ident] = {"listed": listed, "seen": seen, "asks": []}   # the newest read stays
    for ident, seen, amount, unit in con.execute("select search, time, price_amount, price_unit from listing_seen where state = 'listed' and search in (select id from trade_search) order by price_amount"):
        if seen == found[ident]["seen"] and amount and rate.get(unit):
            found[ident]["asks"].append(amount * rate[unit])
    for s in found.values():
        s["asks"].sort()
    return found


# --- commands -------------------------------------------------------------------
def cmd_plan(a) -> None:
    t, (_, last) = targets(), newest("worn", captures())
    if not t["overview"]:
        raise SystemExit("name the league first: python tools/top_gear.py league \"<name>\" <poe.ninja's word for it>")
    known = listings.bases()
    own = {}   # a base belongs to the kind that wears it most: a weapon search also counts the weapon in the other set
    for r in last:
        for base, n in r.get("bases", []):
            if not r["base"] and base in known and n >= WEARS and n > own.get(base, ("", 0))[1]:
                own[base] = (r["item"], n)
    rows = [[k, ""] for k in KINDS] + [[k, b] for b, (k, _) in own.items()] + [[x["item"], x.get("base", ""), x["lines"], x["id"]] for x in t["targets"]]
    print(f"1. Open https://poe.ninja/poe2/builds/{t['overview'].replace('-', '')} , run tools/gear_capture.js in the page, then ({len(rows)} searches, "
          f"about {len(rows) * 9 // 60 + 1} minutes):\n\ngear.worn({json.dumps(t['overview'])}, {json.dumps(rows, ensure_ascii=False)})\n")
    print(f"2. Open https://poe.ninja/poe2/builds/streamers , run the same file there, then:\n\ngear.creators({json.dumps(t['creators'])}, {json.dumps(t['league'])})\n")
    print(f"3. Back on the first page, for the top ladder characters (about 17 minutes):\n\ngear.ladder({json.dumps(t['overview'])}, 14, 3)\n")
    print("4. gear.state() until each says done, save each gear.text() as a file, and: python tools/top_gear.py add <file> <file>")


def cmd_target(a) -> None:
    given = {k: v for k in ("name", "item", "base", "finished", "start", "note") if (v := getattr(a, k)) is not None} | ({"lines": a.line} if a.line else {})
    old = next((r for r in records.kept("gear-targets") if (r["what"], r["id"]) == ("target", a.id)), {})
    whole = {"base": "", **old, **given}
    if not a.drop and (missing := [k for k in ("name", "item", "lines") if not whole.get(k)]):
        raise SystemExit(f"a new target needs {', '.join('--' + k.removesuffix('s') for k in missing)}")
    if not a.drop and not any(fits(whole["item"], k, "", "") for k in KINDS):
        raise SystemExit(f"--item {whole['item']!r} is no slot or kind; have: {', '.join(KINDS)}")
    if whole["base"] and whole["base"] not in listings.bases():
        raise SystemExit(f"no base is called {whole['base']!r}")
    set_target("target", a.id, **{k: v for k, v in whole.items() if k not in ("what", "id", "at", "place", "dropped")}, dropped=stamp() if a.drop else None)
    print(f"{'dropped' if a.drop else 'saved'}: {a.id}. {len(targets()['targets'])} targets")


def cmd_creator(a) -> None:
    set_target("creator", a.name, dropped=stamp() if a.drop else None)
    print(f"{len(names := targets()['creators'])} creators are read: {', '.join(names)}")


def cmd_league(a) -> None:
    set_target("league", a.word, name=a.name, since=stamp())
    print(f"the next capture reads {a.name}")


def stamp() -> str:
    return f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"


def cmd_add(a) -> None:
    folder = paths.private(*FOLDER, datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    folder.mkdir(parents=True, exist_ok=True)
    for name in a.files:
        rows = [json.loads(line) for line in Path(name).read_text(encoding="utf-8").splitlines() if line.strip()]
        if bad := [r for r in rows if r.get("kind") not in ("worn", "combo", "character", "ladder")]:
            raise SystemExit(f"{name}: {len(bad)} rows aren't from gear_capture.js")
        for r in rows:
            r.pop("account", None)
        out = folder / f"{datetime.now(timezone.utc):%H%M%S}-{Path(name).stem}.jsonl"
        out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"saved {len(rows)} rows in {out}")


def cmd_lines(a) -> None:
    if fits("Jewel", a.what or "", "", ""):
        n, bases, lines = jewels()
        if not n:
            raise SystemExit("no jewel was read yet: `plan` prints how, and gear_capture.js has read them since 29 December 2026")
        print(f"Rare jewels: {n} on the characters read, not on the whole ladder\n  bases: " + ", ".join(f"{b} {k}" for b, k in bases.items()))
        for line, k in list(lines.items())[:a.top]:
            print(f"  {k / n:4.0%} {k:>7,}  {line}")
        return
    days = captures()
    day, rows = newest("worn", days)
    want = (a.what or "").lower()
    before = {}
    for d in days:
        if d < day:
            before |= {(r["item"], r["base"]): r for r in days[d] if r["kind"] == "worn"}
    hits = [r for r in rows if want in ((r["base"] or r["item"]).lower(), "")] or [r for r in rows if want in f"{r['item']} {r['base']}".lower()]
    if not hits:
        raise SystemExit(f"nothing called {a.what!r} in the capture of {day or 'no day'}")
    for r in hits:
        print(f"\n{r['base'] or 'Rare ' + r['item']}: {r['total']:,} characters of level {r['level']}+, {day}" + ("" if r["base"] or not r.get("bases") else
              "\n  bases: " + ", ".join(f"{b} {n:,}" for b, n in r["bases"][:10])))
        old = before.get((r["item"], r["base"]))
        then = {k: n / old["total"] for k, n in old["lines"]} if old else {}
        for line, n in r["lines"][:a.top]:
            moved = f"  {100 * (n / r['total'] - then[line]):+.0f} points" if line in then and abs(n / r["total"] - then[line]) >= 0.02 else ""
            print(f"  {n / r['total']:4.0%} {n:>7,}  {plain(line)}{moved}")


def cmd_items(a) -> None:
    rows, seen = top_player_gear(a.what or "", a.who, a.line, a.rarity), read_on()
    print("Read on poe.ninja: " + (", ".join(f"{n} characters of {'creators' if what == 'creators' else 'the top of the ladder'} on {day}" for what, (day, n) in seen.items())
          or "nothing yet (`plan` prints how)") + f". {len(rows)} {a.rarity.lower()} items fit.")
    worth: dict[int, tuple[float, bool]] = {}
    nearest: dict[int, str] = {}
    if a.value:
        import item_value
        (others, model), whole = item_value.learned(), records.by_save("top-gear")
        for i in rows:
            item, features = as_item(whole[i["save"]][i["line_no"] - 1]["items"][i["n"] - 1])
            if item["base"] in listings.bases():
                ready = item_value.prepared(item["base"], item["mods"], features, item["corrupted"])
                near = price_match.match(ready, others, item_value.line_worth())["near"][:3]
                nearest[id(i)] = "nearest saved listings: " + (", ".join(f"{o['div']:.3g} div ({o['distance']:.1f} apart)" for o in near) or "none has all its key lines")
                if model and (price := item_value.quick(ready, others, model)):
                    worth[id(i)] = (price[0], bool(price[1]))
        rows.sort(key=lambda i: -worth.get(id(i), (0,))[0])
    for i in rows:
        price, rough = worth.get(id(i), (0, False))
        said = f"about {price:,.0f} div{' (rough: nothing as good is saved)' if rough else ''}  " if price else ""
        marks = "".join(f", {w}" for w in ("corrupted", "sanctified") if i[w]) + (f", {i['sockets']} sockets" if (i["sockets"] or 0) > 1 else "")
        high = above_natural(i)
        print(f"\n{said}{i['who']}, {i['ascendancy']} {i['level']}, {i['skill']}: {i['name'] + ', ' if i['name'] and a.rarity.lower() == 'unique' else ''}{i['base']} (item level {i['item_level']}{marks})\n  "
              + " | ".join(MARK[kind] + text + (f" [{high[text]}]" if text in high else "") for kind, text in i["lines"] if kind != "rune")
              + (f"\n  {nearest[id(i)]}" if id(i) in nearest else "")
              + (f"\n  sockets: {', '.join(runes)}" if (runes := [t for kind, t in i["lines"] if kind == "rune"]) else ""))


def route(target: dict, runs: list[dict], sold: dict[str, dict[int, set[str]]], base: str) -> str:
    """The best saved route whose finished item has every line of a target, or the command that works one out."""
    want = set(target["lines"])
    for r in runs:   # best first
        if (r["base"] == target["base"] if target.get("base") else fits(target["item"], "", "", r["pool"])) and any(want <= has for has in sold.get(r["id"], {}).values()):
            return f"{r['craft']}: {r['sure']:.1f} div a try, {craft.PROOF[r['proof']]}"
    return f'none saved that pays: python tools/craft.py find "{base}"' if base else "none saved that pays"


def routes(wanted: list[dict]) -> dict[str, str]:
    """{target id: its best route}, from the craft tables."""
    runs, sold = craft.best(most=10_000, state="any"), {}
    for run, n, text in craft.records.connect("craft-runs").execute("select l.run, l.n, l.text from craft_place_line l join craft_place p on p.run = l.run and p.n = l.n where p.role = 'sell'"):
        sold.setdefault(run, {}).setdefault(n, set()).add(NUMBER.sub("#", text))
    popular = {r["id"]: r["bases"][0][0] for r in newest("combo", captures())[1] if r.get("bases")}   # the base most wearers of these very lines have
    return {t["id"]: route(t, runs, sold, t.get("base") or popular.get(t["id"], "")) for t in wanted}


def cmd_rank(a) -> None:
    day, rows = newest("combo", captures())
    count, seen, out, wanted = {r["id"]: r["total"] for r in rows}, searches(), [], targets()["targets"]
    made = routes(wanted)
    for t in wanted:
        s, start = seen.get(t.get("finished", "")), seen.get(t.get("start", ""))
        n = count.get(t["id"])
        out.append((n / max(s["listed"], 1) if n is not None and s else -1, t, n, s, start))

    def asks(s: dict | None) -> str:
        if not s:
            return "not searched"
        cut = f"; ONLY THE CHEAPEST {len(s['asks'])} OF {s['listed']:,}: no price for a good one" if len(s["asks"]) < s["listed"] else ""
        return ("none" if not s["asks"] else ", ".join(f"{x:.3g}" for x in s["asks"][:5])) + f" ({s['seen'][5:16].replace('T', ' ')}{cut})"

    print(f"wearers: level 95+ characters on {day}, any roll. For sale: the rolls in the trade search. Routes: python tools/craft.py show <id>\n")
    print("| Item | Wear it | For sale | Wearers per listing | Cheapest finished, div | Cheapest start, div | Best saved route |\n|---|---|---|---|---|---|---|")
    for per, t, n, s, start in sorted(out, key=lambda r: -r[0]):
        print(f"| {t['name']} | {'not counted' if n is None else format(n, ',')} | {s['listed'] if s else ''} | {f'{per:.1f}' if per >= 0 else ''} | {asks(s)} | {asks(start)} | {made[t['id']]} |")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan").set_defaults(run=cmd_plan)
    p = sub.add_parser("add")
    p.add_argument("files", nargs="+")
    p.set_defaults(run=cmd_add)
    p = sub.add_parser("lines")
    p.add_argument("what", nargs="?")
    p.add_argument("--top", type=int, default=25)
    p.set_defaults(run=cmd_lines)
    p = sub.add_parser("items")
    p.add_argument("what", nargs="?", help="a slot, kind of item or base")
    p.add_argument("--who", default="", help="a creator, ascendancy or skill")
    p.add_argument("--line", default="", help="words of a line it must have")
    p.add_argument("--rarity", default="Rare")
    p.add_argument("--value", action="store_true")
    p.set_defaults(run=cmd_items)
    sub.add_parser("rank").set_defaults(run=cmd_rank)
    p = sub.add_parser("target")
    p.add_argument("id")
    for word in ("name", "item", "base", "finished", "start", "note"):
        p.add_argument(f"--{word}")
    p.add_argument("--line", action="append", help="a line it must have, as `lines` prints it; once for each")
    p.add_argument("--drop", action="store_true")
    p.set_defaults(run=cmd_target)
    p = sub.add_parser("creator")
    p.add_argument("name")
    p.add_argument("--drop", action="store_true")
    p.set_defaults(run=cmd_creator)
    p = sub.add_parser("league")
    p.add_argument("name")
    p.add_argument("word", help="as in poe.ninja's address")
    p.set_defaults(run=cmd_league)
    a = ap.parse_args()
    if a.cmd in ("items", "lines", "rank") and blind.subject():
        sys.exit("BLIND JOB: what top players wear is kept back until the job is finished or stopped (tools/blind.py)")
    a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
