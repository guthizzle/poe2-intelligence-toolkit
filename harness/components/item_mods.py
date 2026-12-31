"""get_item_mods: the modifiers a base type can roll, with tiers, weights and the chance per roll.

Wraps tools/mods.py (load and odds). Its find_pool takes the first line that contains the name, so names are matched here
and it is only ever given what fits one pool.
"""
from __future__ import annotations

import difflib
import re

from harness.core import ROOT, Answer, Problem, Tool, next_call, rel, source, toolkit, warn, words

SOURCES = ("item", "desecrated", "conquerors", "corrupted")
README = ROOT / "data/item-mods/README.md"
TIERS_HINT = "only the best tier of each modifier is listed; give text for every tier"


def base_rows(names) -> list[tuple[str, str, str]]:
    """(name, class, pool) from data/item-bases/names.md, without the game's own unused bases ([DNT])."""
    found = re.findall(r"^\| (.+?)\*? \| ([^|]+) \| [^|]* \| \[([a-z0-9-]+)\]", names.read_text(encoding="utf-8"), re.M)
    return [r for r in found if not r[0].startswith("[DNT")]


def find_base(name: str, rows: list[tuple[str, str, str]]) -> tuple[str | None, str]:
    """(base name, pool), the name None when only a group of bases was named. Raises not_found or ambiguous."""
    key = words(name)
    pools = {p.stem for p in (ROOT / "data/item-mods/pools").glob("*.md")} - {"INDEX"}
    if "-".join(key) in pools:
        return None, "-".join(key)
    exact = [r for r in rows if words(r[0]) == key]
    fits = [exact] if exact else [
        [r for r in rows if all(any(same(k, w) for w in words(" ".join(r))) for k in key)]
        for same in (lambda k, w: w in (k, k + "s"), lambda k, w: len(k) > 2 and w.startswith(k))] if key else []
    for got in fits:
        hit = sorted({r[2] for r in got})
        if len(hit) == 1:
            return got[0][0] if len({r[0] for r in got}) == 1 else None, hit[0]
        if hit:
            raise Problem("ambiguous", f"{name[:80]!r} fits {len(hit)} groups of bases that roll different modifiers. "
                                       "Give the full base name, or one of these.", choices=hit)
    plain = {" ".join(words(r[0])): r[0] for r in rows}
    near = [plain[n] for n in difflib.get_close_matches(" ".join(key)[:80], plain, 8, 0.6)]
    raise Problem("not_found", f"No base type or pool is called {name[:80]!r}. Uniques are not bases: their modifiers are fixed.",
                  choices=near)


def nothing(m, all_mods, pool, text, ilvl, side, origin) -> Problem:
    """Why no row is left, so that "nothing matches" is never read as "can't exist"."""
    def match(rows):
        return [r for r in rows if (text or "").lower() in r["text"].lower() and side in (None, r["generation_type"])]
    if not all_mods:
        return Problem("not_found", f"No {origin} modifiers are recorded for {pool}.")
    args = {"base": pool, "text": text, "side": side}
    higher = match(all_mods)
    if higher:
        need = min(r["ilvl"] for r in higher)
        return Problem("not_found", f"{pool} can roll it, but only from item level {need}.",
                       retry=next_call("get_item_mods", **args, ilvl=need, source=origin) if need <= 100 else None)
    for other in SOURCES:
        if other != origin and not (side and other == "corrupted") and match(m.load(pool, other)):
            return Problem("not_found", f"Not among the {origin} modifiers of {pool}, but it is among the {other} ones.",
                           retry=next_call("get_item_mods", **args, ilvl=100, source=other))
    want = set(words(text or ""))
    near = {r["text"].replace("\n", " / "): len(want & set(words(r["text"]))) for r in all_mods if r["tier"] == 1}
    return Problem("not_found", f"No {origin} modifier of {pool} fits. text must be a run of words exactly as the modifier has it.",
                   choices=sorted((t for t in near if near[t]), key=lambda t: -near[t]))


