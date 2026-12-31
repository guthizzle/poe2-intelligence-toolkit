#!/usr/bin/env python3
"""Write the data behind the owner's builds page, which reads it live from the private folder.

The page holds no builds itself, so nobody updates it by hand: `python tools/task.py finish build` calls refresh() for the
build it checked. What it writes, under build-gallery/data/ in the private folder:

  index.json           a card per build: name, class, numbers of each version, buttons, and whether it passed the final check
  builds/<id>.json     one build in full, with its pictures
  files/<id>.json      its files as text to copy or save: the PoB file, and the in-game .build file beside it

A build's words, status and files come from the records database (tools/builds.py). A dev file under builds/ that no build names is
shown too, with what PoB and its receipt say. Unlike the page build_view.py makes, a build without a valid receipt is written, marked.
These files are only for the page: nothing else may take them for the source.

Usage:
  python tools/build_data.py                 every build whose file, entry or receipt changed
  python tools/build_data.py <build.xml>     the build of this file
  python tools/build_data.py --all           every build again
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_stages  # noqa: E402
import build_view as bv  # noqa: E402
import builds  # noqa: E402
import paths  # noqa: E402
import receipt  # noqa: E402
import records  # noqa: E402
import share_code  # noqa: E402
import sources  # noqa: E402

FORMAT = 4
NOTE = "Each build's main version: Path of Building's Full DPS, or the average over a whole boss fight where that differs. About 7 million kills a fully juiced map boss in 10 seconds."
amount = records.amount
PLAIN = (("it has no receipt", "it hasn't been through the final check"),
         ("the file changed", "the build changed after its final check"),
         ("its receipt was made with another PoB version", "it was last checked with an older version of Path of Building"),
         ("its receipt can't be used", "its final check can't be read"))
# What the owner reads for a line the final check leaves unproven, by the start of its id: how sure it is, and a sentence.
# "open": nobody has tested it. "text": the game's text says so and PoB can't read it. "upkeep": true for part of the fight.
# A build's own "leans" goes before these. No wording of the check itself may reach the page.
LEANS = {
    "condition:conditionenemyshocked": ("upkeep", "The boss is Shocked."),
    "condition:conditionenemyignited": ("upkeep", "The boss is Ignited."),
    "condition:conditionenemyarmourbroken": ("upkeep", "The boss's armour is broken."),
    "condition:multiplierwitheredstackcount": ("upkeep", "The boss carries {n} stacks of Withered."),
    "condition:demonformstacks": ("upkeep", "Demon Form has built up {n} stacks."),
    "condition:usefrenzycharges": ("upkeep", "You have Frenzy Charges for every attack."),
    "condition:usepowercharges": ("upkeep", "You have Power Charges for every attack."),
    "condition:multiplierrage": ("upkeep", "Your Rage stays at {n}."),
    "condition:conditiontriggeredskillrecently": ("text", "Something in the build triggers a skill every few seconds."),
    "condition:sigilofpowerstages": ("open", "Sigil of Power keeps its full strength after your weapons swap back. The game's text supports it."),
    "custom-modifier:skills-have-1-to-limit": ("text", "Your curses can lay one more area, as the jewel Pale Sovereign's Demand says. Path of Building leaves that out."),
}
FAILS = {"mana:life": "Life runs out during a long fight.", "mana": "Mana runs out in a boss fight.", "boss-time": "A boss takes too long to kill.",
         "button": "It needs a button whose job isn't settled.", "custom-modifier": "Part of the numbers couldn't be traced to anything in the build.",
         "not-in-build": "Part of the numbers couldn't be traced to anything in the build.", "reward-twice": "A campaign reward is counted twice.",
         "detour": "The passive tree spends points on a detour.", "idle-passive": "Some passives do nothing for the build.",
         "weapon-sets": "The weapon sets have free passive points left.", "full-dps-sets": "The damage adds up two weapon sets, and only one is out at a time.",
         "owned-better": "You own a better item for a slot.", "respec-order": "The refund on the way takes attributes from worn gear.",
         "points": "The passive tree uses more points than the level gives.", "level": "Some gear or a skill needs a higher level.",
         "class": "Something in it can't be used by this class.", "attribute": "Some gear or skills need more Strength, Dexterity or Intelligence.",
         "blocked-support": "A support gem doesn't work with its skill.", "full-dps": "Its damage isn't counted properly.",
         "chaos-resistance": "Chaos resistance is too low."}


def folder() -> Path:
    return paths.private("build-gallery")


def write(path: Path, data: dict) -> None:
    """The page may read at any moment, so a file is swapped in whole."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(f"{path.name}.{os.getpid()}.new")
    new.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(new, path)


