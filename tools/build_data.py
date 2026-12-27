#!/usr/bin/env python3
"""Write the data behind the owner's builds page, which reads it live from the private folder.

The page holds no builds itself, so nobody updates it by hand: `python tools/task.py finish build` calls refresh() for the
build it checked. What it writes, under build-gallery/data/ in the private folder:

  index.json           a card per build: name, class, numbers of each version, buttons, and whether it passed the final check
  builds/<id>.json     one build in full, with its pictures
  files/<id>.json      its files as text to copy or save: the PoB file, and the in-game .build file beside it
  trees/<version>.json the passive tree

A build comes from its entry in build-gallery/gallery.json (`python tools/build_view.py --help` prints the format). A dev file
under builds/ that no entry names is shown too, with what PoB and its receipt say; "leave_out" in gallery.json, a file path and
a reason each, keeps one off the page. Unlike the page build_view.py makes, a build without a valid receipt is written, marked.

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
import build_view as bv  # noqa: E402
import paths  # noqa: E402
import receipt  # noqa: E402
import share_code  # noqa: E402
import sources  # noqa: E402

FORMAT = 4
PLAIN = (("it has no receipt", "it hasn't been through the final check"),
         ("the file changed", "the build changed after its final check"),
         ("its receipt was made with another PoB version", "it was last checked with an older version of Path of Building"),
         ("its receipt can't be used", "its final check can't be read"))
# What the owner reads for a line the final check leaves unproven, by the start of its id: how sure it is, and a sentence.
# "open": nobody has tested it. "text": the game's text says so and PoB can't read it. "upkeep": true for part of the fight.
# An entry's own "leans" in gallery.json goes before these. No wording of the check itself may reach the page.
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
         "points": "The passive tree uses more points than the level gives.", "level": "Some gear needs a higher level.",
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


def entries(gallery: dict, home: Path) -> list[dict]:
    """The gallery's entries, then one for every dev file none of them names."""
    named = {os.path.normpath(home / f["path"]) for b in gallery["builds"] for f in b["files"]}
    named |= {os.path.normpath(home / f) for f in gallery.get("leave_out", {})}
    taken, more = {b["id"] for b in gallery["builds"]}, []
    for path in sorted((home.parent / "builds").glob("*/*/*dev.xml")):
        name = re.sub(r"\s*-\s*dev$", "", path.stem)
        if os.path.normpath(path) not in named and bv.slug(name) not in taken:
            more.append({"id": bv.slug(name), "name": name, "files": [{"path": os.path.relpath(path, home)}]})
    return [*gallery["builds"], *more]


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


