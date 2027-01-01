#!/usr/bin/env python3
"""Build data/pob-facts/ from the pinned Path of Building: what its own files say that no other table holds. No tool reads those files a second time.

  python tools/get.py pob_facts        build it, or bring it to the pin

tree.jsonl       every place on the passive tree as PoB has it: group, orbit, links, options, lines
tree-parts.jsonl the rest of that file, a row a part: groups, classes, constants, jewel sockets, pictures
gems.jsonl       every gem PoB knows: its ids, tier, family, and the skills it gives in order
skills.jsonl     every skill behind a gem: levels, attack damage by level, how many forms it has, the stats of a support
counted.jsonl    every skill stat PoB counts, with the conditions it asks for
bases.jsonl      sockets of a base, damage of a weapon by type, what a flask gives back
uniques.jsonl    uniques that take jewels, and how many; unique jewels that are limited, to how many, and the kind that shares the limit
spectres.jsonl   PoB's id of every monster a Spectre or a companion can be

`rows()` gives a file's rows from the database, and builds them first in a copy that has none for its pin. Stdlib only.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import db  # noqa: E402
import lua_table  # noqa: E402
import pob_sync  # noqa: E402

NAME = "pob-facts"
STAT = r'"([a-z0-9_+%\-]+)"'
TYPES = ("Physical", "Fire", "Cold", "Lightning", "Chaos")


def _texts(folder: Path) -> list[str]:
    return [f.read_text(encoding="utf-8") for f in sorted(folder.glob("*.lua"))]


def number(text: str) -> float | int:
    return float(text) if "." in text else int(text)


# ---------------------------------------------------------------- reading PoB's files
def gems(text: str) -> list[dict]:
    out = []
    for key, body in re.findall(r'^\t\["(Metadata/[^"]+)"\] = \{(.*?)^\t\},', text, re.S | re.M):
        one = lambda pattern: (re.search(pattern, body) or [None, None])[1]  # noqa: E731, B023
        out.append({"id": key, "name": one(r'\bname = "([^"]*)"'), "game_ids": re.findall(r'gameId = "([^"]*)"', body), "support": "support = true" in body,
                    "tier": int(one(r"\bTier = (\d+)") or 0), "family": one(r'gemFamily = "([^"]*)"'),
                    "skills": re.findall(r'\b(?:grantedEffectId|additionalGrantedEffectId\d+) = "([^"]+)"', body)})
    if len(out) != text.count('\n\t["Metadata/'):
        raise SystemExit("not every gem could be read: Path of Building's Gems.lua changed")
    known: dict[str, dict] = {}   # PoB has some gems more than once, for the ids they had: the last one counts, under every id
    for g in out:
        known[g["id"]] = g | {"game_ids": list(dict.fromkeys([*known.get(g["id"], g)["game_ids"], *g["game_ids"]]))}
    return list(known.values())


def skills(text: str, kind: str) -> list[dict]:
    """kind: the start of the file's name, such as act (skills you use), sup (supports), other, minion, spectre."""
    out = []
    for part in text.split('\nskills["')[1:]:
        key, _, rest = part.partition('"] = {')
        body = rest.partition("\n}")[0]
        head, _, sets = body.partition("\n\tstatSets = {")
        slow = re.search(r'"movement_speed_\+%_final_while_performing_action", (-?\d+)', body)
        levels = []
        for n, row in re.findall(r"^\t\t\[(\d+)\] = \{(.*)", head.partition("\n\tlevels = {")[2], re.M):
            needs, damage = re.search(r"levelRequirement = (\d+)", row), re.search(r"baseMultiplier = ([\d.]+)", row)
            levels.append({"level": int(n), "needs": int(needs[1]) if needs else None, "damage": number(damage[1]) if damage else None})
        stats = {x for x, v in re.findall(rf"^\t+\{{ {STAT}, (-?[\d.]+)", body, re.M) if float(v)} | set(re.findall(rf"^\t{{4,}}{STAT},$", body, re.M))
        out.append({"id": key, "name": (re.search(r'\n\tname = "([^"]*)"', body) or [None, None])[1], "kind": kind, "attack": "SkillType.Attack]" in body,
                    "forms": len(re.findall(r"^\t\t\[\d+\] = \{$", sets, re.M)), "slows": int(slow[1]) if slow else None, "levels": levels,
                    "stats": sorted(stats - set(re.findall(rf"\[{STAT}\] = \{{", body))) if kind == "sup" else []})
    return out


