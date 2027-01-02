#!/usr/bin/env python3
"""Make an official PoE2 trade site link with the item, mods, rolls and price filled in.

  python tools/trade_link.py "Heart of the Well" --mod "Recover 2% of maximum Mana on Kill"
  python tools/trade_link.py --category ring --rarity rare \
      --mod "18% increased Rarity of Items found" --mod "+40% to Cold Resistance" --max-price "5 divine"
  python tools/trade_link.py --category bow --any "+4 to Level of all Projectile Skills" \
      --any "150% increased Physical Damage" --any-min 1 --filter pdps=400:

Mods are written as on the item. The number in the text becomes the minimum
roll ("Adds 10 to 18" searches the average, 14); write "text :: min:max" to set
it yourself ("text ::" for any roll). A mod matches however the item got it
(rolled, fractured, desecrated, crafted...). For a corruption enchantment write
"enchant: 25% increased Rarity of Items found", and for a locked modifier
"fractured: +4 to Level of all Melee Skills"; "desecrated: " and "crafted: " work the same way (the filter fractured_item=yes only
says that some line is fractured, not which). Keep other locked lines out with
"# Fractured Modifiers :: 1:1". If a mod or item isn't found the
tool lists the closest ones and makes no link: never guess an id.

Uniques need good rolls (owner, 2026-12-21): a unique whose mods roll a range
gets no link until at least one roll is filtered. The tool prints each range
with a good minimum (top quarter); filter the rolls the build uses. --any-roll
overrides, for when the owner asks for the cheapest copy.

  --mod      must have             --any / --any-min N   at least N of these
  --group "2 of <mod> | <mod> | <mod>"   at least 2 of these; repeatable, so one link takes three damage lines at a low roll and one of them at a high one
  --not      must not have         --filter id=min:max or id=option (repeatable;
                                   ids: --list-filters)
  --status   securable (instant buyout, default), available, online, any
  --base     base type of a unique that comes on several (Runeforged versions
             have more damage and a higher level requirement)

Every link leaves out corrupted items by itself, unless it asks for something only a corruption gives (an enchantment, a gem above level 20).
For a job that wants them: --filter corrupted=yes.

Don't test links by searching the trade site: it uses up the owner's own limit.

Data: data/trade/ (the trade site's own lists). Stdlib only.
"""
from __future__ import annotations

import argparse
import difflib
import functools
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "trade"
UNIQUES = ROOT / "data" / "uniques" / "uniques.jsonl"
SITE = "https://www.pathofexile.com/trade2/search/poe2/"
NUM = re.compile(r"[+-]?\d+(?:\.\d+)?")
RANGE = re.compile(r"\((-?\d+(?:\.\d+)?)\s*[—–-]\s*(-?\d+(?:\.\d+)?)\)")
OPPOSITE = {"increased": "reduced", "reduced": "increased", "more": "less", "less": "more"}
ALWAYS_CORRUPTED = {"Glimpse of Chaos"}   # likely: its own line is "Can be modified while Corrupted", and all its copies come from the Trial of Chaos
KINDS = ("enchant", "fractured", "desecrated", "crafted")   # written before a mod, "fractured: ...", to match only that kind of it


class NotFound(Exception):
    pass


@functools.lru_cache(maxsize=1)
def filters() -> dict[str, dict]:
    """{filter: {"group", "text", "options": {id: text}}} of the trade site."""
    out = {i: {"group": group, "text": text, "options": {}} for i, group, text in db.game().execute("select id, group_name, text from trade_filter order by rowid")}
    for i, option, text in db.game().execute("select filter_id, id, text from trade_filter_option order by filter_id, n"):
        out[i]["options"][option] = text
    return out


def leagues() -> list[str]:
    """The leagues the trade site offers, the current one first."""
    return [name for name, in db.game().execute("select name from trade_league order by n")]


def read_tsv(name: str) -> list[dict[str, str]]:
    return db.rows(DATA / name)


