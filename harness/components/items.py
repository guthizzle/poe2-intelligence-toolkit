"""Things you can own: look one up by name (get_item), or list the uniques that fit a build (filter_uniques).

Wraps tools/find.py (names, texts, the unique filter), tools/obtainable.py (what 1.0 removed) and prices.Book.
"""
from __future__ import annotations

import csv
import datetime as dt
import difflib
import json
import re
from pathlib import Path

from harness.core import (ROOT, Answer, Problem, Tool, next_call, rel, source, utc, warn, words)

KINDS = ["unique", "base", "gem", "rune", "currency"]
SLOTS = ["amulet", "belt", "body-armour", "boots", "charm", "flask", "gloves", "helmet", "jewel", "offhand", "relic", "ring",
         "tablet", "unknown", "weapon"]
# The files a name is looked up in. While one is missing, "not found" would be a guess.
NAME_FILES = ("data/uniques/uniques.jsonl", "data/item-bases/bases.jsonl", "data/item-mods/socketables.md",
              "data/skill-gems-1_0/gems")
# Price pages whose items have a dataset: a name missing there means the dataset can't be read, not that it is currency.
OWN_DATA = ("unique-", "lineage-support-gems", "runes", "soul-cores", "idols", "precursor-tablets")
UNITS = "attack_time in ms; critical_strike_chance and movement_speed in 1/100 %"


def missing_warnings() -> list[dict]:
    import find
    text = find.missing_data()
    return [warn("source_unavailable", text)] if text else []


def short_tables() -> str:
    """What the item tables lack when setup built them from Path of Building alone, or ""."""
    import find
    try:
        built = json.loads((find.ROOT / "data/uniques/_source.json").read_text(encoding="utf-8"))["built_from"]
    except (OSError, ValueError, KeyError):
        return ""
    if not all(s.startswith("pob-poe2") for s in built):
        return ""
    return "The item tables here come from Path of Building alone, which lacks tablets, waystones, relics and some uniques."


def record(row: tuple) -> dict:
    """The data file's own line behind a search row."""
    import find
    return next(r for n, r in find.jsonl(row[5]) if n == row[6])


# --- finding the name ---------------------------------------------------------
def named_things(index, book) -> list[dict]:
    """Every name get_item knows. Currency, omens and the like have no dataset: their price row is all there is."""
    rows = [index.row(i) for ids in index.names.values() for i in ids]
    out = [{"name": r[2], "kind": r[0], "row": r, "words": words(r[2])} for r in rows if r[0] in KINDS]
    known = {tuple(t["words"]) for t in out}
    for r in book.rows.values() if book else ():
        name = r["key"].split("/", 1)[-1]
        if "divine" in r and tuple(words(name)) not in known and not r["key"].startswith(OWN_DATA):
            out.append({"name": name, "kind": "currency", "row": None, "words": words(name)})
    return out


def drop_level(thing: dict) -> int:
    hit = re.search(r"drops from level (\d+)", thing["row"][4]) if thing["kind"] == "base" else None
    return int(hit[1]) if hit else 0


def near_names(want: list[str], things: list[dict]) -> list[dict]:
    """Things whose name holds every word asked for (or its start), likeliest first."""
    from find import STOP
    parts = [w for w in want if w not in STOP]
    if not parts:
        return []
    found = []
    for t in things:
        if all(p in t["words"] or len(p) > 2 and any(w.startswith(p) for w in t["words"]) for p in parts):
            whole = all(p in t["words"] for p in parts)
            found.append((not whole, t["words"][0] in ("runeforged", "runemastered"), -drop_level(t), t["name"], t["kind"]))
    return [{"name": f[3], "kind": f[4]} for f in sorted(set(found))]


def shown(things: list[dict]) -> list[str]:
    return list(dict.fromkeys(f"{t['name']} ({t['kind']})" for t in things))