def counted(text: str) -> list[dict]:
    known = {m[1]: re.findall(r'type = "Condition", var = "(\w+)"', m[2]) for m in re.finditer(rf"^\s*\[{STAT}\] = \{{(.*?)^\s*\}}", text, re.M | re.S)}
    known |= {x: [] for x in re.findall(rf"^\s*\[{STAT}\]", text, re.M) if x not in known}
    return [{"stat": s, "conditions": list(dict.fromkeys(c))} for s, c in sorted(known.items())]


def bases(text: str) -> list[dict]:
    out = []
    for part in text.split('itemBases["')[1:]:
        key, _, body = part.partition('"]')
        sockets, weapon, flask = re.search(r"socketLimit = (\d+)", body), re.search(r"\bweapon = \{(.*?)\}", body), re.search(r"\bflask = \{(.*?)\}", body)
        row = {"id": key, "name": re.search(r'name = "([^"]+)"', body)[1], "sockets": int(sockets[1]) if sockets else None, "attacks_per_second": None, "hits": [], "flask": None}
        if weapon:
            v = {k: number(x) for k, x in re.findall(r"(\w+) = ([\d.]+)", weapon[1])}
            row |= {"attacks_per_second": v.get("AttackRateBase"), "hits": [{"type": k, "low": v[k + "Min"], "high": v[k + "Max"]} for k in TYPES if v.get(k + "Max")]}
        if flask and (kind := re.search(r"\b(mana|life) = (\d+)", flask[1])):
            v = {k: number(x) for k, x in re.findall(r"(\w+) = ([\d.]+)", flask[1])}
            row["flask"] = {"gives": kind[1], "amount": int(kind[2]), "seconds": v["duration"], "charges_used": v["chargesUsed"], "charges": v["chargesMax"]}
        if (sockets or row["hits"] or row["flask"]) and not key.endswith("Dev"):
            out.append(row)
    return out


def jewel_uniques(folder: Path) -> list[dict]:
    out = {}
    for f in sorted(folder.rglob("*.lua")):
        whole = f.read_text(encoding="utf-8")
        made = ["\n".join(re.findall(r'^\s*"(.*)",?$', x, re.M)) for x in re.findall(r"= \{\n(.*?)\n\s*\}", whole, re.S)]    # the ones PoB puts together by code, such as Megalomaniac
        for text in (*re.findall(r"\[\[(.*?)\]\]", whole, re.S), *made):
            sockets, most = re.search(r"^Sockets:(.*\bJ\b.*)$", text, re.M), re.search(r"^Limited to: (\d+) ?(\w*)\s*$", text, re.M)
            if sockets or most:
                out[text.strip().splitlines()[0].strip()] = {"jewels": sockets[1].count("J") if sockets else 0, "most": int(most[1]) if most else None, "most_of": most[2] or None if most else None}
    return [{"name": n, **r} for n, r in out.items()]


def tree(text: str) -> tuple[list[dict], list[dict]]:
    whole = lua_table.loads(text)
    return ([{"node": i, "place": n} for i, n in whole["nodes"].items()], [{"part": k, "key": str(i), "value": v} for k, part in whole.items() if k != "nodes"
                                                                             for i, v in (part.items() if isinstance(part, dict) else [("", part)])])


def once(rows_: list[dict], key: str) -> list[dict]:
    """The rows without repeats. PoB has a few twice, and its later one replaces the earlier."""
    return list({r[key]: r for r in rows_}.values())


def read(pob: Path) -> dict[str, list[dict]]:
    """Every file of the dataset -> its rows."""
    data = pob / "src" / "Data"
    places, parts = tree((pob / "src" / "TreeData" / "1_0" / "tree.lua").read_text(encoding="utf-8"))
    return {
        "tree.jsonl": places, "tree-parts.jsonl": parts, "gems.jsonl": gems((data / "Gems.lua").read_text(encoding="utf-8")),
        "skills.jsonl": once([r for f in sorted((data / "Skills").glob("*.lua")) for r in skills(f.read_text(encoding="utf-8"), f.stem.partition("_")[0])], "id"),
        "counted.jsonl": counted((data / "SkillStatMap.lua").read_text(encoding="utf-8")),
        "bases.jsonl": once([r for text in _texts(data / "Bases") for r in bases(text)], "id"), "uniques.jsonl": jewel_uniques(data / "Uniques"),
        "spectres.jsonl": once([{"id": i, "name": n} for i, n in re.findall(r'^minions\["([^"]+)"\] = \{\n\tname = "([^"]+)"', (data / "Spectres.lua").read_text(encoding="utf-8"), re.M)], "id"),
    }


