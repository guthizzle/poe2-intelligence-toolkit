#!/usr/bin/env python3
"""Where a build's numbers come from, what each worn item adds, and several builds side by side, all as PoB calculates it.

  python tools/build_numbers.py why <build> "life" [--loadout "<name>"] [--skill "<skill>"]
        every source of a number, and whether they add up to PoB's own total. "full dps" lists the skills in it.
        A word that fits many numbers lists them: name one, such as "Life: Total Increased"
  python tools/build_numbers.py slots <build> [--loadout "<name>"]
        the build without each worn item in turn: what that item adds now. An empty slot, not another item, is the comparison
  python tools/build_numbers.py compare "<build>::<loadout>" "<build>::<loadout>" ... | <build> --all
        the numbers of all of them in one table, then every PoB setting, skill, item and passive in which they differ
  python tools/build_numbers.py trees "<build>::<loadout>" "<build>::<loadout>"
        two trees by cluster: which passives only one has, what each such cluster is worth in its own tree, and the settings that differ
  python tools/build_numbers.py table <build> ["<build>::<loadout>" ...] [--only "lvl 14,lvl 28"] [--skills "Radiance,Fireball" | all]
        [--with "enemyFireResist=40; conditionEnemyShocked=true"] [--show "press = hit_dps/speed + 0.85*ignite_dps*ignite_s" "mana_cost"]
        numbers you choose, a row for every loadout, skill and set of settings: instead of a script that opens each and prints.
        --show takes formulas (tools/formula.py names the numbers), --with one more set of settings each time it is given.
        "<skill>" in --skills is looked at as PoB's skill box does: hit_dps, speed and ignite are then its own.

<build> is a build file, a share code, or a text file with one. Nothing is written to it. The numbers are PoB's: known errors are in
python tools/ledger.py corrections. What an item adds isn't its value: resistances or attributes it gives may be needed.
"""
from __future__ import annotations

import argparse
import math
import os
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import share_code  # noqa: E402
from build_settings import plain  # noqa: E402
from formula import BadFormula, Formula, NoSkill  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

ROWS = (("dps", "Full DPS"), ("hit_dps", "main skill hit DPS"), ("dot_dps", "main skill DPS over time"), ("ehp", "effective life"),
        ("life", "life"), ("es", "energy shield"), ("mana", "mana"), ("armour", "armour"), ("evasion", "evasion"), ("fire_res", "fire res %"),
        ("cold_res", "cold res %"), ("lightning_res", "lightning res %"), ("chaos_res", "chaos res %"), ("rarity", "item rarity %"),
        ("move", "movement speed x"), ("speed", "uses a second"), ("crit", "crit chance %"), ("mana_cost_ps", "mana cost a second"),
        ("spirit_unreserved", "Spirit left"))
RESISTANCES = ("fire_res", "cold_res", "lightning_res")
NEEDS = (("str", "req_str", "Strength"), ("dex", "req_dex", "Dexterity"), ("int", "req_int", "Intelligence"))


class Unclear(Exception):
    """The number or loadout asked for isn't one, or isn't one only."""


# --- why ----------------------------------------------------------------------------
def rows_of(found: dict) -> list[dict]:
    return [r for part in found["parts"] for r in part.get("rows", []) if "kind" in r]


def adds_up(found: dict) -> list[tuple[str, float, float]]:
    """(what, sum of the sources listed, PoB's own total) for each modifier behind a number."""
    listed = defaultdict(list)
    for r in rows_of(found):
        if r.get("value") is not None:
            listed[r["stat"], r["kind"]].append(r["value"])
    out = []
    for t in found["totals"]:
        got = listed[t["stat"], t["kind"]]
        total = math.prod(1 + v / 100 for v in got) if t["kind"] == "MORE" else sum(got)
        if got or total != t["total"]:
            out.append((f"{t['stat']} {t['kind']}", total, t["total"]))
    return out