def pick(name: str, kind: str | None, things: list[dict]) -> tuple[dict, list[dict]]:
    """(the thing called name, others with that name), or Problem."""
    want = words(name)
    same = [t for t in things if t["words"] == want]
    if not same and want:  # a unique's old name is only kept squashed: "infernoclasp"
        import find
        old = {u["name"] for _, u in find.jsonl(NAME_FILES[0]) if "".join(want) in (u["renamed_from"], *("".join(words(n)) for n in u.get("second_names", ())))}
        same = [t for t in things if t["kind"] == "unique" and t["name"] in old]
    hits = [t for t in same if kind in (None, t["kind"])]
    if same and not hits:
        raise Problem("not_found", f"{same[0]['name']} is not a {kind}.", choices=shown(same),
                      retry=next_call("get_item", name=same[0]["name"], kind=same[0]["kind"]))
    if not kind and {t["kind"] for t in hits} == {"base", "rune"}:  # one thing in two files; the rune file has its effect
        hits = [t for t in hits if t["kind"] == "rune"]
    if len({t["kind"] for t in hits}) > 1:
        raise Problem("ambiguous", f"{len(hits)} different things are called {hits[0]['name']}.", choices=shown(hits),
                      retry=next_call("get_item", name=hits[0]["name"], kind=hits[0]["kind"]))
    if hits:
        # The gem itself before an item's or weapon's skill of the same name; the best base first.
        hits.sort(key=lambda t: (t["kind"] == "gem" and "source: gem" not in t["row"][4], -drop_level(t),
                                 len(t["row"][1]) if t["row"] else 0))
        return hits[0], hits[1:]
    near = near_names(want, [t for t in things if kind in (None, t["kind"])])
    if near:
        raise Problem("ambiguous", f"Nothing is called exactly {name[:80]!r}; {len(near)} names contain it.", choices=shown(near),
                      retry=next_call("get_item", name=near[0]["name"], kind=near[0]["kind"]))
    raise Problem("not_found", f"No item is called {name[:80]!r}. Quest items, and currency nobody has priced, are not in the data.",
                  choices=close_names(want, things), retry=next_call("search_knowledge", query=name[:200]))


def close_names(want: list[str], things: list[dict]) -> list[str]:
    """Likely spellings of a mistyped name."""
    typed = " ".join(want)
    if not 4 <= len(typed) <= 60:
        return []
    names = {" ".join(t["words"]): t for t in things}
    return shown([names[n] for n in difflib.get_close_matches(typed, names, 4, 0.8)])


# --- what is said about it ----------------------------------------------------
def obtainable_state(thing: dict) -> tuple[dict, list[dict]]:
    """({status, note}, warnings). "listed" means our 1.0 data has it and nothing marks it removed; that is not proof it drops."""
    import obtainable
    name, kind = thing["name"], thing["kind"]
    if kind == "currency":
        return {"status": "listed", "note": "on sale at poe.ninja when the price was taken"}, []
    gone, note = None, "in our 1.0 data and not marked as removed"
    if kind == "unique":
        if not any((obtainable.POB / "Data" / "Uniques").rglob("*.lua")):
            return ({"status": "not checked", "note": "in the 1.0 unique list, but the list of removed uniques comes with Path of "
                                                      "Building, which is not installed here"},
                    [warn("pob_unavailable", "Could not check whether this unique was removed from the game: Path of Building is not "
                                             "installed here (tools/pob_sync.py). Don't say it can be had.")])
        if words(name) in [words(g) for g in obtainable.uniques()[1]]:
            gone = "Path of Building marks it as no longer obtainable"
    elif kind == "gem":
        page = "gems/" + thing["row"][5].rsplit("/", 1)[-1]
        row = next((r for r in obtainable.gem_rows() if r["file"] == page), None)
        if row is None or not obtainable.gem_known(row):
            return ({"status": "unconfirmed", "note": f"no 1.0 data beyond the patch notes: {row['notes_detail'] or row['notes_1_0']}"
                     if row else "not in the gem catalogue"}, [warn("partial_data", "This gem's numbers are not in the harness.")])
        gone = obtainable.gem_gone(row)
    elif name not in obtainable.bases():
        gone = "removed by the 1.0.0 notes"
    if gone:
        return {"status": "no", "note": gone}, [warn("not_obtainable", f"{name} does not exist in 1.0: {gone}.")]
    return {"status": "listed", "note": note}, [warn("listed_is_not_obtainable")] if kind == "unique" else []


