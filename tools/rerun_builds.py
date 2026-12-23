#!/usr/bin/env python3
"""Run the example builds, and your own when they are here, through Path of Building again and list what moved over 1%.

  python tools/rerun_builds.py                          the builds in examples/, and yours in your private folder's builds/
  python tools/rerun_builds.py --mine "<folder>"        your builds are in this folder instead (--mine none: only the examples)
  python tools/rerun_builds.py --only "toad"            only builds whose path holds these words
  python tools/rerun_builds.py --save                   also keep today's numbers as the ones to compare with next time

Use it after a new PoB version, a patch or a change to tools/pob/server.lua. A number that moved in a file nobody touched means
PoB or our tools changed. A file that was saved again since is told apart, because its author may have meant it.

Kept numbers: examples/numbers.jsonl for the examples; for your builds build-numbers.jsonl beside your builds folder, never in
Git, where --save only adds rows, so older numbers stay. Builds are only read. Folders called archive are left out.
Exit code 1 when an untouched build moved or couldn't be opened. These are PoB results, not game measurements.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

EXAMPLES = paths.ROOT / "examples"
SHARES = ("dps", "ehp", "life", "es", "mana", "mana_regen", "mana_cost_ps", "speed", "crit", "rarity", "spirit")   # judged by their share
AMOUNTS = ("fire_res", "cold_res", "lightning_res", "chaos_res")   # in percent already: judged by the difference
MOST = 1.0


def measure(path: Path) -> dict[str, dict]:
    """Every loadout's numbers, by its name ("" when the build has one without a name)."""
    with Pob() as pob:
        first, commit, names = pob.load(path), pob.commit[:12], pob.loadouts()
        out = {}
        for name in names or [""]:
            base = (pob.loadout(name) if name and len(names) > 1 else first)["base"]
            out[name] = {"pob": commit, "numbers": {k: round(base[k], 4) for k in SHARES + AMOUNTS}}
        return out


def moved(old: dict, new: dict) -> list[str]:
    """What differs by more than 1%, or for resistances by more than one point."""
    out = []
    for k in SHARES + AMOUNTS:
        if k not in old:
            continue
        a, b = old[k], new[k]
        gap = abs(b - a) if k in AMOUNTS else 100 * abs(b - a) / abs(a) if a else 100.0 * (b != a)
        if gap > MOST:
            out.append(f"{k} {a:,.4g} to {b:,.4g}" if abs(a) < 1000 > abs(b) else f"{k} {a:,.0f} to {b:,.0f}")
            if k not in AMOUNTS and a:
                out[-1] += f" ({100 * (b / a - 1):+.1f}%)"
    return out


def kept(path: Path) -> dict[tuple[str, str], dict]:
    """The last saved row of each loadout."""
    rows = [json.loads(line) for part in paths.parts(path) for line in part.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {(r["file"], r["loadout"]): r for r in sorted(rows, key=lambda r: r["at"])}


def rerun(folder: Path, store: Path, files: list[Path]) -> tuple[list[dict], list[dict], list[str]]:
    """Today's rows, what moved, and the files that couldn't be opened."""
    old, now = kept(store), dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    rows, changes, broken = [], [], []

    def one(path: Path):
        try:
            return measure(path)
        except (PobError, OSError, ValueError) as e:
            return f"{path.relative_to(folder).as_posix()}: {e}"

    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for path, found in zip(files, pool.map(one, files)):
            if isinstance(found, str):
                broken.append(found)
                continue
            name, sha = path.relative_to(folder).as_posix(), hashlib.sha1(path.read_bytes()).hexdigest()[:12]
            for loadout, got in found.items():
                was = old.get((name, loadout))
                rows.append({"at": now, "file": name, "loadout": loadout, "sha1": sha, **got})
                diff = moved(was["numbers"], got["numbers"]) if was else []
                changes.append({"file": name, "loadout": loadout, "state": "new" if not was else "same" if not diff else "moved" if was["sha1"] == sha else "saved again",
                                "what": diff, "pob": [was["pob"], got["pob"]] if was else None, "since": was["at"][:10] if was else None})
            for (file, loadout) in old:
                if file == name and loadout not in found:
                    changes.append({"file": name, "loadout": loadout, "state": "gone", "what": [], "pob": None, "since": old[file, loadout]["at"][:10]})
    return rows, changes, broken


def report(title: str, changes: list[dict], broken: list[str]) -> None:
    count = {s: sum(c["state"] == s for c in changes) for s in ("same", "moved", "saved again", "new", "gone")}
    print(f"{title}: {len(changes)} loadouts. {count['same']} within {MOST:g}%, {count['moved']} moved in untouched files, {count['saved again']} moved in files saved again since, "
          f"{count['new']} without earlier numbers, {count['gone']} gone, {len(broken)} files failed.")
    for state, words in (("moved", "MOVED"), ("saved again", "saved again"), ("gone", "gone")):
        for c in (c for c in changes if c["state"] == state):
            versions = f", PoB {c['pob'][0]} to {c['pob'][1]}" if c["pob"] and c["pob"][0] != c["pob"][1] else ""
            print(f"  {words}: {c['file']}, {c['loadout'] or 'its one loadout'} (since {c['since']}{versions}){': ' if c['what'] else ''}{'; '.join(c['what'])}")
    for line in broken:
        print(f"  FAILED: {line}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mine", metavar="FOLDER", help="where your own builds are (default: builds/ in your private folder)")
    p.add_argument("--only", metavar="WORDS")
    p.add_argument("--save", action="store_true")
    a = p.parse_args()
    mine = None if a.mine == "none" else Path(a.mine) if a.mine else paths.private("builds")
    if a.mine and mine and not mine.is_dir():
        p.error(f"there is no folder {mine}")
    if mine and mine.resolve().is_relative_to(EXAMPLES):
        p.error("those are the examples: your builds stay out of Git")
    bad = 0
    for title, folder, store in (("Examples", EXAMPLES, EXAMPLES / "numbers.jsonl"), ("Your builds", mine, mine and mine.parent / "build-numbers.jsonl")):
        files = [] if folder is None or not folder.is_dir() else sorted(
            f for f in folder.rglob("*.xml") if "archive" not in {x.lower() for x in f.relative_to(folder).parts} and (not a.only or a.only.lower() in f.as_posix().lower()))
        if not files:
            print(f"{title}: none here" + (f" that match '{a.only}'" if a.only else "") + ".")
            continue
        rows, changes, broken = rerun(folder, store, files)
        report(title, changes, broken)
        bad += len(broken) + sum(c["state"] == "moved" for c in changes)
        if a.save:
            text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
            if folder == EXAMPLES:   # Git keeps the older ones; builds left out this time keep their rows
                rest = [r for k, r in kept(store).items() if k not in {(r["file"], r["loadout"]) for r in rows} and (EXAMPLES / k[0]).exists() and r["file"] not in {x["file"] for x in rows}]
                store.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rest) + text, encoding="utf-8")
            else:
                with paths.adding(store).open("a", encoding="utf-8") as f:
                    f.write(text)
            print(f"  saved {len(rows)} rows in {store if folder == EXAMPLES else paths.adding(store)}")
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
