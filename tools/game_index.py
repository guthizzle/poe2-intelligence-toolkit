"""The game's own things as the search shows them: every unique, affinity, keyword, passive, base and rune as one record with a ref, from the tables.

`game_records()` gives them all, `facts("data/...")` the rows of one data file. tools/find.py searches them; tools/sources.py looks up which refs a reason names.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import obtainable  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UNIQUES = "data/uniques/uniques.jsonl"
UNEVALUATED = "UNEVALUATED: no published stats"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’`]", "", text.lower())).strip("-")


def meta(kind: str, fm: dict[str, str]) -> dict[str, str | None]:
    """What a reader must know before trusting a record, as separate fields. None means the file doesn't say."""
    reviewed = None
    if kind == "library":
        reviewed = "unreviewed" if fm.get("reviewed", "pending") == "pending" else "reviewed"
    elif kind in ("sorted", "raw"):
        reviewed = "not reviewed, verify only"
    return {"kind": kind, "confidence": fm.get("confidence") or None, "reviewed": reviewed, "status": fm.get("status") or None,
            "game_version": fm.get("game_version") or None, "known_by": fm.get("known_by") or None}


def facts(rel: str) -> list[dict]:
    """The rows of a data file from its table; none when this copy lacks it (missing_data names those)."""
    return db.rows(ROOT / rel) if (ROOT / rel).exists() else []


def unique_text(u: dict) -> str:
    # Lines the game offers as either/or are kept as lists.
    mods = [" / ".join(m) if isinstance(m, list) else m for key in ("implicit", "explicit", "cultivated_mods", "utility_lines", "hidden_lines")
            for m in u.get(key) or []]
    head = [f"{u['base_type']} ({u['item_class']}), {u['requirements']}" if u["base_type"] else "stats not published"]
    if u["grants_skills"]:
        head.append("Grants skill: " + ", ".join(u["grants_skills"]))
    if u.get("second_names"):
        head.append("Also called: " + ", ".join(u["second_names"]))
    if u.get("some_copies"):
        mods.append("Only some copies have: " + "; ".join(u["some_copies"]))
    return "\n".join(head + mods + [f"1.0 change vs 0.5: {u['change_0_5_to_1_0'] or 'unknown'}"])


def passive_text(r: dict) -> str:
    more = [f"Anoint: {', '.join(r['anoint'])}"] if r.get("anoint") else []
    return "\n".join([*r["stats"], *more, *([f"Only once you have: {r['needs']}"] if r.get("needs") else [])])


def game_records():
    """(kind, ref, title, head, text, file, line, meta) of each."""
    rel, fm = UNIQUES, {"game_version": db.version("uniques")}
    for n, u in enumerate(facts(rel), 1):
        yield ("unique", f"unique/{slug(u['name'])}", u["name"], u["slot"], unique_text(u), rel, n,
               meta("unique", fm | {"status": UNEVALUATED if u["stats"] == "not-published" else ""}))
    rel, fm = "data/affinities/affinities.jsonl", {"game_version": db.version("affinities")}
    for n, a in enumerate(facts(rel), 1):
        need = f"Each equipped item with a modifier tagged {a['tag']} adds the next bonus:"
        yield ("affinity", f"affinity/{a['id']}", a["name"], a["tag"], "\n".join([need, *(f"{i}. {b}" for i, b in enumerate(a["bonuses"], 1))]), rel, n, meta("affinity", fm))
    rel = "data/keywords/keywords.jsonl"
    for n, k in enumerate(facts(rel), 1):  # the source page states no version; some rows are checked against the client's own table
        yield ("keyword", k["id"], k["term"], "", k["text"], rel, n,
               meta("keyword", {"game_version": db.version("keywords"), "status": "game data" if k.get("client") else "game data, version likely"}))
    fm = {"game_version": db.version("passives-1_0")}
    rel, seen = "data/passives-1_0/passives.jsonl", {}
    for n, r in enumerate(facts(rel), 1):
        if r["kind"] not in ("keystone", "notable", "jewel socket"):   # hundreds of small ones share a few names: --node has them
            continue
        key = slug(r["name"])
        seen[key] = seen.get(key, 0) + 1
        yield ("passive", f"passive/{key}" + (f"-{seen[key]}" if seen[key] > 1 else ""), r["name"], r["kind"], passive_text(r), rel, n, meta("passive", fm))
    fm = {"game_version": db.version("item-bases")}
    rel = "data/item-bases/bases.jsonl"
    for n, b in enumerate(facts(rel), 1):
        if b["release_state"] != "released" and not b.get("made_from") or b["name"].startswith("["):
            continue
        implicits = [i["text"] for i in b.get("implicits") or []]
        never = obtainable.never_rare().get(b["name"])
        text = "\n".join([f"{b['class_name']}, " + (f"no rare can have it: {never}" if never else f"drops from level {b['drop_level']}"), *implicits])
        yield ("base", f"base/{b['id'].rsplit('/', 1)[-1]}", b["name"], b["class_name"], text, rel, n, meta("base", fm))
    rel, runes = "data/item-mods/socketables.md", {}
    fm = {"game_version": db.version("item-mods")}
    for n, name, sort, target, grants, bonded in db.game().execute("select rowid + 6, name, type, target, grants, bonded from socketable order by rowid") if (ROOT / rel).exists() else ():
        runes.setdefault(name, (n, sort, []))[2].append(f"{target}: {grants}" + (f" (bonded: {bonded})" if bonded else ""))   # n: its line on the page
    for name, (n, sort, lines) in runes.items():
        yield ("rune", f"rune/{slug(name)}", name, sort, "\n".join(lines), rel, n, meta("rune", fm))