def price_of(thing: dict, book) -> tuple[dict | None, list[dict], list[dict]]:
    """(price, sources, warnings). The number is Book's; the same snapshot's rows show what Book folds into it."""
    import find
    import prices
    unique = thing["kind"] == "unique"
    row = next((r for r in book.rows.values() if "divine" in r and r["key"].startswith("unique-") == unique
                and words(r["key"].split("/", 1)[-1]) == thing["words"]), None)
    if row is None:
        return None, [], [warn("partial_data", "No price is saved for this.")] if unique or thing["kind"] == "rune" else []
    page, name = row["key"].split("/", 1)
    folder = prices.PRICES / Path(row["source"]).name
    with open(folder / "prices.tsv", encoding="utf-8", newline="") as f:
        versions = [{k: v for k, v in (("base", r["base"]), ("variant", r["variant"]), ("corrupted", r["corrupted"] == "1"),
                                       ("divine", float(r["divine"])), ("listed", int(r["listings"] or 0))) if v not in ("", False)}
                    for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                    if r["divine"] and (r["page"], r["name"]) == (page, name)]
    note = (folder / "INDEX.md").read_text(encoding="utf-8")
    gap = book.as_of - row["time"]
    fresh = "too-old" if gap > prices.STALE else "old" if gap > prices.OLD else "fresh"
    price = {"key": row["key"], "covers": prices.covers(row["key"]), "divine": book.price(row["key"]), "status": row["status"], "at": utc(row["time"]),
             "age_h": round(gap / dt.timedelta(hours=1), 1), "freshness": fresh, "listed": int(row["listed"] or 0) or None,
             "league": prices.LEAGUE if prices.LEAGUE in note else "unknown"}
    warnings = []
    if row["note"]:
        price["base"] = row["note"]
    if len(versions) > 1:
        price["versions"] = sorted(versions, key=lambda v: v["divine"])
    if unique:
        text = f"{price['divine']:.3g} div is the cheapest copy of any roll{' on ' + row['note'] if row['note'] else ''}. Never quote it for a copy with particular rolls."
        if len(versions) > 1:
            text += f" It is sold in {len(versions)} versions at different prices: name the one you mean (price.versions)."
        warnings.append(warn("any_roll_price", text))
    elif len(versions) > 1:
        warnings.append(warn("partial_data", f"{price['divine']:.3g} div is the cheapest of {len(versions)} versions at different "
                             f"prices{' (' + row['note'] + ')' if row['note'] else ''}: name the one you mean (price.versions)."))
    if fresh != "fresh":
        warnings.append(warn("price_too_old" if fresh == "too-old" else "price_old", f"This price was taken {price['at']}, {price['age_h']:.0f} hours ago."))
    usual = book.usual(row["key"])
    if usual and usual["unusual"]:
        warnings.append(warn("price_unusual", f"This price is {usual['gap']:+.0%} against its recent average of {usual['average']:.3g} div."))
    version = find.front_matter(note)[0].get("game_version")
    return price, [source(f"D-prices/{folder.name}", "price", rel(folder / "prices.tsv"), version, "observed", at=price["at"])], warnings


def details(thing: dict, index) -> tuple[dict, list[dict], dict | None]:
    """(what the data says about it, warnings, the call that gives more)"""
    kind, row = thing["kind"], thing["row"]
    if kind == "currency":
        return {"read": [r[1] for r in index.search(thing["name"], 2, {"library"})[:2]]}, [], None
    if kind == "gem":
        found = re.search(r"\*\*Kind:\*\* ([^,\n]+)", row[4])
        return {"gem_kind": found[1].strip() if found else None, "text": row[4]}, [], None
    if kind == "rune":
        return {"text": row[4]}, [], None
    r = record(row)
    if kind == "base":
        out = {k: r[k] for k in ("item_class", "drop_level", "requirements", "properties", "grants", "mod_pool")}
        out["implicits"] = [i["text"] for i in r["implicits"]]
        out["property_units"] = UNITS
        more = {"reason": "the modifiers it can roll", "next": next_call("get_item_mods", base=thing["name"])} if r["mod_pool"] else None
        return out, [], more
    out = {k: r[k] for k in ("slot", "item_class", "base_type", "level", "requirements", "implicit", "explicit", "grants_skills", "mechanics")}
    out |= {k: r[k] for k in ("utility_lines", "hidden_lines", "cultivated_mods", "some_copies", "patch_notes_1_0", "renamed_from", "note", "second_names", "corrections", "difference_reason") if r.get(k)}
    out |= {"change_in_1_0": r["change_0_5_to_1_0"], "stats_known": r["stats"]}
    warnings = []
    if r["stats"] not in ("ranges", "fixed"):
        warnings.append(warn("partial_data", {"not-published": "UNEVALUATED: its modifiers are not published, so nobody can judge it yet.",
                                              "single-roll": "These numbers come from one copy, not the roll ranges."}.get(
                                                  r["stats"], "Few or none of its modifiers are published.")))
    if r["patch_notes_1_0"] and r["change_0_5_to_1_0"] in ("reworked", "rebalanced"):
        warnings.append(warn("partial_data", "Where patch_notes_1_0 and the listed modifiers differ, the official notes are right."))
    return out, warnings, None