def amount(text) -> float | None:
    """The first number in a typed fact: '25.1M, estimate' is 25,100,000 and '10.3 m/s' is 10.3."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*([Mk]?)", str(text or ""))
    return float(m[1]) * {"M": 1e6, "k": 1e3, "": 1}[m[2]] if m else None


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
    skill = next((g["g"][0][0] for g in main["groups"] if g.get("f") or g.get("m")), "")
    out = {k: build[k] for k in ("id", "name", "cls", "sub", "art", "c", "d", "ac", "buttons", "yours", "dropped", "fault") if build.get(k)}
    worst = checks[build["main"]]
    out["classes"] = sorted({x for v in build["v"] for x in (v["cls"], v["asc"]) if x})
    out |= {"main": build["main"], "v": versions, "skill": skill, "check": {k: worst[k] for k in ("state", "why", "receipt", "made") if k in worst}}
    if isinstance(build.get("boss"), str):
        out["boss_words"] = build["boss"]
    return out


def make(entry: dict, home: Path, art) -> tuple[dict, dict, dict]:
    """One build: its card, its own file, and the trees it needs."""
    page, versions, checks, measured = bv.Page(art), [], [], {}
    for f in entry["files"]:
        path = (home / f["path"]).resolve()
        check = state(path, entry.get("leans"))
        if check["state"] in ("unchecked", "failed") and entry.get("unchecked"):
            check["why"] = entry["unchecked"]
        got = page.add(f, bv.read_file(f, home))
        versions += got
        checks += [check] * len(got)
        if receipt.beside(path).exists():
            body = json.loads(receipt.beside(path).read_text(encoding="utf-8"))
            measured |= {x["loadout"]: x for x in body.get("loadouts", [])} if check["state"] != "unchecked" else {}
    build = {**bv.one_build(entry, versions), "checks": checks}
    shown = card(build, checks, measured)
    for k in ("unchecked", "leans", "low"):
        build.pop(k, None)
    if shown["skill"]:
        shown["pic"] = page.images.get(page.image(shown["skill"]), "")
    full = {"format": FORMAT, "build": build, "items": page.items, "nodes": page.nodes, "gems": page.gems, "said": page.said, "img": page.images}
    return shown, full, page.trees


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


def refresh(file: Path | None = None, everything: bool = False, art: bool = True) -> list[str]:
    """Write what changed, or the build of one file. Returns the ids written."""
    home = folder()
    source = home / "gallery.json"
    if not source.exists():
        return []
    gallery, data = json.loads(source.read_text(encoding="utf-8")), home / "data"
    listed = entries(gallery, home)
    index = data / "index.json"
    old = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    if old.get("format") != FORMAT:
        old = {}
    had = {b["id"]: b for b in old.get("builds", [])}
    want = listed
    if file:
        want = [b for b in listed if any((home / f["path"]).resolve() == file.resolve() for f in b["files"])]
    with ThreadPoolExecutor(8) as pool:
        marks = dict(zip([b["id"] for b in want], pool.map(lambda b: mark(b, home), want)))
    todo = [b for b in want if everything or had.get(b["id"], {}).get("mark") != marks[b["id"]] or not (data / "builds" / f"{b['id']}.json").exists()]
    pictures = bv.Art() if art and todo else None
    trees: dict[str, dict] = {}
    with ThreadPoolExecutor(3) as pool:  # PoB works beside itself; the game database doesn't, so the rest is one at a time
        list(pool.map(lambda f: bv.read_file(f, home), [f for b in todo for f in b["files"]]))
    for entry in todo:
        shown, full, more = make(entry, home, pictures)
        take = takeaway(entry, home)
        write(data / "files" / f"{entry['id']}.json", {"format": FORMAT, "files": take})
        write(data / "builds" / f"{entry['id']}.json", {**full, "has": [[x["kind"], x["name"]] for x in take]})
        had[entry["id"]] = {**shown, "mark": marks[entry["id"]]}
        trees |= more
    for version, tree in trees.items():
        if not (data / "trees" / f"{version}.json").exists() or everything:
            write(data / "trees" / f"{version}.json", tree)
    # read again: another session may have written its own build meanwhile
    now = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    if now.get("format") == FORMAT:
        had = {**{b["id"]: b for b in now["builds"]}, **{b["id"]: had[b["id"]] for b in todo}}
    order = [b["id"] for b in listed]
    if todo or [b["id"] for b in now.get("builds", [])] != order or now.get("note") != gallery.get("note"):
        write(index, {"format": FORMAT, "note": gallery.get("note", ""), "builds": [had[i] for i in order if i in had]})
    return [b["id"] for b in todo]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", nargs="?", type=Path, help="only the build of this PoB file")
    ap.add_argument("--all", action="store_true", help="write every build again")
    a = ap.parse_args()
    if not (folder() / "gallery.json").exists():
        raise SystemExit(f"no builds page here: {paths.shown(folder() / 'gallery.json')} doesn't exist (python tools/build_view.py --help prints its format)")
    done = refresh(a.file, a.all)
    print(f"{len(done)} build(s) written" + (": " + ", ".join(done) if done else ", nothing had changed"))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
