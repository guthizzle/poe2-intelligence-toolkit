#!/usr/bin/env python3
"""Build data/conditions/: every state the game's lines wait for (Surrounded, Blinded, Ignited, Low Life ...), what brings it about and what it switches on.

  python tools/get.py conditions        build it, or bring it to the pin

Path of Building's own reader takes every line of uniques, passives, modifiers and runes and every gem stat apart (tools/pob/conditions.lua), so nothing is
listed by hand. A line that PoB can't read is sorted by its words instead and marked pob = 0: PoB's numbers leave it out. What brings a state about:
  makes      it is so                         "You are Blind", "Enemies in your Presence are Blinded", "Ignites you cause are reflected back to you"
  eases      it takes less                    "Require 4 fewer enemies to be Surrounded"
  turns      its effect is another one        "The Effect of Blind on you is reversed"
  prevents   it can't be so                   "Cannot be Ignited"
Read it with `python tools/packages.py list` or the tables `condition`, `condition_enabler` and `condition_payoff`. Needs the PoB engine (pob_headless.py setup).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import db  # noqa: E402
import pob_headless  # noqa: E402

FILE = "conditions/conditions.jsonl"
LUA = Path(__file__).resolve().parent / "pob" / "conditions.lua"
RANGE = re.compile(r"\((-?[\d.]+)[—–-](-?[\d.]+)\)")
APART = re.compile(r"(?<=[A-Za-z%\d]) (?=\(?[+-]?\(?\d[\d.—–-]*\)?%? (?:increased|reduced|more|less|chance|of (?:maximum|Damage|Spell)|to )|\+\(?\d|Regenerate |Adds |Gain |Leech )")   # the lines of a unique's copy run together
# States PoB has no yes-or-no setting for, or that only say which skill or weapon is meant: no package can switch them on.
OPEN = {"player:Stationary", "player:EnemyInPresence", "enemy:Marked", "enemy:HasExposure", "player:AffectedByArcaneSurge"}
SAID = {"Surrounded": "surrounded", "LowLife": "low life", "FullLife": "full life", "LowMana": "low mana", "FullMana": "full mana", "LowEnergyShield": "low energy shield",
        "FullEnergyShield": "full energy shield", "Leeching": "leeching"}
DOES = ("makes", "eases", "turns", "prevents")


def words(name: str) -> str:
    """CamelCase as the game would say it: LowLife is "low life"."""
    return re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", name).lower()


def stem(name: str) -> str | None:
    """What a line about this state has in it: "ignit" for Ignited. None for what is no state of its own, such as "killed recently"."""
    if name in SAID:
        return SAID[name]
    said = words(name)
    if " " in said or not said.endswith("ed") and said not in ("frozen", "sprinting", "stationary", "moving"):
        return None
    return {"frozen": "fr(?:ee|o)z", "stunned": "stun", "crushed": "crush"}.get(said, re.escape(said.removesuffix("ed").removesuffix("ing")))


def brings(line: str, who: str, root: str) -> str | None:
    """What a line does to a state by its words alone, or None when it does nothing to it. A line that waits for the state isn't asked."""
    x, verb, are = line.lower(), rf"\b{root}(?:e?s?)\b", rf"\b(?:on )?{root}(?:\w*ed|en|e|)\b"       # it blinds, they are blinded
    if not re.search(rf"\b{root}", x):
        return None
    theirs = re.search(r"\b(enem|target|monster|minions)", x)
    if re.search(rf"\bcannot be (\w+ or )?{root}|\bimmun\w* to (\w+ and )?{root}|unaffected by {root}", x):
        return "prevents" if who == "player" and not theirs else None
    if re.search(rf"\b{root}\w*[^.]*\bon you is reversed", x):
        return "turns" if who == "player" else None
    if re.search(rf"fewer enemies to be {root}|\b{root} area of effect", x):
        return "eases"
    if re.search(rf"explodes? an? |\b(cannot|can't|not|doesn't) (otherwise |cause |be |inflict |{root})|consum|\bless\b|\b(hits|enem\w*|targets?) (that|who) (are |have |is )?(on )?{root}|^your {root}|^{root}\w* hits\b|double the number|aggravates|more magnitude|as though dealing more|base chance to|\bcan only\b|which are {root}|on targets {root}|{root}\w* target enemies|{root}\w* deals?\b|{root}e? towards|more chance to|more \w+ duration|do not expire|inflict {root}\w* on enem\w* .*instead", x):
        return None
    on_you = rf"\b{root}\w*[^.]*\b(reflected (back )?to you|also applied to you)|\binflicts? {root}\w* on (you|yourself)|{verb} (you|yourself)\b(?! (inflict|cause|have|create|deal))"
    waits = rf"\b(when|if|while|whenever|on(?! {root})|per|each|against|chance on)\b[^.]*\b{root}"
    if who == "player":
        you_are = re.search(rf"\byou (are|count as)( being)? {are}", x) and not theirs and not re.search(waits, x)
        return "makes" if re.search(on_you, x) or you_are else None
    if re.search(on_you, x) or re.search(rf"\byou (are|count as) {are}|{root}\w* slows?\b", x) or re.search(waits, x) or re.search(r"contribut|treat |spread|\bincreased\b|\breduced\b", x) and not re.search(rf"\bare {are}", x):
        return None
    return "makes" if re.search(rf"\b(are|become|count as)( also| being)? {are}|{verb} (?!ground|you)(\w+ ){{0,3}}(enem|target|monster)|\binflicts? {root}|\balways {verb}|chance to {verb}|^{verb}$", x) else None