def build() -> None:
    found = read(pob_sync.folder())
    if empty := [f for f, rows_ in found.items() if not rows_]:
        raise SystemExit(f"nothing could be read for {', '.join(empty)}: Path of Building's files changed")
    out = datasets.DATA / NAME
    out.mkdir(parents=True, exist_ok=True)
    for f, rows_ in found.items():
        part = out / f"{f}.{os.getpid()}.part"
        part.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows_), encoding="utf-8", newline="\n")
        os.replace(part, out / f)
    datasets.stamp(NAME, [datasets.pin("pob-poe2")])
    print(", ".join(f"{len(rows_)} {f.removesuffix('.jsonl')}" for f, rows_ in found.items()))


# ---------------------------------------------------------------- serving them
@lru_cache(None)
def ready() -> bool:
    """Whether the rows are here for the pinned version; built now if Path of Building's files are. Not here and not to be had: False."""
    out = datasets.DATA / NAME
    here = (out / "tree.jsonl").exists()
    if here and datasets.pin("pob-poe2") in datasets.read(out).get("built_from", []) and not datasets.other_code(out):
        return True
    if not (pob_sync.folder() / "src" / "Data" / "Gems.lua").exists():
        return here
    with contextlib.redirect_stdout(sys.stderr):
        build()
    db.forget()
    return True


@lru_cache(None)
def rows(file: str) -> list[dict]:
    """The rows of one of the files above, by its name without .jsonl. [] in a copy without Path of Building's data."""
    return db.rows(datasets.DATA / NAME / f"{file}.jsonl") if ready() else []


def tree_file() -> dict:
    """Path of Building's tree file as it is: nodes, groups, orbits, classes and the rest. {} without it."""
    places = rows("tree")
    if not places:
        return {}
    out: dict = {"nodes": {r["node"]: numbered(r["place"]) for r in places}}
    for r in rows("tree-parts"):
        if r["key"]:
            out.setdefault(r["part"], {})[numbered_key(r["key"])] = numbered(r["value"])
        else:
            out[r["part"]] = r["value"]
    return out


def numbered_key(k: str) -> int | str:
    return int(k) if k.isdigit() else k


def numbered(x):
    """JSON has no numbers as keys, and Lua's lists are tables with numbers as keys."""
    return {numbered_key(k): numbered(v) for k, v in x.items()} if isinstance(x, dict) else x


def spelt(name: str) -> str:
    """A name as PoB writes it, without accents: Mjolner."""
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()


@lru_cache(None)
def gem_names() -> dict[str, str]:
    """What a build file can call a gem (both spellings PoB keeps) -> the gem's name."""
    out = {r["id"]: r["name"] for r in rows("gems")}
    return {i: r["name"] for r in reversed(rows("gems")) for i in r["game_ids"]} | out


@lru_cache(None)
def skill(name: str, kind: str = "") -> dict | None:
    """The first skill of this name, as PoB lists them. kind: only of that one, such as act."""
    found = next((r for r in rows("skills") if r["name"] == name and (not kind or r["kind"] == kind)), None)
    if found and len(found["levels"]) >= 20 and not any(r["needs"] for r in found["levels"]):    # a crossbow's bolts: PoB has the levels of their gem at 0
        return {**found, "levels": [{**r, "needs": usual_levels().get(r["level"], r["needs"])} for r in found["levels"]]}
    return found


@lru_cache(None)
def usual_levels() -> dict[int, int]:
    """{gem level: the character level it takes}, the same for every skill gem that PoB has it for."""
    known = Counter(tuple((r["level"], r["needs"]) for r in s["levels"]) for s in rows("skills") if len(s["levels"]) >= 20 and s["levels"][19]["needs"])
    return dict(known.most_common(1)[0][0])


@lru_cache(None)
def forms() -> dict[str, int]:
    """{skill id: how many stat sets PoB has for it}."""
    return {r["id"]: r["forms"] for r in rows("skills")}


@lru_cache(None)
def flasks() -> dict[str, dict]:
    """{base: what it gives back: gives (mana or life), amount, seconds, charges_used, charges}."""
    return {r["name"]: r["flask"] for r in rows("bases") if r["flask"]}


def flask_in(text: str, gives: str) -> tuple[str, dict] | None:
    """(base, what it gives back) of the mana or life flask this item is."""
    return next(((n, f) for n, f in flasks().items() if f["gives"] == gives and n in text), None)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        build()