def wrong(sums: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    return [s for s in sums if abs(s[1] - s[2]) > max(0.011, abs(s[2]) / 1000)]


def choose(names: list[str], asked: str) -> list[str]:
    """The numbers meant: that name, or the few whose name holds every word."""
    exact = [n for n in dict.fromkeys(names) if plain(n) == plain(asked)]
    if exact:
        return exact
    whole = [n for n in dict.fromkeys(names) if plain(n.split(":")[0]) == plain(asked)]
    core = [n for n in whole if n.split(": ", 1)[1].split(" ")[0] == "Total"]  # "life" means the total and what makes it
    if core:
        return core
    words = plain(asked).split()
    hits = whole or [n for n in dict.fromkeys(names) if all(w in plain(n).split() for w in words)]
    if not hits:
        raise Unclear(f"PoB explains no number called {asked!r} for this skill. Sections: {', '.join(sorted({n.split(':')[0] for n in names}))}")
    if len(hits) > 5:
        raise Unclear(f"{asked!r} fits {len(hits)} numbers; name one: {'; '.join(hits)}")
    return hits


def show_why(found: dict) -> None:
    print(f"\n{found['name']} = {found['shown']}")
    for part in found["parts"]:
        for line in part.get("lines", []):
            print(f"  {line}")
        if part.get("label"):
            print(f"  {part['label']}:")
        for r in part.get("rows", []):
            if "kind" not in r:
                print("  " + "; ".join(f"{k} {v}" for k, v in r.items()))
                continue
            where = " ".join(str(x) for x in (r.get("Source"), r.get("Source Name"), f"({r['slot']})" if r.get("slot") else "", f"node {r['node']}" if r.get("node") else "") if x)
            value = r.get("Value", "")
            if r.get("value") is not None:
                value = {"BASE": f"{r['value']:+.5g}", "INC": f"{r['value']:+.5g}% increased", "MORE": f"{r['value']:+.5g}% more"}.get(r["kind"], value)
            print(f"  {value:>18}  {where}" + (f"  [{r['stat']}]" if r.get("Stat") else "") + (f"  only: {r['Notes']}" if r.get("Notes") else ""))
    sums = adds_up(found)
    for what, mine, theirs in wrong(sums):
        print(f"  DOESN'T ADD UP: {what}: the sources give {mine:.5g}, PoB uses {theirs:.5g}")
    if sums and not wrong(sums):
        print("  the sources add up to PoB's total: " + ", ".join(f"{what} {'x' if what.endswith('MORE') else ''}{theirs:.5g}" for what, _, theirs in sums))
    elif not found["parts"]:
        print("  PoB lists no sources for this one")


def show_full(total: float, skills: list[dict]) -> None:
    print(f"\nFull DPS = {total:,.0f}")
    if not skills:
        print("  no skill is ticked for Full DPS, so other tools show the main skill's own damage")
        return
    for s in sorted(skills, key=lambda s: -s["dps"] * (s.get("count") or 1)):
        n = s.get("count") or 1
        whole = s["dps"] * n
        notes = [f"{n} x {s['dps']:,.0f}" if n != 1 else "", s.get("part") or "", s.get("trigger") or "", s.get("source") or ""]
        print(f"  {whole:>16,.0f}  {whole / total if total else 0:>4.0%}  {s['name']}" + "".join(f", {n}" for n in notes if n))
    mine = sum(s["dps"] * (s.get("count") or 1) for s in skills)
    print("  the skills add up to PoB's total" if abs(mine - total) <= max(1, total / 1000) else f"  DOESN'T ADD UP: the skills give {mine:,.0f}")


def why(pob: Pob, asked: str) -> None:
    if plain(asked) in ("full dps", "dps", "damage"):
        v = pob.view()
        show_full(v["base"]["dps"] if v["sources"] else 0, v["sources"] or [])
        return
    for name in choose(pob.explain()["names"], asked):
        for found in pob.explain(name)["found"]:
            show_why(found)


# --- slots --------------------------------------------------------------------------
def slots(pob: Pob, base: dict) -> list[dict]:
    """What the build loses without each worn item, most damage first."""
    out = []
    for slot, raw in dict(pob.describe()["items"]).items():
        lines = raw.strip().split("\n")
        name = lines[1] if lines[0].startswith("Rarity") else lines[0]
        row = {"slot": slot, "name": name}
        try:
            m = pob.swap(items=[{"slot": slot, "raw": ""}])
        except PobError as e:
            out.append({**row, "why": str(e).split("\n")[0]})
            continue
        lost = [f"{label} {base[k]:.0f} to {m[k]:.0f}" for k, label in ROWS if k in RESISTANCES and base[k] >= 75 > m[k]]
        lost += [f"short of {label}" for have, need, label in NEEDS if m[have] < m[need] and base[have] >= base[need]]
        lost += ["Spirit runs short"] if m["spirit_unreserved"] < 0 <= base["spirit_unreserved"] else []
        out.append({**row, "m": m, "lost": lost})
    return sorted(out, key=lambda r: r["m"]["dps"] if "m" in r else math.inf)


def adds(now: float, without: float) -> str:
    return "all of it" if without <= 0 < now else "0%" if not without else f"{now / without - 1:+.0%}"


def show_slots(pob: Pob, base: dict) -> None:
    print(f"Full DPS {base['dps']:,.0f}, effective life {base['ehp']:,.0f}. What each item adds over an empty slot:")
    print(f"{'slot':16}{'Full DPS':>11}{'eff. life':>11}{'rarity':>8}  item; what fails without it")
    for r in slots(pob, base):
        if "why" in r:
            print(f"{r['slot']:16}{'?':>11}{'?':>11}{'?':>8}  {r['name']}; not measured: {r['why']}")
            continue
        m = r["m"]
        print(f"{r['slot']:16}{adds(base['dps'], m['dps']):>11}{adds(base['ehp'], m['ehp']):>11}{base['rarity'] - m['rarity']:>+7.0f}%  {r['name']}"
              + (f"; {', '.join(r['lost'])}" if r["lost"] else ""))
    print("These don't add together: each is measured with everything else still on.")


# --- compare ------------------------------------------------------------------------
def snapshot(pob: Pob, base: dict, context: dict) -> dict:
    """Everything two builds can differ in."""
    seen, v = pob.describe(), pob.view()
    first = lambda g: next((x["name"] for x in g["gems"] if x["enabled"] and not x["support"]), "")
    groups = [g for g in seen["groups"] if g["enabled"] and first(g)]
    item = lambda raw: " ".join(x for x in raw.strip().split("\n")[1:3] if not re.match(r"[A-Z][\w ]+: ", x))
    return {"m": base, "settings": {o["label"] or o["var"]: o["value"] for o in pob.settings()}
            | {f"custom modifier: {line}": "on" for line in v["custom"] or []},
            "facts": {"class": context["ascendancy"] or context["class"], "level": context["level"], "main skill": context["main_skill"],
                      "in Full DPS": ", ".join(sorted(first(g) for g in groups if g["full_dps"])) or "nothing"},
            "skills": {first(g): ", ".join(x["name"] for x in g["gems"] if x["enabled"] and x["support"]) or "no supports" for g in groups},
            "items": {slot: (item(raw), raw.strip()) for slot, raw in dict(seen["items"]).items()},
            "passives": {str(n["id"]): n["name"] for n in v["nodes"]}}


def compare(targets: list[tuple[str, str | None]]) -> list[dict]:
    out, loaded = [], None
    with Pob() as pob:
        for build, loadout in targets:
            if build != loaded:
                info = pob.load(build)
                loaded = build
            if loadout:
                info = pob.loadout(loadout)
            out.append(snapshot(pob, info["base"], info["context"]) | {"title": loadout or Path(build).stem[:60]})
    return out


def differs(builds: list[dict], part: str) -> list[tuple[str, list]]:
    keys = dict.fromkeys(k for b in builds for k in b[part])
    return [(k, [b[part].get(k) for b in builds]) for k in keys if len({repr(b[part].get(k)) for b in builds}) > 1]


def show_compare(builds: list[dict]) -> None:
    n = range(1, len(builds) + 1)
    for i, b in zip(n, builds):
        print(f"[{i}] {b['title']}")
    print(f"\n{'':26}" + "".join(f"{f'[{i}]':>13}" for i in n))
    for key, label in ROWS:
        values = [b["m"][key] for b in builds]
        if any(values):
            print(f"{label:26}" + "".join(f"{v:>13,.{0 if abs(max(values, key=abs)) >= 100 or key.endswith('res') else 2}f}" for v in values))
    for part, title in (("facts", "Setup"), ("settings", "PoB settings"), ("skills", "Skills and supports"), ("items", "Items")):
        rows = differs(builds, part)
        print(f"\n{title}: " + ("the same" if not rows else f"{len(rows)} differ"))
        for key, values in rows:
            print(f"  {key}")
            shown = defaultdict(list)
            for i, v in zip(n, values):
                name = v[0] if isinstance(v, tuple) else v
                shown["not set" if v is None and part == "settings" else "none" if v is None else str(name)].append((i, v))
            for text, who in shown.items():
                kinds = list(dict.fromkeys(str(v) for _, v in who))
                for kind in kinds:
                    at = "".join(f"[{i}]" for i, v in who if str(v) == kind)
                    print(f"    {at} {text}" + (f" (version {kinds.index(kind) + 1}: other modifiers)" if len(kinds) > 1 else ""))
    alone = [{k: v for k, v in b["passives"].items() if any(k not in o["passives"] for o in builds)} for b in builds]
    print("\nPassives: " + ("the same" if not any(alone) else "those that not all have"))
    for i, extra in zip(n, alone):
        if extra:
            big = sorted({v for v in extra.values() if v and v not in ("Attribute", "Small Passive")})
            print(f"  [{i}] {len(extra)}: {', '.join(big[:25])}" + (f" and {len(big) - 25} more names" if len(big) > 25 else ""))


# --- trees --------------------------------------------------------------------------
def clusters(nodes: list[dict], tree: dict[int, dict]) -> list[tuple[str, list[int]]]:
    """These passives by the cluster they stand in, named after its notables; single travel passives together as "travel"."""
    groups, travel = defaultdict(list), []
    for n in nodes:
        t = tree.get(n["id"], {})
        if n.get("attribute") or not t.get("group"):
            travel.append(n["id"])
        else:
            groups[t["group"]].append(n)
    out = []
    for some in groups.values():
        big = [n["name"] for n in some if tree[n["id"]].get("isNotable") or tree[n["id"]].get("isKeystone")]
        if not big and len(some) == 1 and not tree[some[0]["id"]].get("isJewelSocket"):
            travel.append(some[0]["id"])      # a small passive by itself on the way
        else:
            out.append((" + ".join(sorted(big)) or f"{some[0]['name']} (small ones only)", sorted(n["id"] for n in some)))
    return sorted(out) + ([("travel", sorted(travel))] if travel else [])


def compare_trees(a: tuple[str, str | None], b: tuple[str, str | None]) -> dict:
    """{"trees": for each of the two its title, points, numbers and `only`: clusters the other tree lacks, dearest first, with what its own
    tree loses without them; "other_choice": passives both have with another choice in each; "settings": [(setting, a, b)]}.

    Each cluster is taken out by itself, travel left standing, so the shares don't add up."""
    import tree_path
    tree, seen = tree_path.load_tree(), []
    with Pob() as pob:
        for build, loadout in (a, b):
            info = pob.load(build)
            info = pob.loadout(loadout) if loadout else info
            seen.append({"at": (build, loadout), "snap": snapshot(pob, info["base"], info["context"]), "nodes": {n["id"]: n for n in pob.view()["nodes"] if not n.get("granted")}})
        trees = []
        for me, other in (seen, seen[::-1]):
            info = pob.load(me["at"][0])
            base = (pob.loadout(me["at"][1]) if me["at"][1] else info)["base"]
            only = []
            for name, ids in clusters([n for i, n in me["nodes"].items() if i not in other["nodes"]], tree):
                m = pob.eval(remove=ids)
                only.append({"cluster": name, "passives": ids, **{k: 1 - m[k] / base[k] if base[k] else 0.0 for k in ("dps", "ehp")}})
            trees.append({"title": me["at"][1] or Path(me["at"][0]).stem[:60], "points": len(me["nodes"]), "dps": base["dps"], "ehp": base["ehp"], "only": sorted(only, key=lambda c: -c["dps"] - c["ehp"])})
    one, two = seen
    choice = [(n["name"], n["stats"], two["nodes"][i]["stats"]) for i, n in one["nodes"].items() if i in two["nodes"] and n["stats"] != two["nodes"][i]["stats"]]
    return {"trees": trees, "other_choice": choice, "settings": [(k, *v) for k, v in differs([one["snap"], two["snap"]], "settings")]}


def show_trees(r: dict) -> None:
    for t in r["trees"]:
        print(f"{t['title']}: {t['points']} passives, Full DPS {t['dps']:,.0f}, effective life {t['ehp']:,.0f}")
        print("  only here:" if t["only"] else "  nothing the other lacks")
        for c in t["only"]:
            print(f"    {c['cluster']}: {len(c['passives'])} points, worth {c['dps']:.1%} of its DPS and {c['ehp']:.1%} of its effective life"
                  + (f", {(c['dps'] + c['ehp']) / len(c['passives']):.2%} a point" if len(c["passives"]) > 1 else ""))
    for name, a, b in r["other_choice"]:
        print(f"both have {name}, with another choice: {'; '.join(a or ['nothing'])} against {'; '.join(b or ['nothing'])}")
    print("Settings: " + ("the same" if not r["settings"] else "; ".join(f"{k}: {'not set' if a is None else a} against {'not set' if b is None else b}" for k, a, b in r["settings"])))
    print("Each cluster was taken out by itself with its path left standing, so the shares don't add up.")


# --- table ----------------------------------------------------------------------------
SHOWN = ("dps", "ehp", "hit_dps", "speed", "mana_cost_ps", "life", "rarity")


def column(text: str) -> tuple[str, Formula]:
    """"press = hit_dps/speed" is a formula with a name; without one it is called by itself."""
    name, eq, rest = text.partition("=")
    named = eq and not rest.startswith("=") and not re.search(r"[<>]\s*$", name)
    return (name.strip(), Formula(rest)) if named else (text.strip(), Formula(text))


def settings_of(text: str) -> dict:
    out = {}
    for part in filter(None, (p.strip() for p in text.split(";"))):
        name, eq, value = (t.strip() for t in part.partition("="))
        if not eq:
            raise Unclear(f"a setting looks like enemyFireResist=40, not {part!r} (build_settings.py lists their names)")
        out[name] = {"true": True, "false": False}.get(value.lower(), float(value) if re.fullmatch(r"-?[\d.]+", value) else value)
    return out


def rows_for(build: str, names: list[str | None], skills: list[str], sets: list[dict], columns: list[tuple[str, Formula]]) -> list[tuple]:
    """[(build, loadout, skill, which settings, the numbers or why there are none)] for some loadouts of one file."""
    out, watched = [], sorted({s for _, f in columns for s in f.skills})
    with Pob() as pob:
        if watched:
            pob.watch(watched)
        info = pob.load(build)
        known = {o["var"] for o in pob.settings(every=True)} if any(sets) else set()
        for wrong_name in {k for s in sets for k in s} - known:
            raise Unclear(f"PoB has no setting called {wrong_name!r} (build_settings.py lists their names)")
        for name in names:
            base = pob.loadout(name)["base"] if name else info["base"]
            own = list(dict.fromkeys(c["name"] for c in pob.costs())) if skills == ["all"] else skills or [""]
            for skill in own:
                if skill:
                    try:
                        base = pob.show(skill)["base"]
                    except PobError as e:
                        out.append((build, name, skill, 0, str(e)))
                        continue
                for i, change in enumerate(sets):
                    m = pob.with_settings(change) if change else base
                    try:
                        out.append((build, name, skill, i, [f.of(m) for _, f in columns]))
                    except NoSkill as e:
                        out.append((build, name, skill, i, str(e)))
    return out


def table(builds: list[str], only: str, skills: list[str], sets: list[dict], columns: list[tuple[str, Formula]]) -> list[tuple]:
    """rows_for every loadout asked for, on every core."""
    cores, jobs = min(os.cpu_count() or 1, 8), []
    words = [w.strip().lower() for w in only.split(",") if w.strip()]
    for given in builds:
        build, _, one = given.partition("::")
        if one:
            names = [one]
        else:
            with Pob() as pob:
                pob.load(build)
                names = pob.loadouts() or [None]
            names = [n for n in names if not words or any(w in (n or "").lower() for w in words)]
            if not names:
                raise Unclear(f"no loadout of {Path(build).name} has {only!r} in its name")
        parts = max(1, min(len(names), cores))
        size = math.ceil(len(names) / parts)
        jobs += [(build, names[i:i + size]) for i in range(0, len(names), size)]
    with ThreadPoolExecutor(cores) as pool:
        return [r for rows in pool.map(lambda j: rows_for(*j, skills, sets, columns), jobs) for r in rows]


def number(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 1000 or v == int(v) else f"{v:,.1f}" if abs(v) >= 100 else f"{v:.3g}"


def show_table(rows: list[tuple], said: list[str], columns: list[tuple[str, Formula]]) -> None:
    several = len({r[0] for r in rows}) > 1
    heads = [*(["build"] if several else []), "loadout", *(["skill"] if any(r[2] for r in rows) else []), *(["settings"] if len(said) > 1 or said[0] else [])]
    lines, absent = [], defaultdict(list)
    for build, name, skill, i, got in rows:
        if isinstance(got, str) and got.startswith("no enabled skill"):
            absent[skill].append(name or "the only one")
            continue
        left = {"build": Path(build).stem[:40], "loadout": name or "the only one", "skill": skill, "settings": said[i] or "as saved"}
        lines.append(([left[h] for h in heads], got))
    wide = [max([len(h), *(len(x[k]) for x, _ in lines)]) for k, h in enumerate(heads)]
    each = [max([len(c), *(len(number(g[k])) for _, g in lines if not isinstance(g, str))]) for k, (c, _) in enumerate(columns)]
    print("  ".join([*(h.ljust(w) for h, w in zip(heads, wide)), *(c.rjust(w) for (c, _), w in zip(columns, each))]))
    for left, got in lines:
        print("  ".join([*(x.ljust(w) for x, w in zip(left, wide)), *([got] if isinstance(got, str) else [number(v).rjust(w) for v, w in zip(got, each)])]))
    for skill, where in absent.items():
        print(f"{skill} isn't an enabled skill of {', '.join(dict.fromkeys(where))}")


# --- commands -----------------------------------------------------------------------
def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("why", "slots"):
        s = sub.add_parser(cmd)
        s.add_argument("build")
        if cmd == "why":
            s.add_argument("number")
            s.add_argument("--skill")
        s.add_argument("--loadout")
    s = sub.add_parser("compare")
    s.add_argument("builds", nargs="+")
    s.add_argument("--all", action="store_true", help="every loadout of the one build")
    s = sub.add_parser("trees")
    s.add_argument("builds", nargs=2)
    s = sub.add_parser("table")
    s.add_argument("builds", nargs="+")
    s.add_argument("--only", default="", help="loadouts with one of these words in their name, with commas between")
    s.add_argument("--skills", default="", help="look at these skills in turn, with commas between, or all")
    s.add_argument("--with", dest="sets", action="append", default=[], metavar="\"name=value; ...\"")
    s.add_argument("--show", nargs="+", default=list(SHOWN), metavar="FORMULA")
    a = p.parse_args()
    try:
        if a.cmd == "table":
            columns, sets = [column(t) for t in a.show], ["", *a.sets]
            rows = table(a.builds, a.only, [x.strip() for x in a.skills.split(",") if x.strip()], [settings_of(t) for t in sets], columns)
            show_table(rows, sets, columns)
            return 0
        if a.cmd == "trees":
            one, two = ((b, name or None) for b, _, name in (x.partition("::") for x in a.builds))
            show_trees(compare_trees(one, two))
            return 0
        if a.cmd == "compare":
            targets = [(b, name or None) for b, _, name in (x.partition("::") for x in a.builds)]
            if a.all:
                with Pob() as pob:
                    pob.load(targets[0][0])
                    targets = [(targets[0][0], name) for name in pob.loadouts()]
            if len(targets) < 2:
                p.error("compare needs two builds or loadouts, or --all")
            show_compare(compare(targets))
            return 0
        with Pob() as pob:
            base = pob.load(a.build)["base"]
            if a.loadout:
                base = pob.loadout(a.loadout)["base"]
            if a.cmd == "slots":
                show_slots(pob, base)
                return 0
            if a.skill:
                pob.show(a.skill)
            why(pob, a.number)
    except (PobError, share_code.CodeError, Unclear, BadFormula) as e:
        sys.exit(str(e))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