def home() -> Path:
    """The private folder, which the paths of a build's files start from."""
    return paths.data_dir()


def entries() -> list[dict]:
    """Every build with a file, as its page wants it, then one for every dev file no build names."""
    known, states = builds.entries(), builds.newest("build_status")
    named, more, shown = {f["path"] for b in known for f in b["files"]}, [], []
    taken = {b["id"] for b in known}
    for b in known:
        if not b["files"] or b.get("left_out"):
            continue
        s = states.get(b["id"]) or {}
        if s.get("status") in ("playing", "picked"):
            b["yours"] = True
        if s.get("status") in builds.OVER:
            b["dropped"] = s["why"]
        if gone := {m["loadout"]: m["holds"].partition(": ")[2] for m in builds.numbers(b) if m["holds"].startswith("WITHDRAWN")}:
            b["withdrawn"] = gone
        shown.append(b)
    for path in sorted((home() / "builds").glob("*/*/*dev.xml")):
        name, at = re.sub(r"\s*-\s*dev$", "", path.stem), path.relative_to(home()).as_posix()
        if at not in named and bv.slug(name) not in taken:
            more.append({"id": bv.slug(name), "name": name, "files": [{"path": at}]})
    return [*shown, *more]


def lean(finding: dict, own: dict) -> dict:
    """One thing the numbers rest on, for a player: kind, what has to be true, and the share of the damage left without it."""
    kind = finding["id"].split("@")[0]
    out = {"kind": "open", "loadout": finding["loadout"]}
    if mine := own.get(kind):
        out |= mine
    elif kind in LEANS:
        what = LEANS[kind]
        n = re.search(r"is set to (\d+)", finding["what"])
        out |= {"kind": what[0], "about": what[1].replace("at {n}", "at its maximum" if n and int(n[1]) >= 90 else "at {n}").format(n=n[1] if n else "several")}
    elif times := re.match(r"(.+?) is counted ([\d.]+) times over", finding["what"]):
        out["about"] = f"{times[1]} hits about {float(times[2]):.2g} times for each time Path of Building counts it."
    elif finding["id"].startswith("custom-modifier"):
        out["about"] = f"The build really gives \u201c{finding['what'].split(': ', 1)[-1].split('; ')[0]}\u201d, which Path of Building leaves out."
    else:
        out["about"] = "One part of the build works the way we read it."
    if loss := (finding.get("rests") or {}).get("dps"):
        out["left"] = round(1 + loss, 4)
    return out


def failure(finding: dict) -> str:
    whole = finding["id"].split("@")[0]
    return FAILS.get(whole) or FAILS.get(whole.split(":")[0]) or "One of the smaller checks failed."


def state(path: Path, own: dict | None = None) -> dict:
    """What a file's final check says, for the page: state, why in plain words, and the receipt it rests on."""
    why = receipt.problem(path)
    try:
        body = receipt.read(receipt.beside(path))
    except (OSError, ValueError):
        body = None
    out = {"receipt": body["id"], "made": body["made"]} if body else {}
    if why.startswith("its receipt lists failed checks"):
        failed = [failure(f) for f in body["findings"] if f["level"] == "fail" and not f.get("reason")]
        return {**out, "state": "failed", "why": "it didn't pass the final check", "faults": list(dict.fromkeys(failed)), "rests": rests(body, own)}
    if why:
        return {**out, "state": "unchecked", "why": next((new for old, new in PLAIN if why.startswith(old)), why)}
    found = rests(body, own)
    return {**out, "state": "conditional", "rests": found} if found else {**out, "state": "passed"}


def rests(body: dict, own: dict | None) -> list[dict]:
    return [lean(f, own or {}) for f in sources.leans_on(body["findings"])]


def for_version(check: dict, loadout: str, headline: float, main: bool) -> dict:
    """The check of one version: only its own lines, with the damage if each is true and if it isn't."""
    out, found = {k: v for k, v in check.items() if k != "rests"}, {}
    for r in check.get("rests", []):
        if r["loadout"] not in ("", loadout):
            continue
        no = r["without"] if main and "without" in r else headline * r["left"] if "left" in r else None
        found[r["about"]] = {"kind": r["kind"], "about": r["about"], **({"yes": headline, "no": no} if no else {})}
    if found:
        out["rests"] = sorted(found.values(), key=lambda r: (["open", "text", "upkeep"].index(r["kind"]), r.get("no", 0)))
    return out


