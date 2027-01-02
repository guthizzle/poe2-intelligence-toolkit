"""Who would wear a crafted item, for tools/route_finder.py and tools/craft.py: which lines the same player wants, and what is wrong with a worked-out craft.

The price model adds up what each line is worth to somebody. It doesn't know that a caster pays for the mana and an attacker for the damage, so it gave a ring with
both the money of both (owner, 2026-12-30). What top players wear says which lines go together: two lines that are each common on a slot, and hardly ever on one
item, have different buyers. Reads the records database (worn_item, worn_roll). Not a command. Stdlib only.
"""
from __future__ import annotations

from datetime import datetime
import functools
import math
import re
import statistics
from collections import Counter, defaultdict

import craft_market as market
import craft_rules
import listings
import value_model

EXPECTED = 3.0   # wearers two lines would share by chance: below this too few are read to say that they don't go together
LUCK = 0.05      # how unlikely so few shared wearers must be by chance
READ = 20        # worn rares of a slot before "nobody wears this" says anything
KINDS = "explicit", "fractured", "desecrated", "crafted"


def kind(text: str) -> str:
    """A line without its rolls and element: what buyers choose by."""
    text = re.sub(r" \[above .*", "", text)
    return re.sub(r"\b(fire|cold|lightning)\b", "elemental", re.sub(r"[+-]?\(?\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?\))?", "#", text.lower())).strip()


def kinds(texts) -> set[str]:
    return {kind(part) for t in texts for part in re.split(r"\n| / ", t)}


@functools.lru_cache(maxsize=None)
def worn(slot: str) -> tuple[dict, ...]:
    """The rares top players wear in a slot (value_model.slot), each with its "kinds" of line."""
    import top_gear   # it reads craft.py
    pools = listings.bases()
    return tuple(i | {"kinds": kinds(t for k, t in i["lines"] if k in KINDS)} for i in top_gear.top_player_gear() if value_model.slot(pools.get(i["base"], "")) == slot)


def apart(items: tuple[dict, ...] | list[dict]) -> set[frozenset[str]]:
    """The pairs of lines that are worn together far less than chance would have it."""
    one, two, n = Counter(k for i in items for k in i["kinds"]), Counter(), len(items)
    for i in items:
        own = sorted(i["kinds"])
        two.update(frozenset((a, b)) for x, a in enumerate(own) for b in own[x + 1:])
    out, names = set(), sorted(k for k, c in one.items() if c >= EXPECTED)
    for x, a in enumerate(names):
        for b in names[x + 1:]:
            usual, met = one[a] * one[b] / n, two[frozenset((a, b))]
            if usual >= EXPECTED and met < usual / 2 and sum(math.exp(-usual) * usual ** k / math.factorial(k) for k in range(met + 1)) < LUCK:
                out.add(frozenset((a, b)))
    return out


@functools.lru_cache(maxsize=None)
def strangers(slot: str) -> frozenset[frozenset[str]]:
    return frozenset(apart(worn(slot)))


def clash(slot: str, texts: list[str]) -> list[tuple[int, int]]:
    """Places in `texts` of the lines that no one buyer wants together."""
    pairs, own = strangers(slot), [kinds([t]) for t in texts]
    return [(i, j) for i in range(len(own)) for j in range(i + 1, len(own)) if any(frozenset((a, b)) in pairs for a in own[i] for b in own[j] if a != b)] if pairs else []


def one_buyer(slot: str, lines: list[list]) -> list[list[list]]:
    """An item's lines as each of its possible buyers sees them: without those that buyer has no use for. One entry when all go together."""
    bad = clash(slot, [x[0] for x in lines])
    if not bad:
        return [lines]
    out = []
    for first in dict.fromkeys(i for pair in bad for i in pair):
        left = [first] + [k for k in range(len(lines)) if k != first]
        kept: list[int] = []
        for k in left:
            if not any((min(k, o), max(k, o)) in bad for o in kept):
                kept.append(k)
        if sorted(kept) not in out:
            out.append(sorted(kept))
    return [[lines[k] for k in own] for own in out]


def closest(slot: str, texts: list[str]) -> tuple[dict | None, set[str]]:
    """The top player's item with most of these lines, one with the wanted +levels first, and which it has."""
    want = kinds(texts)
    levels = {k for k in want if "to level" in k}
    best = max(worn(slot), key=lambda i: (len(levels & i["kinds"]), len(want & i["kinds"])), default=None)
    return best, want & best["kinds"] if best else set()


def wearer(slot: str, texts: list[str]) -> tuple[str, set[str], set[str]]:
    """The top player whose item has most of these lines: (who and what they play, the lines it has, the ones it lacks). ("", ...) when none is read."""
    want = kinds(texts)
    best, _ = closest(slot, texts)
    if not best:
        return "", set(), want
    return f"{best['who']} ({best['skill'] or 'no main skill shown'}, {best['ascendancy']}, level {best['level']}), {best['name'] or best['base']}", want & best["kinds"], want - best["kinds"]