def waits_for(line: str, who: str, root: str) -> bool:
    """Whether a line PoB can't read has this state for a condition, by its words."""
    x, are = line.lower(), rf"(?:on )?{root}(?:\w*ed|en|)\b"
    if who == "enemy":
        return bool(re.search(rf"\b{are} (and (\w+ ){{1,3}})?(enem|target)|\b(enem|target)\w* (that |who |which )?(is|are) {are}|(is|are) [^.]*{are} (enem|target)", x))
    return bool(re.search(rf"\b(while|when|if) (you are |you're |you become |they are )?{are}(?! (\w+ )?(enem|target))", x))


def pieces(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"\n| / ", text) if x.strip()]


def high(line: str) -> str:
    """The line at the end of its range, as PoB reads one number and no range."""
    return RANGE.sub(lambda m: m[2], line)


def lines() -> list[dict]:
    """Every line of what a character can wear, socket or take: {"of": the column its key goes in, "key", "line"}."""
    con, out = db.game(), []
    for key, text in con.execute("select l.unique_id, l.text from unique_line l join unique_item u on u.id = l.unique_id where u.slot not in ('tablet', 'relic') order by 1, l.n"):
        out += [{"of": "unique_id", "key": key, "line": x} for x in pieces(text)]
    for key, text in con.execute("select min(n.node), l.text from passive_line l join passive_node n on n.passive_id = l.passive_id group by l.passive_id, l.n "
                                 "union select t.node, l.text from passive_line l join passive p on p.id = l.passive_id join tree_node t on t.name = p.name and t.ascendancy = p.ascendancy "
                                 "where p.ascendancy is not null order by 1"):
        choice = re.match(r"(?:Option|Choice) \**[^:]*?\**: (.*)", text)
        out += [{"of": "node", "key": key, "line": x} for x in (choice[1].split("; ") if choice else pieces(text))]
    for key, text in con.execute("select id, text from modifier where obtainable != 'no' and domain != 'area' and id not like 'Map%' order by id"):
        out += [{"of": "modifier_id", "key": key, "line": x} for x in pieces(text)]
    for key, *told in con.execute("select name, grants, bonded from socketable where obtainable != 'no' order by name"):
        out += [{"of": "item", "key": key, "line": x} for text in told for x in pieces(text or "")]
    return list({(r["of"], r["key"], r["line"]): r for r in out}.values())


