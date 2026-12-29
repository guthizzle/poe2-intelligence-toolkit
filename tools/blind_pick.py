#!/usr/bin/env python3
"""A blind pick: somebody judges two or more versions of a thing without knowing who or what made each.

  python tools/blind_pick.py pack --job "<what it must do>" --start <now.xml> --loadout "<name>" \\
        --candidate "<tool>@<version>=<a.xml>" --candidate "<tool>@<older>=<b.xml>" [--life-goal 40000]
        Hides which is which, measures all of them the same way, and says whether a judge is needed at all.
  python tools/blind_pick.py show <id>            the judge's sheet: files, numbers, automatic warnings, what to look at
  python tools/blind_pick.py pick <id> <A|B|start|none> --why "..." --sure sure|likely|close --knew nothing
        [--fault "B other-skill: Worldcutter loses 22%"] ...       saves the pick for good, then opens the key
  python tools/blind_pick.py amend <id> "B idle" --why "it lowers three mana costs"
        takes back one wrong fault after the pick: the pick stays, the fault stays readable and no longer counts
  python tools/blind_pick.py score [<tool>]       who wins, version by version, and which faults keep coming back
  python tools/blind_pick.py list                 rounds waiting for a pick
  python tools/blind_pick.py faults               the kinds of fault, and which of them `pack` finds by itself

WORTH IT for a changed tool that now recommends other things, before it reaches main, and for the last choice between whole trees,
gear sets or builds when each is better at something. NOT for one gem, one item or a few passives, nor when `pack` says that the
numbers settle it. About a minute to pack, one judge, one round.

Who packs doesn't judge: give the judge only the id and the text `pack` prints. Each candidate may have a loadout of its own:
"<name>=<file>::<loadout>". The current build ("start") can win too. --quick leaves out the build checks (about 30 seconds).
Files that aren't Path of Building builds are packed as they are, without numbers: take hints out of their text yourself.
A pick is a judgement on PoB's numbers, not a test in game.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_check  # noqa: E402
import build_xml  # noqa: E402
import fight_rows  # noqa: E402
import metrics  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402
import situations  # noqa: E402
import tree_search  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

SAME = 1.0          # percent: a smaller difference isn't one
START = "start"
SURE = ("sure", "likely", "close")
SETS = (("Tree", "Spec", "activeSpec"), ("Skills", "SkillSet", "activeSkillSet"), ("Items", "ItemSet", "activeItemSet"), ("Config", "ConfigSet", "activeConfigSet"))
# kind of fault -> what it means, whether pack() finds it by itself
FAULTS = {
    "other-skill": ("a skill you use yourself, outside Full DPS, loses damage", True),
    "situation": ("the gain goes away standing still, moving or from 5 metres", True),
    "weaker-hit": ("the hit itself is weaker, the gain comes from culling, extra sources or repeats", True),
    "life": ("effective life falls below the goal, or by over 5%", True),
    "resistance": ("a resistance falls below 75%", True),
    "mana": ("costs over 10% more mana a second", True),
    "long-way": ("over 5 more attribute passives", True),
    "overrated": ("a new passive PoB counts in full although the build may not get it", True),
    "unread": ("a new line PoB can't read, so its numbers leave it out", True),
    "build-check": ("a fault build_check.py finds that the current build doesn't have", True),
    "idle": ("points, gems or modifiers that do nothing here (pack finds passives)", True),
    "breaks-play": ("the way it plays gets worse: more buttons, knockback, a skill that can't be used", False),
    "respec": ("gives back much of what an earlier stage took", False),
    "wrong-claim": ("PoB shows a gain that the game's text doesn't support", False),
    "other": ("anything else", False),
}
# what is shown -> where it is in a measurement, +1 more is better, -1 less is better, 0 only shown
ROWS = {
    "damage": ("as saved", "dps", 1), "damage standing still": ("standing still", "dps", 1), "damage moving": ("moving", "dps", 1),
    f"damage {situations.FAR} m away": (f"{situations.FAR} m away", "dps", 1), "effective life": ("as saved", "ehp", 1),
    "effective life standing still": ("standing still", "ehp", 1), "effective life moving": ("moving", "ehp", 1),
    "largest physical hit survived": ("as saved", "phys_max_hit", 1), "fire resistance": ("as saved", "fire_res", 1),
    "cold resistance": ("as saved", "cold_res", 1), "lightning resistance": ("as saved", "lightning_res", 1), "chaos resistance": ("as saved", "chaos_res", 1),
    "movement speed": ("as saved", "move", 1), "area": ("as saved", "area", 1), "stun threshold": ("as saved", "stun_threshold", 1),
    "mana to spend": ("as saved", "mana_unreserved", 1), "mana cost a second": ("as saved", "mana_cost_ps", -1), "life cost a second": ("as saved", "life_cost_ps", -1),
    "mana back a second": ("as saved", "mana_regen", 1), "item rarity": ("as saved", "rarity", 1),
}
SITUATION_OF = {r: base for base in ("damage", "effective life") for r in ROWS if r.startswith(base + " ")}
LOOK_AT = """What the numbers can't say, for each version:
1. Can it be taken as drawn, and does every new notable, gem or modifier do something in THIS build?
2. Does the biggest gain hold in a real fight: moving boss, packs, conditions nobody keeps up?
3. What was given up, and would you feel it while playing: speed, area, mana, stun, buttons?
4. Does it still do the job above?
Then pick the one you would play, also when it is the current build. Don't look for the key, the makers or the job logs."""