def get_item_mods(base: str, text: str | None = None, ilvl: int = 82, side: str | None = None, source: str = "item",
                  limit: int = 20, offset: int = 0) -> Answer:
    import mods as m
    if source == "corrupted" and side:
        raise Problem("invalid", "Corrupted modifiers are neither prefix nor suffix: leave side out.",
                      retry=next_call("get_item_mods", base=base[:200], text=text and text[:200], source=source))
    name, pool = find_base(base, base_rows(m.NAMES))
    all_mods = m.load(pool, source)
    rows = [r for r in all_mods if r["ilvl"] <= ilvl and (text or "").lower() in r["text"].lower()
            and side in (None, r["generation_type"])]
    if not rows:
        raise nothing(m, all_mods, pool, text, ilvl, side, source)
    rows.sort(key=lambda r: (r["generation_type"], r["family"], r["tier"]))

    # A chance needs a real weight for every modifier on that side: one unknown or estimated weight spoils the total.
    chance = m.odds(all_mods, ilvl, 0, []) if source == "item" else {}
    no_chance = {}
    for s in sorted({r["generation_type"] for r in rows}):
        kinds = {r["weight_source"] for r in all_mods if r["generation_type"] == s and r["ilvl"] <= ilvl}
        if "unknown" in kinds:
            no_chance[s] = "some or all weights are unknown: nobody has published them"
        elif "coe (equal)" in kinds:
            no_chance[s] = "weights are estimates: Craft of Exile gives every modifier the same one"
    chance = {r["id"]: chance[r["id"]] for r in rows if r["id"] in chance and r["generation_type"] not in no_chance}

    def pct(part) -> float | None:
        got = [chance[r["id"]] for r in part if r["id"] in chance]
        return float(f"{sum(got) * 100:.2f}") if got else None  # rounded the way tools/mods.py prints it

    lines = [[r] for r in rows]
    if not text:  # over 100 rows: one line for each modifier, best tier first
        families: dict[tuple, list] = {}
        for r in rows:
            families.setdefault((r["generation_type"], r["family"]), []).append(r)
        lines = list(families.values())
    if offset >= len(lines):
        raise Problem("invalid", f"offset {offset} is past the end: there are {len(lines)}.")
    out = []
    for line in lines[offset:offset + limit]:
        r = line[0]
        out.append({"side": r["generation_type"], "tier": r["tier"], "ilvl": r["ilvl"], "text": r["text"].replace("\n", " / "),
                    "group": ", ".join(r["groups"]), "weight": r["weight"], "weight_from": r["weight_source"], "chance_pct": pct([r])})
        if not text:
            out[-1] |= {"tiers": len(line), "any_tier_pct": pct(line)}
    data = {"base": name, "pool": pool, "ilvl": ilvl, "source": source, "total": len(lines), "mods": out, "no_chance": no_chance,
            "chance_means": "chance_pct: one random roll on an empty prefix or suffix slot, with an orb that has no minimum modifier level"}
    if text:
        data["any_of_these_pct"] = {s: pct([r for r in rows if r["generation_type"] == s]) for s in ("prefix", "suffix")}
    else:
        data["shows"] = TIERS_HINT

    def page(kept: int) -> dict:
        return next_call("get_item_mods", base=pool, text=text, ilvl=ilvl, side=side,
                         source=source, limit=limit, offset=offset + kept)
    more, left = None, len(lines) - offset - len(out)
    if left:
        more = {"reason": f"{left} more" + ("" if text else f"; {TIERS_HINT}"), "next": page(len(out))}
    elif len(rows) > len(lines):
        first = next(line[0] for line in lines if len(line) > 1)
        words_only = max(re.split(r"\(?-?[\d.]+(?:-+[\d.]+\))?|\n", first["text"]), key=len).strip()
        more = {"reason": TIERS_HINT, "next": next_call("get_item_mods", base=pool, text=words_only, ilvl=ilvl, side=side, source=source)}
    sides = {r["generation_type"] for r in rows}  # a chance rests on the weights of its whole side
    return Answer(data, sources_for(pool, [r for r in all_mods if r["generation_type"] in sides]), warnings_for(rows, no_chance), more, cut="mods", page=page)


def field(text: str, key: str) -> str | None:
    found = re.search(rf"\b{key}: ([a-z0-9.\-]+)", text)
    return found and found[1]


def sources_for(pool: str, rows: list[dict]) -> list[dict]:
    readme = README.read_text(encoding="utf-8")
    out = [source("D-item-mods", "dataset", f"data/item-mods/pools/{pool}.md", field(readme, "game_version"), field(readme, "confidence"))]
    if any(r["weight_source"].startswith("coe") for r in rows):
        import mods
        page = (ROOT / "research" / "raw" / mods.mod_weights.COE.with_suffix(".md").name).read_text(encoding="utf-8")  # a raw entry, used as the dataset it is; it states no confidence
        out.append(source("R-0374", "dataset", rel(mods.mod_weights.COE),
                          field(page, "game_version"), field(page, "confidence")))
    return out


def warnings_for(rows: list[dict], no_chance: dict) -> list[dict]:
    out = [warn("pool_not_item")]
    count = {k: sum(r["weight_source"] == k for r in rows) for k in ("unknown", "coe (equal)", "coe")}
    said = [f"{n} of {len(rows)} weights {what}" for n, what in (
        (count["unknown"], "are unknown"), (count["coe (equal)"], "are estimates"),
        (count["coe"], "come from Craft of Exile because poe2db has none")) if n]
    if said or no_chance:
        out.append(warn("partial_data", "; ".join(said + [f"no {s} chance can be given" for s in no_chance]) + ("." if not no_chance else f". {toolkit.DECIDE}")))
    return out


TOOLS = [Tool(
    "get_item_mods",
    "The modifiers a base type can roll: side, tier, item level needed, weight and chance per roll. Use for crafting odds and to "
    "check that a modifier can be on an item. Without text it lists the best tier of each modifier; with text, every tier. "
    "A null chance means the weights are unknown or estimated (no_chance says which): judge it yourself, and say so. Not for uniques.",
    {"type": "object", "additionalProperties": False, "required": ["base"], "properties": {
        "base": {"type": "string", "description": "base type (\"Ancestral Tiara\"), item class (\"quarterstaff\") or pool (\"helmets-int\")"},
        "text": {"type": "string", "description": "only modifiers containing this run of words, as written on the item (\"maximum energy shield\"). Give it for any question about one stat."},
        "ilvl": {"type": "integer", "description": "item level", "default": 82, "minimum": 1, "maximum": 100},
        "side": {"type": "string", "description": "only this side; leave out unless the question names it", "enum": ["prefix", "suffix"]},
        "source": {"type": "string", "description": "where the modifier comes from: item is a normal roll", "enum": list(SOURCES), "default": "item"},
        "limit": {"type": "integer", "description": "most lines to return", "default": 20, "minimum": 1, "maximum": 100},
        "offset": {"type": "integer", "description": "lines to skip, for the next page", "default": 0, "minimum": 0}}},
    get_item_mods,
    ({"base": "Ancestral Tiara", "text": "maximum energy shield"}, {"base": "quarterstaff", "side": "prefix"},
     {"base": "Dreaming Quarterstaff", "source": "desecrated"}))]