def get_item(name: str, kind: str | None = None) -> Answer:
    import find
    import prices
    labelled = re.fullmatch(rf"(.+) \(({'|'.join(KINDS)})\)", name)  # a choice from an earlier answer
    if labelled:
        name, kind = labelled[1], kind or labelled[2]
    warnings = missing_warnings()
    try:
        book = prices.Book()
    except (OSError, ValueError, KeyError, SystemExit) as e:  # an item is still worth showing without its price
        book = None
        warnings.append(warn("source_unavailable", f"Saved prices could not be read ({type(e).__name__}), so there is no price."))
    index = find.Index()
    try:
        thing, others = pick(name, kind, named_things(index, book))
    except Problem as p:
        gone = [f for f in NAME_FILES if not (find.ROOT / f).exists()] + ([] if book else ["data/prices"])
        if p.status == "not_found" and gone:
            raise Problem("unavailable", f"{name[:80]!r} was not found, but {', '.join(gone)} can't be read here. "
                                         "That doesn't mean the item doesn't exist.", warnings=warnings) from None
        if p.status == "not_found" and not p.choices and short_tables():
            raise Problem("unavailable", f"{name[:80]!r} was not found. {short_tables()} That doesn't mean the item doesn't exist.",
                          warnings=warnings) from None
        p.warnings += warnings
        raise
    extra, notes, more = details(thing, index)
    state, state_notes = obtainable_state(thing)
    if state["status"] == "no":
        more = None
    sources, price = [], None
    if thing["row"]:
        r = thing["row"]
        sources.append(source(r[1], thing["kind"], f"{r[5]}:{r[6]}", index.meta(r)["game_version"], "game-data"))
    if book:
        price, seen, price_notes = price_of(thing, book)
        sources += seen
        warnings += price_notes
    if thing["kind"] == "unique" and state["status"] == "not checked" and price and price["listed"] and price["freshness"] != "too-old":
        state = {"status": "listed", "note": f"{price['listed']} on sale at poe.ninja, {price['at']}, league {price['league']}"}
        state_notes = []
    if others:
        notes.append(warn("partial_data", f"{len(others)} other {'entry has' if len(others) == 1 else 'entries have'} this name and may "
                                          "differ: see `also`."))
    data = {"name": thing["name"], "kind": thing["kind"], **extra, "obtainable": state, "price": price,
            "also": [t["row"][1] for t in others]}
    return Answer(data, sources, state_notes + notes + warnings, more)