# ---------------------------------------------------------------- the files of a round
def folder(ident: str = "") -> Path:
    return paths.private("blind", ident) if ident else paths.private("blind")


def key_file(ident: str) -> Path:
    return folder() / "keys" / f"{ident}.txt"


def read(ident: str) -> dict:
    file = folder(ident) / "pack.json"
    if not re.fullmatch(r"BP-\d+", ident) or not file.exists():
        raise SystemExit(f"no blind pick {ident!r}; `blind_pick.py list` shows those waiting")
    return json.loads(file.read_text(encoding="utf-8"))


def write(row: dict) -> None:
    file = folder(row["id"]) / "pack.json"
    part = file.with_suffix(".part")
    part.write_text(json.dumps(row, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    part.replace(file)


def seal(ident: str, key: dict[str, str]) -> None:
    """Not a secret, only out of sight: nobody reads it by opening the wrong file."""
    key_file(ident).parent.mkdir(parents=True, exist_ok=True)
    key_file(ident).write_text(base64.b64encode(json.dumps(key).encode()).decode() + "\n", encoding="utf-8")


def opened(ident: str) -> dict[str, str]:
    return json.loads(base64.b64decode(key_file(ident).read_text(encoding="utf-8")))


def bare(text: str, title: str | None) -> str:
    """A build as PoB writes it, with only the loadout that is open, under this title, and nothing that says where it came from."""
    tree = build_xml.ET.ElementTree(build_xml.ET.fromstring(text))
    root = tree.getroot()
    for section, one, active in SETS:
        for at in root.findall(section):
            sets = at.findall(one)
            if not sets:
                continue
            by_place = section == "Tree"   # a tree is named by its place, the other sets by their id
            now = at.get(active)
            keep = sets[max(0, int(now or 1) - 1)] if by_place else next((s for s in sets if s.get("id") == now), sets[0])
            for s in sets:
                if s is not keep:
                    at.remove(s)
            at.set(active, "1")
            if not by_place:
                keep.set("id", "1")
            if title:
                keep.set("title", title)
            for link in keep.findall("URL"):
                keep.remove(link)
    worn = {s.get("itemId") for s in root.iter("Slot")} | {s.get("itemId") for s in root.iter("Socket")}
    for items in root.findall("Items"):
        for item in items.findall("Item"):
            if item.get("id") not in worn:
                items.remove(item)
    for tag in ("Notes", "Import", "TreeView", "Party"):
        for old in root.findall(tag):
            root.remove(old)
    build = root.find("Build")
    for stat in [*build] if build is not None else []:   # numbers worked out by whoever saved it
        build.remove(stat)
    return build_xml.text_of(tree)


def copy_build(src: Path, loadout: str | None, title: str | None, dst: Path) -> None:
    with Pob() as pob:
        info = pob.load(src)
        if loadout:
            info = pob.loadout(loadout)
        dst.write_bytes(bare(pob.text(), title).encode("utf-8"))
        before = info["base"]
    with Pob() as pob:
        after = pob.load(dst)["base"]
    for k in ("dps", "ehp"):
        if abs(after[k] - before[k]) > 0.001 * abs(before[k]) + 0.5:
            raise PobError(f"the copy of {src.name} without names gives other numbers ({k} {before[k]:,.0f}, then {after[k]:,.0f}), so it can't be judged")


# ---------------------------------------------------------------- measuring
def look(path: Path, check: bool) -> dict:
    """Everything measured about one file. Nothing in it says where the file came from."""
    def faults() -> list[dict]:   # a process of its own: several checks in one would share one database connection
        run = subprocess.run([sys.executable, str(Path(build_check.__file__)), str(path), "--json"], capture_output=True, text=True, encoding="utf-8")
        try:
            said = json.loads(run.stdout)["findings"]
        except (ValueError, KeyError):
            raise PobError(f"build_check.py failed on {path.name}: {run.stderr.strip()[-300:] or 'no answer'}") from None
        return [{"id": f["id"].split("@")[0], "level": f["level"], "what": f["what"]} 
                for f in said if (f["level"] != "info" or f["id"].startswith("idle-passive")) and not f["reason"]]
    with ThreadPoolExecutor(1) as pool, Pob() as pob:
        later = pool.submit(faults) if check else None
        info = pob.load(path)
        out = situations.measure(pob, info)
        out["unread"] = sorted({f"{x['where']}: {x['line']}" for x in pob.unread()})
        out["lines"] = {str(n["id"]): [n["name"], *(n["stats"] or [])] for n in pob.view()["nodes"]}
        out["melee"] = "Melee" in info["context"]["skill_types"]
        out["checks"] = later.result() if later else None
    return out


def change(new: float, old: float) -> float:
    return 100 * (new / old - 1) if old else (0.0 if not new else 100.0)


def step(row: str, new: float, old: float) -> float:
    """How far apart two numbers of a row are: percent, or points of a resistance, which can be below zero."""
    return new - old if row.endswith("resistance") else change(new, old)


def value(m: dict, row: str) -> float:
    where, name, _ = ROWS[row]
    return m[where][name] or 0.0


def warnings(m: dict, was: dict, life_goal: float | None = None) -> list[list[str]]:
    """[kind of fault, words] for one version against the current build."""
    out: list[list[str]] = []
    gain = change(value(m, "damage"), value(was, "damage"))
    for name, before in was["skills"].items():
        lost = change(m["skills"].get(name, 0.0), before)
        if lost < -5:
            out.append(["other-skill", f"{name} is no longer near the main skill's damage" if name not in m["skills"] else f"{name} loses {-lost:.0f}% damage, outside Full DPS"])
    for where in situations.SITUATIONS:
        here = change(m[where]["dps"], was[where]["dps"])
        if gain > SAME and here < gain / 2:
            out.append(["situation", f"{gain:+.1f}% damage as saved, {here:+.1f}% {where}"])
    one = change(m["hit"], was["hit"])
    if gain > SAME and one < -SAME:
        out.append(["weaker-hit", f"one hit of {m['main']} {one:+.1f}% while damage is {gain:+.1f}%: find out where the gain comes from"])
    least = min(value(m, r) for r in ("effective life", "effective life standing still"))
    if life_goal and least < life_goal:
        out.append(["life", f"{least:,.0f} effective life, below the goal of {life_goal:,.0f}"])
    elif change(value(m, "effective life"), value(was, "effective life")) < -5:
        out.append(["life", f"effective life {change(value(m, 'effective life'), value(was, 'effective life')):+.1f}%"])
    for kind in ("fire", "cold", "lightning"):
        now, before = value(m, f"{kind} resistance"), value(was, f"{kind} resistance")
        if now < min(75, before):
            out.append(["resistance", f"{kind} resistance {before:.0f}% to {now:.0f}%"])
    cost = change(value(m, "mana cost a second"), value(was, "mana cost a second"))
    if cost > 10:
        out.append(["mana", f"mana cost a second {cost:+.0f}%"])
    more = m["attribute_passives"] - was["attribute_passives"]
    if more > 5:
        out.append(["long-way", f"{m['attribute_passives']} attribute passives, the current build has {was['attribute_passives']}"])
    for ident in sorted(set(m["lines"]) - set(was["lines"]), key=int):
        name, *lines = m["lines"][ident]
        text = "\n".join(lines)
        for found, why in ((tree_search.FROM_MANA.search(text.replace("\n", " ")), "PoB counts mana as life"), (tree_search.WITHIN.search(text), "only on enemies within 2 metres"),
                           (m["melee"] and any(tree_search.KNOCKS.search(x) for x in lines), "knocks enemies away from a melee skill")):
            if found:
                out.append(["overrated", f"{name}: {why}"])
    out += [["unread", line] for line in m["unread"] if line not in was["unread"]]
    if m["checks"] is not None and was["checks"] is not None:
        had = {c["id"] for c in was["checks"]}
        out += [["idle", c["what"][:220]] if c["id"].startswith("idle-passive") else ["build-check", f"{c['level']}: {c['what'][:220]}"] for c in m["checks"] if c["id"] not in had and "PoB can't read" not in c["what"]]   # those are in `unread`
    return [[k, t] for k, t in dict.fromkeys((k, t) for k, t in out)]


def settled(found: dict[str, dict], warned: dict[str, list]) -> tuple[str, str] | None:
    """(label, why) when the numbers alone decide: one is as good or better at everything, and nothing was found against it."""
    def beats(a: str, b: str) -> tuple[bool, bool]:
        steps = [step(r, value(found[a], r), value(found[b], r)) * way for r, (_, _, way) in ROWS.items()]
        steps += [change(found[a]["skills"].get(s, 0.0), found[b]["skills"].get(s, 0.0)) for s in {*found[a]["skills"], *found[b]["skills"]}]
        return all(x >= -SAME for x in steps), any(x > SAME for x in steps)
    marks = {(a, b): beats(a, b) for a in found for b in found if a != b}
    if all(never_worse and not better for never_worse, better in marks.values()):
        return ("start" if "start" in found else min(found), f"no number differs by over {SAME:g}%") if not any(warned.values()) else None
    for a in found:
        rows = [v for (x, _), v in marks.items() if x == a]
        if not warned[a] and all(r[0] for r in rows) and any(r[1] for r in rows):
            return a, "as good or better in every number, with nothing found against it"
    return None


# ---------------------------------------------------------------- commands
def candidate(words: str) -> tuple[str, Path, str | None]:
    name, eq, rest = words.partition("=")
    file, _, loadout = rest.partition("::")
    if not eq or not name.strip() or not file:
        raise SystemExit(f'write a candidate as "<tool>@<version>=<file>", not {words!r}')
    if not Path(file).is_file():
        raise SystemExit(f"no file {file}")
    return name.strip(), Path(file), loadout or None


def pack(job: str, start: Path | None, given: list[tuple[str, Path, str | None]], loadout: str | None = None, life_goal: float | None = None,
         check: bool = True, rng: random.Random | None = None) -> dict:
    """Hide, measure and save a round. The answer names no maker unless the numbers settled it."""
    names = [n for n, _, _ in given]
    if len(given) < 2 and not (given and start):
        raise SystemExit("a blind pick needs two candidates, or one and --start")
    if len(set(names)) < len(names) or START in names:
        raise SystemExit(f"each candidate needs a name of its own, and none may be called {START!r}")
    told = [n for n in {*names, *(n.partition("@")[0] for n in names)} if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", job, re.I)]
    if told:
        raise SystemExit(f"--job names a candidate ({', '.join(told)}), which gives the key away: say what the build must do instead")
    files = [(START, start, loadout)] * bool(start) + [(n, p, own or loadout) for n, p, own in given]
    kinds = {p.suffix.lower() for _, p, _ in files}
    builds = kinds == {".xml"}
    if not builds and len(kinds) > 1:
        raise SystemExit("the candidates are different kinds of file, which gives them away")
    given = list(given)
    (rng or random.SystemRandom()).shuffle(given)
    key = {chr(65 + n): name for n, (name, _, _) in enumerate(given)}
    ident = f"BP-{paths.new_number(18)}"
    place = folder(ident)
    label_of = {name: label for label, name in key.items()} | {START: START}
    titles = {t for _, _, t in files if t}
    title = loadout if start or titles == {loadout} else titles.pop() if len(titles) == 1 else "The build"
    place.mkdir(parents=True)
    try:
        copies = {label_of[n]: place / f"{label_of[n]}{p.suffix.lower()}" for n, p, _ in files}

        def hide(row: tuple[str, Path, str | None]) -> None:
            name, src, own = row
            if builds:
                copy_build(src, own, title, copies[label_of[name]])
            else:
                shutil.copyfile(src, copies[label_of[name]])
        with ThreadPoolExecutor(len(files)) as pool:
            with metrics.step("hide"):
                list(pool.map(hide, files))
            for copy in copies.values() if builds and start else ():   # how the fight is played is part of the job, so it is the same for all
                fight_rows.copy_plans(start, copy)
            with metrics.step("measure"):
                found = dict(zip(copies, pool.map(lambda p: look(p, check), copies.values()))) if builds else {}
    except BaseException:
        shutil.rmtree(place)
        raise
    labels = [x for x in (START, *sorted(key)) if x in copies]
    base = START if start else None
    warned = {x: warnings(found[x], found[base], life_goal) if base and x != base else [] for x in labels} if builds else {}
    twins = [f"{b} is the same as {a}" for i, a in enumerate(labels) for b in labels[i + 1:] if copies[a].read_bytes() == copies[b].read_bytes()]
    sources = {**key, **({START: START} if start else {})}
    row = {"id": ident, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "job": job, "loadout": title, "life_goal": life_goal, "state": "waiting",
           "checked": bool(builds and check), "same": twins,
           "versions": [{"label": x, "numbers": {r: round(value(found[x], r), 3) for r in ROWS} if builds else {},
                         "skills": {f"one hit of {found[x]['main']}": found[x]["hit"], **found[x]["skills"]} if builds else {}, "passives": len(found[x]["passives"]) if builds else None,
                         "faults": [{"kind": k, "text": t, "by": "pack"} for k, t in warned.get(x, [])]} for x in labels]}
    decided = settled(found, warned) if builds and check else None
    if decided:
        label, why = decided
        row |= {"state": "settled", "pick": label, "why": why, "sure": "sure", "picked_at": row["at"]}
        for v in row["versions"]:
            v["source"] = sources[v["label"]]
    else:
        seal(ident, sources)
    write(row)
    for file in place.iterdir():
        os.utime(file, (0, 0))
    metrics.count(versions=len(labels))
    return row


def sheet(row: dict) -> str:
    """What the judge sees. After the pick it also says who made what."""
    place, vs = folder(row["id"]), row["versions"]
    first = vs[0]["numbers"]
    out = [f"Blind pick {row['id']}: {row['job']}", f"Files: {place}" + (f", loadout {row['loadout']}" if row["loadout"] else ""), *row["same"], ""]
    width = max(22, *(len(v.get("source", "")) + 9 for v in vs))
    out.append(f"{'':34}" + "".join(f"{v['label'] + (' = ' + v['source'] if v.get('source') and v['label'] != START else ''):>{width}}" for v in vs))

    def line(name: str, found: list[float]) -> str:
        cells = []
        for n, x in enumerate(found):
            by = change(x, found[0]) if n and found[0] and not name.endswith("resistance") else 0.0
            cells.append((f"{x:,.0f}" if abs(x) >= 100 or x == int(x) else f"{x:.2f}") + (f" ({by:+.1f}%)" if abs(by) >= 0.05 else ""))
        return f"{name:34}" + "".join(f"{c:>{width}}" for c in cells)
    same, asis = [], []
    for name in first:
        found = [v["numbers"][name] for v in vs]
        if max(found) - min(found) <= 0.001 * abs(max(found, key=abs)):
            same.append(name)
        elif name in SITUATION_OF and found == [v["numbers"][SITUATION_OF[name]] for v in vs]:
            asis.append(name)
        else:
            out.append(line(name, found))
    for name in dict.fromkeys(n for v in vs for n in v["skills"]):
        out.append(line(name, [v["skills"].get(name, 0.0) for v in vs]))
    if asis:
        out.append(f"No different from the numbers as saved: {', '.join(asis)}.")
    if same:
        out.append(f"The same in all: {', '.join(same)}.")
    if len(vs) > 1 and vs[0]["label"] == START and first:
        out.append("Percent is against the current build (start).")
    for v in vs:
        if v["faults"]:
            out += ["", f"{v['label']}:", *(f"  {f['kind']}{'' if f['by'] == 'pack' else ' (' + f['by'] + ')'}: {f['text']}" for f in v["faults"])]
    if first and not row["checked"]:
        out += ["", "build_check.py was left out (--quick): run it on a version before you pick it."]
    return "\n".join(out)


def pick(ident: str, choice: str, why: str, sure: str, knew: str, faults: list[str] = ()) -> dict:
    """Save the pick first, then open the key. A pick is never changed afterwards."""
    row = read(ident)
    if row["state"] != "waiting":
        raise SystemExit(f"{ident} was picked already ({row['pick']}). A pick stays; pack a new round to judge again.")
    labels = {v["label"]: v for v in row["versions"]}
    choice = choice if choice in (START, "none") else choice.upper()
    if choice not in (*labels, "none"):
        raise SystemExit(f"pick one of {', '.join(labels)} or none")
    if not why.strip() or not knew.strip():
        raise SystemExit("--why and --knew need words: --knew nothing, or what you knew about who made which")
    said = []
    for words in faults:
        m = re.fullmatch(r"\s*(\w+)\s+([\w-]+)\s*:\s*(.+)", words, re.S)
        label = m and (START if m[1].lower() == START else m[1].upper())
        if not m or label not in labels or m[2] not in FAULTS:
            raise SystemExit(f'write a fault as "<version> <kind>: <words>", not {words!r}. Kinds: {", ".join(FAULTS)}')
        said.append((label, {"kind": m[2], "text": m[3].strip(), "by": "judge"}))
    for label, fault in said:
        labels[label]["faults"].append(fault)
    row |= {"state": "picked", "pick": choice, "why": why.strip(), "sure": sure, "knew": knew.strip(), "blind": knew.strip().lower().rstrip(".") == "nothing",
            "picked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    write(row)
    for label, source in opened(ident).items():
        labels[label]["source"] = source
    write(row)
    key_file(ident).unlink()
    metrics.quality(blind=int(row["blind"]), start_kept=int(choice == START), faults_only_a_judge_found=len(said))
    return row


TAKEN_BACK = "taken back"   # who a fault is by, once it turned out wrong


def amend(ident: str, fault: str, why: str) -> dict:
    """Take back one fault of a round that was picked. The pick never changes; the fault stays with the date and the reason, and score() leaves it out."""
    row = read(ident)
    if row["state"] == "waiting":
        raise SystemExit(f"{ident} isn't picked yet: give the right faults with the pick")
    if not why.strip():
        raise SystemExit("--why needs words: what is wrong with that fault")
    label, _, rest = fault.strip().partition(" ")
    kind, _, words = rest.partition(":")
    label = START if label.lower() == START else label.upper()
    there = [f for v in row["versions"] if v["label"] == label for f in v["faults"] if f["by"] != TAKEN_BACK]
    fits = [f for f in there if f["kind"] == kind.strip() and words.strip().lower() in f["text"].lower()]
    if len(fits) != 1:
        raise SystemExit(f'"{fault}" fits {len(fits)} faults. Name one as "<version> <kind>: <some of its words>": ' + ("; ".join(f"{label} {f['kind']}: {f['text']}" for f in there) or f"{label} has none"))
    fits[0].update(text=f"{fits[0]['text']} (taken back {time.strftime('%Y-%m-%d', time.gmtime())}, was by {fits[0]['by']}: {why.strip()})", by=TAKEN_BACK)
    write(row)
    return row


def rounds() -> list[dict]:
    return sorted((r for r in records.rows("blind-picks") if "_error" not in r), key=lambda r: r["at"])


def score(tool: str | None = None) -> str:
    """Per version: rounds, wins by a judge, wins by numbers alone. Then the faults that came back."""
    count: dict[str, dict] = {}
    seen: dict[str, dict[str, set]] = {}
    done = [r for r in rounds() if r["state"] != "waiting"]
    for r in done:
        ours = [v for v in r["versions"] if v.get("source") and v["source"] != START and (not tool or v["source"].partition("@")[0] == tool)]
        for v in ours:
            c = count.setdefault(v["source"], {"rounds": 0, "judge": 0, "known": 0, "numbers": 0, "start": 0, "last": ""})
            won = v["label"] == r["pick"]
            c["rounds"] += 1
            c["judge"] += won and r["state"] == "picked" and r["blind"]
            c["known"] += won and r["state"] == "picked" and not r["blind"]
            c["numbers"] += won and r["state"] == "settled"
            c["start"] += r["pick"] == START
            c["last"] = r["at"][:10]
            for f in (f for f in v["faults"] if f["by"] != TAKEN_BACK):
                seen.setdefault(f["kind"], {}).setdefault(f["by"], set()).add((r["id"], v["label"]))
    if not count:
        return f"No blind pick {'of ' + tool + ' ' if tool else ''}has been made yet."
    out = [metrics.table(["Version", "Rounds", "Picked blind", "Picked, not fully blind", "Won on numbers alone", "Current build was kept", "Last"],
                         [(s, c["rounds"], c["judge"], c["known"], c["numbers"], c["start"], c["last"]) for s, c in sorted(count.items(), key=lambda x: x[1]["last"], reverse=True)])]
    if seen:
        out += ["", metrics.table(["Fault", "Found by pack", "Found by a judge", "What it is"],
                                  [(k, len(by.get("pack", ())), len(by.get("judge", ())), FAULTS.get(k, ("",))[0]) for k, by in sorted(seen.items(), key=lambda x: -sum(map(len, x[1].values())))])]
        again = [k for k, by in seen.items() if len(by.get("judge", ())) > 1 and k in FAULTS]
        if again:
            out += ["", f"Judges found these more than once: {', '.join(sorted(again))}. Mend the tool, or teach `pack` to find them (warnings() in tools/blind_pick.py)."]
    if max(c["rounds"] for c in count.values()) < 5:
        out += ["", "Few rounds: read them, don't conclude from the counts."]
    return "\n".join(out)


def brief(row: dict) -> str:
    return (f"Judge blind pick {row['id']}. You don't know who made which version: don't look for it (not in job logs, Git, other threads or the blind/keys folder).\n"
            f"python tools/blind_pick.py show {row['id']}\n"
            f"python tools/blind_pick.py pick {row['id']} <A|B|start|none> --why \"...\" --sure sure|likely|close --knew nothing --fault \"B idle: ...\"")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--job", required=True, help="what it must do to count as working, without naming a candidate")
    p.add_argument("--start", type=Path, help="the build as it is now")
    p.add_argument("--candidate", action="append", required=True, help='"<tool>@<version>=<file>[::<loadout>]"')
    p.add_argument("--loadout")
    p.add_argument("--life-goal", type=float)
    p.add_argument("--quick", action="store_true", help="without the build checks")
    s = sub.add_parser("show")
    s.add_argument("id")
    k = sub.add_parser("pick")
    k.add_argument("id")
    k.add_argument("choice")
    k.add_argument("--why", required=True)
    k.add_argument("--sure", required=True, choices=SURE)
    k.add_argument("--knew", required=True, help="nothing, or what you knew about who made which")
    k.add_argument("--fault", action="append", default=[])
    m = sub.add_parser("amend")
    m.add_argument("id")
    m.add_argument("fault", help='the wrong one, as "<version> <kind>: <some of its words>"')
    m.add_argument("--why", required=True, help="what is wrong with it")
    c = sub.add_parser("score")
    c.add_argument("tool", nargs="?")
    sub.add_parser("list")
    sub.add_parser("faults")
    a = ap.parse_args()
    if a.cmd == "pack":
        row = pack(a.job, a.start, [candidate(c) for c in a.candidate], a.loadout, a.life_goal, not a.quick)
        if row["state"] == "settled":
            print(sheet(row) + f"\n\nNo judge needed: {row['pick']}, {row['why']}.")
        else:
            print("Hidden and measured. Hand this to somebody who didn't make the candidates, such as a new helper agent, with nothing else about them:\n\n" + brief(row))
    elif a.cmd == "show":
        row = read(a.id)
        print(sheet(row) + ("\n\n" + LOOK_AT if row["state"] == "waiting" else f"\n\nPicked: {row['pick']} ({row['sure']}). {row['why']}"))
    elif a.cmd == "pick":
        row = pick(a.id, a.choice, a.why, a.sure, a.knew, a.fault)
        made = {v["label"]: v["source"] for v in row["versions"]}
        print(f"Saved. You picked {row['pick']}" + (f", made by {made[row['pick']]}" if row["pick"] in made and row["pick"] != START else "") + ". "
              + "; ".join(f"{x} = {s}" for x, s in made.items() if x != START) + ("" if row["blind"] else ". Counted as not fully blind") + ".")
    elif a.cmd == "amend":
        amend(a.id, a.fault, a.why)
        print("Taken back. The pick stays; the score no longer counts this fault.")
    elif a.cmd == "score":
        print(score(a.tool))
    elif a.cmd == "list":
        print("\n".join(f"{r['id']}  {r['at'][:16]}  {r['job']}" for r in rounds() if r["state"] == "waiting") or "None is waiting.")
    else:
        print(metrics.table(["Kind", "What it is", "Found by pack"], [(n, what, "yes" if auto else "no, judge it") for n, (what, auto) in FAULTS.items()]))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        try:
            sys.exit(main())
        except (PobError, ValueError) as e:
            sys.exit(str(e))