def lowest(check: dict, headline: float, typed) -> list | None:
    """The damage left when what nobody has tested turns out false, and in which case."""
    if typed:
        return typed
    left, untested = 1.0, [r for r in check.get("rests", []) if r["kind"] == "open" and "no" in r]
    for r in untested:
        left *= r["no"] / headline
    if not untested or left > 0.97:
        return None
    return [headline * left, "the untested part fails" if len(untested) == 1 else "every untested part fails"]


def card(build: dict, checks: list[dict], measured: dict[str, dict]) -> dict:
    """What the list shows of a build, without opening it."""
    versions = []
    for k, (v, check) in enumerate(zip(build["v"], checks)):
        s, facts = v["st"], v["facts"]
        typed = facts.get("Average on a boss") or facts.get("First minute on a boss")
        average = amount(typed)
        if k == build["main"] and "boss" in build:
            average = build["boss"] if isinstance(build["boss"], (int, float)) else None
        speed = amount(facts.get("Travel speed"))
        shown = {"name": v["name"], "lvl": v["lvl"], "dps": s["dps"], "ehp": s["ehp"], "rarity": s["rarity"],
                 "res": [s["fire_res"], s["cold_res"], s["lightning_res"], s["chaos_res"]], "state": check["state"],
                 "early": build_stages.early(v["title"], v["lvl"]),
                 "speed": speed or (measured.get(v["title"]) or {}).get("travel_speed")}
        if average:
            shown["boss"] = average
        if "estimate" in str(typed):
            shown["est"] = 1
        headline = average or s["dps"]
        checks[k] = check = for_version(check, v["title"], headline, k == build["main"])
        if low := lowest(check, headline, build.get("low") if k == build["main"] else None):
            shown["low"] = low
        versions.append(shown)
    main = build["v"][build["main"]]
    # supports alone boost a skill an item gives, so the picture comes from the next group with a skill gem
    groups = sorted(main["groups"], key=lambda g: not (g.get("f") or g.get("m")))
    skill = next((gem[0] for g in groups for gem in g["g"] if not (len(gem) > 3 and gem[3])), "")
    out = {k: build[k] for k in ("id", "name", "cls", "sub", "art", "c", "d", "ac", "buttons", "yours", "making", "dropped", "fault") if build.get(k)}
    worst = checks[build["main"]]
    out["classes"] = sorted({x for v in build["v"] for x in (v["cls"], v["asc"]) if x})
    out |= {"main": build["main"], "v": versions, "skill": skill, "check": {k: worst[k] for k in ("state", "why", "receipt", "made") if k in worst}}
    if isinstance(build.get("boss"), str):
        out["boss_words"] = build["boss"]
    return out


def make(entry: dict, home: Path, art) -> tuple[dict, dict]:
    """One build: its card and its own file."""
    page, versions, checks, measured = bv.Page(art), [], [], {}
    for f in entry["files"]:
        path = (home / f["path"]).resolve()
        check = state(path, entry.get("leans"))
        if check["state"] in ("unchecked", "failed") and entry.get("unchecked"):
            check["why"] = entry["unchecked"]
        got = page.add(f, bv.read_file(f, home))
        for v in got:
            v["pob"] = path.name  # the file its code is copied from
        versions += got
        gone = entry.get("withdrawn", {})
        checks += [{**check, "state": "unchecked", "why": f"these numbers were taken back. {gone[v['title']]}"} if v["title"] in gone else check for v in got]
        if receipt.beside(path).exists():
            body = json.loads(receipt.beside(path).read_text(encoding="utf-8"))
            measured |= {x["loadout"]: x for x in body.get("loadouts", [])} if check["state"] != "unchecked" else {}
        for v in got:   # PoB's damage doesn't have everything in it: the average with the rest leads, unless one was written down
            said = (measured.get(v["title"]) or {}).get("played_out") or {}
            if said.get("leaves_out") and not v["facts"].get("Average on a boss"):
                v["facts"]["Average on a boss"] = (f"{builds.short(said['likely'])}, {builds.short(said['low'])} to {builds.short(said['high'])} by what isn't known. "
                                                   f"An estimate with {' and '.join(said['leaves_out'])}, which Path of Building leaves out")
    build = {**bv.one_build(entry, versions), "checks": checks}
    shown = card(build, checks, measured)
    for k in ("unchecked", "leans", "low", "withdrawn"):
        build.pop(k, None)
    if shown["skill"]:
        shown["pic"] = page.images.get(page.image(shown["skill"]), "")
    full = {"format": FORMAT, "build": build, "items": page.items, "nodes": page.nodes, "gems": page.gems, "said": page.said, "img": page.images}
    return shown, full