def ask(texts: list[str]) -> dict:
    """What PoB makes of these lines, with its settings and gems."""
    home = pob_headless.POB
    env = {**os.environ, "LUA_PATH": ";".join([f"{pob_headless.SHIM}/?.lua", f"{home}/runtime/lua/?.lua", f"{home}/runtime/lua/?/init.lua", "./?.lua"])}
    r = subprocess.run([str(pob_headless.LUAJIT), str(LUA)], cwd=home / "src", env=env, input=json.dumps({"lines": texts}) + "\n", capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    told = next((x[3:] for x in r.stdout.splitlines() if x.startswith("@@ ")), None)
    if told is None:
        raise SystemExit(f"Path of Building gave no answer: {(r.stderr or r.stdout).strip()[-600:]}")
    return json.loads(told)


def sort(found: list[dict], read: dict[str, dict | None], options: list[dict], gems: list[dict], keywords: dict[str, str]) -> list[dict]:
    """One row per state, with what brings it about and what waits for it."""
    states: dict[str, dict] = {}
    for o in options:
        for s in o["sets"]:
            who, _, name = s.partition(":")
            fits = name.lower() in o["var"].lower(), -len(o["sets"])      # the setting named after it, not a skill's that sets it as well
            if who == "minion" or s in states and states[s]["fits"] >= fits:
                continue
            states[s] = {"setting": o["var"], "label": o["label"].rstrip("?: "), "rule": re.sub(r"\s*\n\s*", " / ", o["tip"].strip()), "fits": fits}
    for s in OPEN:
        states.setdefault(s, {"setting": None, "label": words(s.partition(":")[2]), "rule": ""})
    for s, x in states.items():
        who, _, name = s.partition(":")
        x |= {"id": ("enemy-" if who == "enemy" else "") + words(name).replace(" ", "-"), "name": words(name).capitalize(), "who": who, "root": stem(name), "enablers": {}, "payoffs": {}}
        said = words(name)
        term = next((t for t in (f"{said} skills", said, said.removesuffix("ed"), said.removesuffix("ned"), said.removesuffix("d"), said.removesuffix("ing")) if t in keywords), None)
        x["keyword"] = keywords[term] if term else None
        x["rule"] = None if term else x["rule"] or None      # the glossary's words stand in `keyword`

    def note(state: str, side: str, r: dict, line: str, told: bool, does: str = "", amount=None) -> None:
        if state in states:
            row = {r["of"]: r["key"], "line": line, "pob": int(told)} | ({"does": does, "amount": amount} if side == "enablers" else {})
            states[state][side].setdefault((r["of"], r["key"], line), row)

    any_root = re.compile(r"\b(?:" + "|".join(sorted({x["root"] for x in states.values() if x["root"]})) + ")", re.I)     # most lines name no state, and asking for each costs time
    for r in found:
        whole = read.get(high(r["line"]))
        for line in [r["line"]] if whole or r["of"] != "unique_id" else APART.split(r["line"]):
            row = whole or read.get(high(line))
            waits = {*(row["needs"] if row else ()), *(row["not"] if row else ())}
            for s in row["needs"] if row else ():
                note(s, "payoffs", r, line, True)
            for s in row["makes"] if row else ():
                if s.startswith("enemy:") and re.match(r"you (are|count as)\b", line, re.I):
                    continue      # PoB keeps this state of yours under the enemy's name as well
                note(s, "enablers", r, line, True, "makes")
            named = {m.lower() for m in any_root.findall(line)}
            for s, x in states.items() if named else ():
                if s in waits or not x["root"] or row and s in row["makes"]:
                    continue
                amount = float(m[1]) if (m := re.search(r"(\d+(?:\.\d+)?)", high(line))) else None
                if does := brings(line, x["who"], x["root"]):
                    note(s, "enablers", r, line, row is not None, does, amount if does == "eases" else None)
                elif not row and waits_for(line, x["who"], x["root"]):
                    note(s, "payoffs", r, line, False)
    for g in gems:
        r = {"of": "gem_id", "key": g["gem"]}
        for s in g["needs"]:
            note(s, "payoffs", r, g["line"], True)
        for s in g["makes"] if g["stat"] != "skill_triggered_manually_by_other_skill" else ():
            note(s, "enablers", r, g["line"], True, "makes")

    def told(x: dict, side: str) -> list[dict]:
        """The rows with an id of their own: state/thing/which of its lines, the same after every rebuild."""
        n: dict = {}
        return [{"id": f"{x['id']}/{key}/{n[key]}", **row} for (_, key, _), row in x[side].items() if n.update({key: n.get(key, 0) + 1}) is None]

    return [{**{k: x[k] for k in ("id", "name", "who", "rule", "setting", "label", "keyword")}, "enablers": told(x, "enablers"), "payoffs": told(x, "payoffs")}
            for _, x in sorted(states.items(), key=lambda p: p[1]["id"]) if x["enablers"] or x["payoffs"]]


def rows() -> list[dict]:
    con, found = db.game(), lines()
    texts = sorted({high(x) for r in found for x in (r["line"], *APART.split(r["line"]))})
    told = ask(texts)
    read = {t: x or None for t, x in zip(texts, told["lines"])}
    ids = {name.lower(): i for i, name in con.execute("select id, name from gem")}
    gems = [{**g, "gem": ids[g["gem"].lower()], "line": g["stat"].replace("_", " ").strip() + (f" ({g['value']:g})" if isinstance(g.get("value"), (int, float)) else "")}
            for g in told["gems"] if g["gem"].lower() in ids]
    gems.sort(key=lambda g: (g["gem"], g["line"]))      # PoB gives them in another order every time, and the ids count them
    # what a gem says about a state in words PoB's stats don't show
    for i, text in con.execute("select distinct gem_id, text from gem_line order by gem_id, n"):
        found.append({"of": "gem_id", "key": i, "line": text})
    # the family says it, no line does: Path of Building counts the enemy as Cursed or Marked once such a skill is there
    for i, tag in con.execute("select g.id, l.label from gem g join gem_label l on l.gem_id = g.id and l.kind = 'tag' where l.label in ('Curse', 'Mark') and g.kind != 'support' and g.obtainable != 'no' order by 1"):
        found.append({"of": "gem_id", "key": i, "line": f"{tag}s enemies"})
    keywords = {t.lower(): i for i, t in con.execute("select id, term from keyword order by id desc")}
    return sort(found, read, told["options"], gems, keywords)


def build() -> None:
    if not pob_headless.LUAJIT.exists() or not (pob_headless.POB / "src" / "HeadlessWrapper.lua").exists():
        pob_headless.setup()
    out = datasets.DATA / FILE
    found = rows()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in found), encoding="utf-8", newline="\n")
    datasets.stamp("conditions", [datasets.pin("pob-poe2")])