# --- the filter ---------------------------------------------------------------
def filter_uniques(limit: int, offset: int, new_in_1_0: bool, build: str | None = None, mechanics: list | None = None,
                   slot: str | None = None, max_level: int | None = None, text: str | None = None) -> Answer:
    import find
    if not (build or mechanics or slot or max_level or text or new_in_1_0):
        raise Problem("invalid", "Give at least one filter: build, mechanics, new_in_1_0, slot, max_level or text.")
    known = {m for _, u in find.jsonl(NAME_FILES[0]) for m in u["mechanics"]}
    if not known:
        raise Problem("unavailable", f"{NAME_FILES[0]} is missing or empty in this copy, so uniques can't be filtered. "
                                     "That doesn't mean none fit.")
    mechs = ["-".join(words(m)) or m for m in mechanics or []]
    try:
        rows, used, blank = find.filter_uniques(mechs, new_in_1_0, slot, max_level, text, build)
    except SystemExit as e:  # the data is there, so what is left is a mechanic it doesn't know
        raise Problem("invalid", str(e.code).split(" Known:")[0][:300], "unknown_value", choices=sorted(known), all_choices=True) from None
    names = {u["name"] for u, _, _ in rows}
    # A unique with only some of its lines published can fail a filter for a line nobody has seen.
    blank += [u["name"] for u, _, _ in find.filter_uniques((), new_in_1_0, slot, max_level)[0]
              if u["stats"] == "partial" and u["name"] not in names]
    asked = {k: v for k, v in (("build", build), ("new_in_1_0", new_in_1_0), ("slot", slot), ("max_level", max_level), ("text", text)) if v}
    if offset and offset >= len(rows):
        raise Problem("invalid", f"offset {offset} is past the end: {len(rows)} uniques fit.")
    page = [{"name": u["name"], "slot": u["slot"], "level": u["level"], "change_in_1_0": u["change_0_5_to_1_0"],
             "matching_lines": lines, "defence_only": defence} for u, lines, defence in rows[offset:offset + limit]]

    def rest(kept: int) -> dict:
        return next_call("filter_uniques", **asked, mechanics=mechanics, limit=limit, offset=offset + kept)

    left = len(rows) - offset - len(page)
    version = find.front_matter((find.ROOT / "data/uniques/README.md").read_text(encoding="utf-8"))[0].get("game_version")
    warnings = [warn("listed_is_not_obtainable")]
    if blank:
        warnings.append(warn("partial_data", f"UNEVALUATED: {len(blank)} uniques were not judged, because their stats aren't published or only partly. Name them (cannot_judge)."))
    if short_tables():
        warnings.append(warn("partial_data", f"More uniques may fit. {short_tables()}"))
    if max_level and any(u["level"] is None for u, _, _ in rows):
        warnings.append(warn("partial_data", "A unique with level null has no known level requirement; it passed max_level unchecked."))
    return Answer({"filters": {**asked, "mechanics": used}, "total": len(rows), "uniques": page, "cannot_judge": blank},
                  [source("D-uniques", "unique", NAME_FILES[0], version, "game-data")], warnings + missing_warnings(),
                  {"reason": f"{left} more", "next": rest(len(page))} if left > 0 else None, cut="uniques", page=rest)


TOOLS = [
    Tool("get_item",
         "Look up one named thing you can own: a unique, base type, gem or support, rune or soul core, or a currency, omen or essence. "
         "Returns its exact 1.0 text, requirements, whether it changed in 1.0, whether it still exists, and its latest saved price. "
         "Use it before relying on any item's or gem's stats. For the mods a rare base can roll use get_item_mods; for how a price "
         "moved use get_market_history; to find uniques by what they do use filter_uniques.",
         {"type": "object", "additionalProperties": False, "required": ["name"], "properties": {
             "name": {"type": "string", "description": "The item's name, such as \"Mageblood\", \"Contagion\" or \"Fracturing Orb\"."},
             "kind": {"type": "string", "enum": KINDS, "description": "Only if the name is shared by two kinds of thing."}}},
         get_item, ({"name": "The Flame of Hope"}, {"name": "Spark"}, {"name": "Fracturing Orb"})),
    Tool("filter_uniques",
         "List the uniques that fit a build or a mechanic: new in 1.0, by slot, level, mechanic or words in their mods, with the lines "
         "that match. Use it for \"which uniques...\" questions and for finding new uniques for a build. For one unique you can already "
         "name use get_item.",
         {"type": "object", "additionalProperties": False, "required": [], "properties": {
             "build": {"type": "string", "description": "A build in words; its mechanics are picked out (\"chayula poison build\")."},
             "mechanics": {"type": "array", "items": {"type": "string"},
                           "description": "Mechanic tags, any of them: poison, chaos, minion, spirit... A wrong tag returns the full list."},
             "new_in_1_0": {"type": "boolean", "default": False, "description": "Only uniques added in 1.0."},
             "slot": {"type": "string", "enum": SLOTS, "description": "Only this slot."},
             "max_level": {"type": "integer", "minimum": 1, "maximum": 100, "description": "Highest level requirement."},
             "text": {"type": "string", "description": "Words a modifier line must contain, as one phrase."},
             "limit": {"type": "integer", "default": 8, "minimum": 1, "maximum": 40, "description": "Uniques to return."},
             "offset": {"type": "integer", "default": 0, "minimum": 0, "maximum": 1000,
                        "description": "Skip this many; use the value given in more.next."}}},
         filter_uniques, ({"build": "chayula poison build", "new_in_1_0": True}, {"mechanics": ["minion"], "slot": "helmet", "max_level": 60},
                          {"text": "culling strike"})),
]