def takeaway(entry: dict, home: Path) -> list[dict]:
    """The files the owner can take from the page, packed the way a PoB share code is."""
    found, seen = [], set()
    for f in entry["files"]:
        path = (home / f["path"]).resolve()
        for kind, one in (("pob", path), *(("game", p) for p in sorted(path.parent.glob("*.build")))):
            if one not in seen and one.exists():
                seen.add(one)
                found.append({"kind": kind, "name": one.name, "code": share_code.encode(one.read_text(encoding="utf-8"))})
    return sorted(found, key=lambda x: x["kind"] != "pob")


def mark(entry: dict, home: Path) -> str:
    """Changes when anything the page shows of this build may have changed."""
    h = hashlib.sha256(json.dumps([FORMAT, entry, receipt.pob_pin()], sort_keys=True).encode())
    for f in entry["files"]:
        path = home / f["path"]
        for p in (path, receipt.beside(path), *sorted(path.parent.glob("*.build")), *bv.ASKS, Path(bv.__file__), Path(__file__)):
            h.update(p.read_bytes() if p.exists() else b"none")
    return h.hexdigest()[:16]


def least() -> dict[str, float]:
    """The owner's minimums for a best-gear build, by the page's names for them. The newest row of each counts."""
    names = {"damage": "damage", "effective life": "life", "travel speed": "speed", "item rarity": "rarity", "fire, cold and lightning resistance": "resistance"}
    found = builds.asked("select what, least from owner_bar where gear is null or gear = 'best gear' order by at, save, line")
    return {names[r["what"]]: r["least"] for r in found if r["what"] in names}


def refresh(file: Path | None = None, everything: bool = False, art: bool = True, only: str | None = None) -> list[str]:
    """Write what changed, or the build of one file or with one id. Returns the ids written."""
    listed, data = entries(), folder() / "data"
    if not listed:
        return []
    index = data / "index.json"
    old = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    if old.get("format") != FORMAT:
        old = {}
    had = {b["id"]: b for b in old.get("builds", [])}
    want = [b for b in listed if (not file or any((home() / f["path"]).resolve() == file.resolve() for f in b["files"])) and only in (None, b["id"])]
    with ThreadPoolExecutor(8) as pool:
        marks = dict(zip([b["id"] for b in want], pool.map(lambda b: mark(b, home()), want)))
    todo = [b for b in want if everything or had.get(b["id"], {}).get("mark") != marks[b["id"]] or not (data / "builds" / f"{b['id']}.json").exists()]
    whole = []
    for b in todo:      # a file moved away must not keep the other builds from being written
        here = [f for f in b["files"] if (home() / f["path"]).exists()]
        if len(here) < len(b["files"]):
            gone = ", ".join(f["path"] for f in b["files"] if f not in here)
            print(f"{b['id']}: {gone} isn't there any more" + ("" if here else ", so the page keeps what it had") + "; tools/builds.py says where its files are", file=sys.stderr)
        if here or not b["files"]:
            whole.append({**b, "files": here})
    todo = whole
    pictures = bv.Art() if art and todo else None
    with ThreadPoolExecutor(3) as pool:  # PoB works beside itself; the game database doesn't, so the rest is one at a time
        list(pool.map(lambda f: bv.read_file(f, home()), [f for b in todo for f in b["files"]]))
    for entry in todo:
        shown, full = make(entry, home(), pictures)
        take = takeaway(entry, home())
        write(data / "files" / f"{entry['id']}.json", {"format": FORMAT, "files": take})
        write(data / "builds" / f"{entry['id']}.json", {**full, "has": [[x["kind"], x["name"]] for x in take]})
        had[entry["id"]] = {**shown, "mark": marks[entry["id"]]}
    # read again: another session may have written its own build meanwhile
    now = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    if now.get("format") == FORMAT:
        had = {**{b["id"]: b for b in now["builds"]}, **{b["id"]: had[b["id"]] for b in todo}}
    order = [b["id"] for b in listed]
    if todo or [b["id"] for b in now.get("builds", [])] != order or now.get("note") != NOTE or now.get("least") != least():
        write(index, {"format": FORMAT, "note": NOTE, "least": least(), "builds": [had[i] for i in order if i in had]})
    return [b["id"] for b in todo]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", nargs="?", type=Path, help="only the build of this PoB file")
    ap.add_argument("--all", action="store_true", help="write every build again")
    a = ap.parse_args()
    done = refresh(a.file, a.all)
    print(f"{len(done)} build(s) written" + (": " + ", ".join(done) if done else ", nothing had changed"))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