@functools.cache
def norm(text: str) -> str:
    text = re.sub(r"\s*\n\s*|\\n", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


@functools.cache
def bare(text: str) -> str:
    """Stat text without its trade-site tag, e.g. '(Local)'."""
    return re.sub(r" \((local|global|jewel|jewellery|weapons|armour|flask|charm|tablets|gold piles)\)$", "", norm(text))


@functools.cache   # thousands of stats, more than re keeps by itself
def pattern(text: str) -> re.Pattern:
    body = re.escape(bare(text)).replace(r"\#", r"([+-]?\d+(?:\.\d+)?|\#)")
    return re.compile(r"\+?" + body)


def closest(wanted: str, options: list[str]) -> str:
    words = set(re.findall(r"[a-z]{3,}", wanted.lower()))

    def score(o: str) -> float:
        have = set(re.findall(r"[a-z]{3,}", o.lower()))
        return len(words & have) / max(1, len(words | have)) + difflib.SequenceMatcher(None, wanted.lower(), o.lower()).ratio()

    best = sorted(set(options), key=score, reverse=True)[:8]
    return "\n".join("    " + b for b in best)


def number(value: float) -> int | float:
    return int(value) if value == int(value) else round(value, 2)


def bounds(text: str) -> dict:
    lo, _, hi = text.partition(":")
    out = {}
    for key, raw in (("min", lo), ("max", hi)):
        if raw.strip():
            try:
                out[key] = number(float(raw))
            except ValueError:
                raise NotFound(f'"{text.strip()}" is not a range; write min:max, min: or :max') from None
    return out


def pick_scope(rows: list[dict], scope: str) -> list[dict]:
    """Same wording can be a local and a global mod; use the item type to choose.

    Attack speed and accuracy are local on weapons only, defences on armour only.
    """
    if not scope:
        return rows

    def fits(text: str) -> bool:
        if text.endswith("(local)"):
            return scope == ("weapon" if re.search("attack speed|accuracy|culling", text) else "armour")
        return text.endswith({"weapon": "(weapons)", "armour": "(armour)", "jewel": "(jewel)", "accessory":
                              "(jewellery)", "flask": ("(flask)", "(charm)"), "map": "(tablets)"}.get(scope, "\0"))

    tagged = [r for r in rows if fits(norm(r["text"]))]
    plain = [r for r in rows if bare(r["text"]) == norm(r["text"])]
    return tagged or plain or rows


@functools.cache
def base_only() -> frozenset[str]:
    """The lines a base brings along and no rare can roll, such as a belt's charm slots: the site keeps those apart from a unique's own line in the same words."""
    lines = {True: set(), False: set()}
    for kind, text in db.game().execute("select kind, text from modifier where kind in ('implicit', 'prefix', 'suffix') and text is not null"):
        lines[kind == "implicit"].update(shape(x).lower() for x in text.replace("\\n", "\n").split("\n"))
    return frozenset(lines[True] - lines[False])


def find_stat(spec: str, stats: list[dict], scope: str) -> tuple[list[str], dict, str]:
    """Return (stat ids, value range, trade text) for one mod as written on an item."""
    text, sep, manual = spec.partition("::")
    kind = next((k for k in KINDS if text.lower().startswith(k + ":")), "")
    if kind:  # an enchantment, or only the locked, desecrated or crafted copy of a modifier
        text = text[len(kind) + 1:]
        stats = [{**r, "kinds": kind} for r in stats if kind in r["kinds"].split(",")]
    wanted = norm(text)
    tries = [(wanted, 1)]
    for word, other in OPPOSITE.items():
        if re.search(rf"\b{word}\b", wanted):
            tries.append((re.sub(rf"\b{word}\b", other, wanted), -1))
            break
    if (one := re.sub(r"\b(slot|modifier)s\b", r"\1", wanted)) != wanted:     # the site writes the line for one of them
        tries.append((one, 1))
    for candidate, sign in tries:
        # Fewest '#' first: "for 4 seconds" written into the stat beats a wildcard.
        hits = [(r, m) for r in stats if (m := pattern(r["text"]).fullmatch(candidate)) or candidate == norm(r["text"])]
        if not hits:
            continue
        fewest = min(r["text"].count("#") for r, _ in hits)
        hits = [(r, m) for r, m in hits if r["text"].count("#") == fewest]
        rows = [r for r, _ in hits]
        rows = pick_scope([r for r in rows if r["kinds"] != "pseudo"] or rows, scope)
        match = next(m for r, m in hits if r is rows[0])
        ids = list(dict.fromkeys(
            ("explicit." if "explicit" in r["kinds"].split(",") else r["kinds"].split(",")[0] + ".") + r["stat"]
            for r in rows))
        ids += [f"implicit.{r['stat']}" for r in rows if {"explicit", "implicit"} <= set(r["kinds"].split(",")) and shape(r["text"]).lower() in base_only()]
        if sep:
            value = bounds(manual)
        else:
            nums = [float(n) for n in (match.groups() if match else ()) if n != "#"]
            value = {}
            if nums:
                avg = number(sign * sum(nums) / len(nums))
                value = {"min" if more_is_better(text) == (sign > 0) else "max": avg}
        return ids, value, rows[0]["text"].replace("\\n", " / ")
    raise NotFound(f'no trade mod reads "{text.strip()}". Closest:\n'
                   + closest(NUM.sub("#", text), [r["text"] for r in stats]))


@functools.cache
def item_list() -> list[dict[str, str]]:
    """Every name a link can hold: items.tsv, and the bases that came with a later patch than the list did (Enriched Bloodstone Amulet)."""
    rows = read_tsv("items.tsv")
    have = {r["type"] for r in rows}
    bases = db.game().execute("select name, class from item_base where release_state = 'released' and obtainable = 'listed' and name not like '[%'").fetchall()
    kind = {name: c for name, c in bases}
    group = {kind[r["type"]]: r["group"] for r in rows if r["type"] in kind}
    return rows + [{"group": group[c], "unique": "", "type": name, "variant": ""} for name, c in sorted(kind.items()) if name not in have and c in group]


def find_item(name: str, items: list[dict], base: str | None = None) -> tuple[dict, str, str]:
    key = name.strip().lower()
    uniques = [i for i in items if i["unique"].lower() == key]
    if uniques:
        current = [i for i in uniques if not i["variant"]] or uniques
        query = {"name": current[0]["unique"]}
        if base:
            chosen = [i for i in current if i["type"].lower() == base.strip().lower()]
            if not chosen:
                raise NotFound(f'{current[0]["unique"]} has no base "{base}". Bases: ' + ", ".join(i["type"] for i in current))
            return {**query, "type": chosen[0]["type"]}, chosen[0]["group"], f'{chosen[0]["unique"]} ({chosen[0]["type"]})'
        if len({i["type"] for i in uniques}) == 1:
            query["type"] = current[0]["type"]  # several bases: search the name on all of them
        return query, current[0]["group"], current[0]["unique"]
    bases = [i for i in items if not i["unique"] and i["type"].lower() == key]
    if bases:
        return {"type": bases[0]["type"]}, bases[0]["group"], bases[0]["type"]
    raise NotFound(f'no item called "{name}". Closest:\n'
                   + closest(name, [i["unique"] or i["type"] for i in items]))


HARM = r"chill|shock|ignite|bleed|poison|freeze|curse|slow|ailment|debuff|critical|hits|stun|exposure"
SMALLER = re.compile(r"\b(reduced|less|slower)\b", re.I)
LOW_IS_GOOD = re.compile(rf"({HARM}).*\b(on|against|to) you\b|\bhits against you\b|charges (used|per use)|\bcosts?\b(?! efficiency)|requirements"
                         r"|reload time|detonation time|life loss|to cooldown|damage taken(?! as| recouped)", re.I)


def more_is_better(text: str) -> bool:
    """Is a bigger number on this mod the better roll? Not for "70% reduced Recovery" or "10% increased Cost"."""
    changes = re.search(r"\b(increased|reduced|more|less|slower|to cooldown)\b", text, re.I)
    low = bool(changes and LOW_IS_GOOD.search(text) and not re.search(r"\benem(y|ies)\b.*taken", text, re.I))
    return bool(SMALLER.search(text)) == low


def worst_best(text: str) -> tuple[str, str]:
    """A mod with ranges, written once at its worst and once at its best roll."""
    pick = (min, max) if more_is_better(text) else (max, min)
    return tuple(RANGE.sub(lambda m, p=p: p(m[1], m[2], key=float), text) for p in pick)


def unique(name: str) -> list[dict]:
    """The unique with this name, as a list: empty when the data has none."""
    return [u for u in db.where(UNIQUES, name=name) if u["name"] == name][:1]


def unique_rolls(name: str) -> list[tuple[str, str]]:
    """(mod text, same text at a top-quarter roll) for each mod of a unique that rolls a range (D-uniques)."""
    rolls = []
    for line in (x for u in unique(name) for x in (*u["implicit"], *u["explicit"])):
        if line.startswith("[") or not RANGE.search(line):
            continue
        pick = (min, max) if more_is_better(line) else (max, min)
        good = RANGE.sub(lambda m: str(number(round((w := pick[0](float(m[1]), float(m[2]))) + 0.75 * (pick[1](float(m[1]), float(m[2])) - w),
                                                    1 if "." in m[0] else 0))), line)
        rolls.append((line, good))
    return rolls


def shape(text: str) -> str:
    return NUM.sub("#", bare(RANGE.sub("#", text.partition("::")[0]))).replace("+#", "#")


def option_id(filter_id: str, spec: dict, value: str) -> str:
    want = value.strip().lower()
    for oid, text in spec["options"].items():
        if want in (oid.lower(), text.lower(), oid.lower().rpartition(".")[2]):
            return oid
    raise NotFound(f"{filter_id} has no option \"{value}\". Options: " + ", ".join(spec["options"]))


def build(args: argparse.Namespace) -> tuple[dict, list[str]]:
    specs = filters()
    stats = [r for r in read_tsv("stats.tsv") if r["kinds"] not in ("sanctum", "skill")]
    said: list[str] = []
    query: dict = {"status": {"option": option_id("status", specs["status"], args.status)}}
    asked: dict = {}
    scope = ""

    def put(fid: str, value: dict) -> None:
        asked.setdefault(specs[fid]["group"], {"filters": {}})["filters"][fid] = value

    if args.item:
        found, scope, label = find_item(args.item, item_list(), args.base)
        query.update(found)
        said.append(label)
    if args.category:
        category = option_id("category", specs["category"], args.category)
        put("category", {"option": category})
        scope = category.split(".")[0]
        said.append(specs["category"]["options"][category])
    if args.rarity:
        put("rarity", {"option": option_id("rarity", specs["rarity"], args.rarity)})
        said.append(args.rarity)

    groups = []
    must, wanted_any, banned = [], [], []
    for spec, target in [(s, must) for s in args.mod] + [(s, wanted_any) for s in args.any] + [(s, banned) for s in args.no]:
        ids, value, text = find_stat(spec, stats, scope)
        entries = [{"id": i, **({"value": value} if value else {})} for i in ids]
        if target is must and len(entries) > 1:
            groups.append({"type": "count", "value": {"min": 1}, "filters": entries})
        else:
            target.extend(entries)
        text = ("fractured " if ids[0].startswith("fractured.") else "") + text
        roll = " ".join(f"{k} {v}" for k, v in value.items()) or "any roll"
        label = {id(must): "must have", id(wanted_any): "one of", id(banned): "must not have"}[id(target)]
        said.append(f"{label}: {text} [{roll}]")
    if must:
        groups.insert(0, {"type": "and", "filters": must})
    if wanted_any:
        groups.append({"type": "count", "value": {"min": args.any_min}, "filters": wanted_any})
    for said_group in getattr(args, "group", None) or []:
        least, sep, specs_in = said_group.partition(" of ")
        parts = [s.strip() for s in specs_in.split("|") if s.strip()]
        if not sep or not least.strip().isdigit() or not 1 <= int(least) <= len(parts):
            raise NotFound(f'bad group "{said_group}"; write "2 of <mod> | <mod> | <mod>"')
        entries, texts = [], []
        for spec in parts:
            ids, value, text = find_stat(spec, stats, scope)
            entries += [{"id": i, **({"value": value} if value else {})} for i in ids]
            texts.append(f"{text} [{' '.join(f'{k} {v}' for k, v in value.items()) or 'any roll'}]")
        groups.append({"type": "count", "value": {"min": int(least)}, "filters": entries})
        said.append(f"at least {int(least)} of: " + " | ".join(texts))
    if banned:
        groups.append({"type": "not", "filters": banned})
    if groups:
        query["stats"] = groups

    for item in args.filter:
        fid, eq, value = item.partition("=")
        if not eq or fid not in specs or fid in ("status", "account"):
            raise NotFound(f'bad filter "{item}"; use id=min:max or id=option, ids from --list-filters')
        if specs[fid]["options"]:
            put(fid, {"option": option_id(fid, specs[fid], {"yes": "true", "no": "false"}.get(value.lower(), value))})
        else:
            put(fid, bounds(value if ":" in value else f"{value}:"))
        said.append(item)
    price, currencies = {}, set()
    for end, text in (("min", getattr(args, "min_price", None)), ("max", args.max_price)):
        if not text:
            continue
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([a-z_]*)\s*", text.lower())
        if not m:
            raise NotFound(f'write --{end}-price as "5 divine" or "200 exalted"')
        currency = {"div": "divine", "ex": "exalted", "": "exalted"}.get(m[2], m[2])
        currencies.add(currency)
        price[end] = number(float(m[1]))
        said.append(f"{end} {m[1]} {currency}" + ("" if currency != "exalted" else " equivalent"))
    if len(currencies) > 1:
        raise NotFound("--min-price and --max-price need the same currency")
    if price:
        if currencies != {"exalted"}:  # no option = the site converts every currency to exalted
            price["option"] = option_id("price", specs["price"], *currencies)
        put("price", price)
    if asked:
        query["filters"] = asked
    if len(query) == 1:
        raise NotFound("nothing to search for: give an item, a category or a mod")
    if args.league not in leagues():
        raise NotFound(f'no league "{args.league}". Leagues: ' + ", ".join(leagues()))
    return {"query": query, "sort": {"price": "asc"}}, said


@functools.lru_cache(maxsize=1)
def corrupt_stats() -> frozenset[str]:
    """The trade site's ids of the enchantments only a corruption gives."""
    gives = {shape(line) for (text,) in db.game().execute("select text from modifier where kind = 'corrupted'") for line in text.split("\n")}
    return frozenset(f"enchant.stat_{r['stat'].removeprefix('stat_')}" for r in read_tsv("stats.tsv") if "enchant" in r["kinds"].split(",") and shape(r["text"]) in gives)


def wants_corrupted(query: dict) -> bool:
    """Whether it asks for what only a corrupted item has."""
    asked = {s["id"] for g in query.get("stats", ()) if g["type"] != "not" for s in g["filters"]}
    level = query.get("filters", {}).get("misc_filters", {}).get("filters", {}).get("gem_level", {}).get("min", 0)
    return bool(asked & corrupt_stats()) or level > 20 or query.get("name") in ALWAYS_CORRUPTED


def settled(search: dict) -> dict:
    """The search with the Corrupted filter set: what its caller chose, else Yes for what only a corruption gives and No for everything else (the owner, 2027-01-02)."""
    query = search["query"]
    misc = query.get("filters", {}).get("misc_filters", {"filters": {}})
    if "corrupted" in misc["filters"]:
        return search
    misc = {**misc, "filters": {**misc["filters"], "corrupted": {"option": "true" if wants_corrupted(query) else "false"}}}
    return {**search, "query": {**query, "filters": {**query.get("filters", {}), "misc_filters": misc}}}


def unset(text: str) -> list[str]:
    """The trade links in a text that leave the Corrupted filter open. A short link of the site's own says nothing, so it isn't judged."""
    out = []
    for url in re.findall(re.escape(SITE) + r"[^\s)>\"'\]|]+", text):
        try:
            search = json.loads(unquote(url.partition("?q=")[2]))
            if "corrupted" not in search["query"].get("filters", {}).get("misc_filters", {}).get("filters", {}):
                out.append(" ".join(str(search["query"][k]) for k in ("name", "type") if k in search["query"]) or "a link by kind of item")
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def link(search: dict, league: str) -> str:
    """The address of a search. The one way a link for the owner is made."""
    search = settled(search)
    return SITE + quote(league, safe="") + "?q=" + quote(json.dumps(search, separators=(",", ":"), ensure_ascii=False), safe="")


def default_league() -> str:
    return leagues()[0]


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("item", nargs="?", help="unique name or base type")
    p.add_argument("--mod", action="append", default=[])
    p.add_argument("--any", action="append", default=[])
    p.add_argument("--any-min", type=int, default=1)
    p.add_argument("--group", action="append", default=[], metavar='"N of MOD | MOD"')
    p.add_argument("--not", dest="no", action="append", default=[])
    p.add_argument("--category")
    p.add_argument("--rarity")
    p.add_argument("--filter", action="append", default=[])
    p.add_argument("--min-price", help="with --max-price: one band of a search that finds more than the page shows")
    p.add_argument("--max-price")
    p.add_argument("--status", default="securable")
    p.add_argument("--league")
    p.add_argument("--base", help="base type, for a unique that comes on several")
    p.add_argument("--any-roll", action="store_true")
    p.add_argument("--list-filters", action="store_true")
    return p


def main() -> int:
    args = parser().parse_args()
    args.league = args.league or default_league()
    if args.list_filters:
        for fid, f in filters().items():
            print(f"{fid}: {f['text']}" + (f" ({', '.join(f['options'])})" if f["options"] else ""))
        return 0
    try:
        search, said = build(args)
    except NotFound as e:
        print(f"NO LINK: {e}", file=sys.stderr)
        return 1
    used = {shape(m.strip()) for m in args.mod + args.any + [m for g in args.group for m in g.partition(' of ')[2].split('|')]}
    unfiltered = [r for r in unique_rolls(search["query"].get("name", "")) if shape(r[0]) not in used]
    if unfiltered:
        print("Rolls not filtered (range -> good roll):")
        for line, good in unfiltered:
            print(f"  {line} -> {good}")
        if not used and not args.any_roll:
            print("NO LINK: filter the rolls the build uses with --mod, or pass --any-roll.", file=sys.stderr)
            return 1
    corrupted = settled(search)["query"]["filters"]["misc_filters"]["filters"]["corrupted"]["option"]
    print("Search: " + "; ".join(x for x in said if not x.startswith("corrupted=")) + f"; corrupted: {'yes' if corrupted == 'true' else 'no'}; {args.status}; {args.league}")
    print(link(search, args.league))
    print("NOTE: the page shows only the cheapest 50. If it finds more, they price the weakest, not a good one: raise the minimums, name the base, "
          "or take one price band at a time with --min-price and --max-price.")
    if "Tablet" in str(search["query"].get("type", "")) and not any("uses remaining" in m for m in args.mod + args.any):
        print("NOTE: part-used tablets come first, because they are cheapest. For full ones add --mod \"10 uses remaining\".")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