# Unknown, not low: a robe with a third more energy shield than any saved one was priced at 28 and worth a mirror (the owner, 2026-12-30).
UNKNOWN = "most of its income is from items better than anything on sale, so what those bring is unknown: counted low, and it can be far more"


LUCKY = 3    # good lines on a start from which only a few exist. On 2026-12-30 a search for one saved two days before, the base of the best craft of the day, found none
FRESH = 24   # hours
HALF_DONE = 0.25   # share of the income from items with two open places or more, above which a craft counts as half a craft


def moment(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def spare(r: dict) -> dict | None:
    """The last open line of a finished weapon, and why it is left open: what the lines seen in such a place do to the price, by the saved listings with the same +levels, damage taken out.
    {"side", "n": listings, "same": lines that don't raise it, "more": lines that do}. An owner who sees an open line asks for a reason, and "worth nothing" has to be measured."""
    of = {p["n"]: p["lines"] if "lines" in p else [x for x in r["lines"] if x["n"] == p["n"]] for p in r["places"]}
    ends = [p for p in r["places"] if not p["use"] and p.get("dps") and p["met"]]
    room = lambda s, count: ends and sum(p["met"] for p in ends if sum(x["side"] == s and bool(count(x)) for x in of[p["n"]]) < 3) > 0.8 * sum(p["met"] for p in ends)  # noqa: E731
    side = next((s for count in (lambda x: True, lambda x: x["good"]) for s in ("suffix", "prefix") if room(s, count)), None)   # a last line nobody pays for is as good as an open one: craft.route leaves out the step that adds it
    if r.get("finish") or not side:
        return None
    levels = lambda t: next(iter(re.findall(r"\+(\d) to Level of all (?:Melee|Projectile|Attack)", t)), "0")  # noqa: E731
    have = max((levels(x["text"]) for p in ends for x in of[p["n"]]), default="0")
    rows = [x for x in market.kept(r["pool"]) if x["features"].get("dps") and not x["corrupted"] and x["div"] >= 1 and abs(int(levels(x["mods"])) - int(have)) <= 1]
    rows = mine if len(mine := [x for x in rows if x["base"] == r["base"]]) >= 40 else rows   # the damage has the base in it, so other bases of the slot say the same where this one has few
    if len(rows) < 40:
        return None
    by: dict[str, list[dict]] = defaultdict(list)
    for x in rows:
        by[levels(x["mods"])].append(x)
    xs, ys = [], []
    for group in by.values():   # damage and price beside the usual of their +levels
        a, b = (statistics.fmean(math.log(f(x)) for x in group) for f in (lambda x: x["features"]["dps"], lambda x: x["div"]))
        xs += [math.log(x["features"]["dps"]) - a for x in group]
        ys += [math.log(x["div"]) - b for x in group]
    flat, k = [x for g in by.values() for x in g], statistics.linear_regression(xs, ys).slope
    left = [y - k * v for v, y in zip(xs, ys)]
    good, kinds = {market.shape(x["text"]).lower() for p in ends for x in of[p["n"]] if x["good"]}, defaultdict(list)
    for x, e in zip(flat, left):
        for name, m in x["rarity"].items():
            if m and m["side"] == side and name not in good:
                kinds[name].append(e)
    edge = {n: (statistics.fmean(v), 2 * statistics.pstdev(left) / math.sqrt(len(v))) for n, v in kinds.items() if len(v) >= 8}
    same = [n for n, (e, w) in edge.items() if e - w <= 0]
    names = [k for k in ("critical hit chance", "critical damage bonus", "life leech", "stun buildup", "life per enemy killed", "dexterity", "intelligence") if any(all(w in n for w in k.replace("leech", "leeches").split()) for n in same)]
    return {"side": side, "n": len(rows), "same": same, "names": names[:3], "more": [[n, round(math.exp(e), 2)] for n, (e, w) in edge.items() if e - w > 0]} if edge else None


def doubts(r: dict) -> list[str]:
    """What is still unproven about a craft of which the owner sold nothing yet. Said beside it, never a reason to refuse it or to put it lower: only what was sold before would be left, and no new
    craft would ever be found (decision 0069)."""
    if r["proof"] == "sales":
        return []
    out = ["the price rests on what others ask"]
    if min(r["profit"], r["promised"] or 0) - (r["brings"] or 0) / 3 <= 0:
        out.append("it makes nothing if the items sell for a third less")
    if r["uses"] is not None and r["loses"] is not None and (r["uses"] < 2 and r["loses"] < 0.1 or r["loses"] < 0.05):
        out.append("it hardly ever loses, and such a gap mostly means that a price is wrong or gone")
    return out


def wearers(base: str, pool: str) -> dict | None:
    """How many characters of the ladder wear a rare of this kind and of this base: {"kind", "all", "base", "level", "day", "lines"}. None when nobody counted the slot."""
    import top_gear   # it reads craft.py
    if not hasattr(wearers, "rows"):
        wearers.rows = top_gear.newest("worn", top_gear.captures())
    day, rows = wearers.rows
    row = next((x for x in rows if not x["base"] and top_gear.fits(x["item"], "", base, pool)), None)
    return row and {"kind": row["item"], "all": row["total"], "base": dict(row.get("bases") or []).get(base, 0), "level": row["level"], "day": day, "lines": row["lines"]}


def faults(r: dict, slot: str, full: int = 6) -> list[str]:
    """What stops a craft from being offered. r: a row of craft.py (row_of). [] when nothing here speaks against it; whether it is any good, only a reader can say.
    full: how many lines such an item can hold (craft_market.places)."""
    out, sold = [], [p for p in r["places"] if not p["use"] and p["role"] == "sell"]
    of = {p["n"]: [x for x in r["lines"] if x["n"] == p["n"]] for p in r["places"]}
    all_sold = sum(p["met"] for p in sold)
    if r["proof"] == "guess":
        out.append(UNKNOWN)
    if r["loses"] > 0.5 or r["typical"] <= 0:
        out.append(f"it usually loses money: {r['loses']:.0%} of the time, {r['typical']:.1f} div in the middle")
    goods = lambda n: [x["text"] for x in of.get(n, ()) if x["good"]]  # noqa: E731
    for p in sorted(sold, key=lambda p: -p["met"] * p["sells"])[:3]:
        own = goods(p["n"])
        if bad := clash(slot, own):
            i, j = bad[0]
            out.append(f"no one buyer wants both {own[i]!r} and {own[j]!r}: top players hardly ever wear them together")
            break
    at = {p["n"]: p for p in r["places"]}
    asks = market.line_asks(listings.bases().get(r.get("base", ""), ""), r.get("base", ""))
    lock = lambda n: market.alone(asks, [(x["text"], True) for x in of.get(n, ()) if x["good"] and x.get("locked")])  # noqa: E731   # searches found what the locked line asks with anything or nothing beside it
    for x in r.get("leads", ()):
        was, now = at[x["n"]], at.get(x["to_n"])
        if now and lock(now["n"]) <= lock(was["n"]) and not now["use"] and was["use"] and was["sells"] and sorted(goods(was["n"])) == sorted(goods(now["n"])) and now["sells"] > max(1.3 * was["sells"], was["sells"] + 1) and now["met"] >= 0.05 and (now.get("dps") or 0) <= (was.get("dps") or 0) * 1.01:   # a line of its own too low to count can still add damage
            out.append(f"{was['use']} changes only lines nobody pays for, yet the item then counts as {now['sells']:.1f} div instead of {was['sells']:.1f}")
            break
    if len(worn(slot)) >= READ and sold:
        own = goods(max(sold, key=lambda p: p["met"] * p["sells"])["n"])
        _, has, lacks = wearer(slot, own)
        if own and len(lacks) > len(has):
            out.append("no top player read wears even half of its lines on one item: " + ", ".join(sorted(kinds(own))))
    top = max(sold, key=lambda p: p["met"] * p["sells"], default=None)
    backed = any(b["what"] == "why it stops with room left" and b["basis"] == "market" for b in r.get("basis", ()))   # going on was worked out as worse, and saved items with as much room ask as much
    income = lambda l: sum(p["met"] * p["sells"] for p in l)  # noqa: E731
    early = top and income(p for p in sold if 0 < len(of[p["n"]]) < full - 1) > HALF_DONE * income(sold)   # one lucky end in a hundred, best of a hundred ends, put a craft out that fills the item in all others (2027-01-01)
    if top and 0 < len(of[top["n"]]) < full and not backed and not lock(top["n"]) and (early or not ((left := spare(r)) and not left["more"])):   # with one line open, none of that side is known to raise the price
        out.append(f"it stops half way: what it sells has {len(of[top['n']])} lines and room for more, and neither going on nor saved items with as much room say that stopping is right")
    if slot == "boots" and top and not any("Movement Speed" in x["text"] for x in of[top["n"]]):
        out.append("boots without movement speed: the owner wants it on every pair (2026-12-26)")
    if len(goods(1)) >= (2 if r["start_rarity"] == "magic" else LUCKY) and r.get("start_seen") and (old := (moment(r["at"]) - moment(r["start_seen"])).total_seconds() / 3600) > FRESH:
        out.append(f"what it starts from is a lucky find, last seen for sale {old:.0f} hours ago: look whether one can be bought before anybody counts on it")
    if any(b["what"] == "start price" and "on other bases" in b["says"] for b in r.get("basis", ())):
        out.append(f"nobody listed such a {r['base']} to start from, only the same lines on other bases: search for one before anybody counts on its price")
    if any(b["what"] == "start price" and "nobody looked for such a start" in b["says"] for b in r.get("basis", ())):
        out.append("its start is a guess: no saved listing offers one, as nobody looked. Search for it first (craft_starts.py --craft <id>)")
    if all_sold:
        for text in goods(1):
            kept = sum(p["met"] for p in sold if kinds([text]) <= kinds(goods(p["n"])))
            if kept < all_sold / 2:
                out.append(f"it asks for {text!r} at the start, which most finished ones no longer have")
    return list(dict.fromkeys(out))
