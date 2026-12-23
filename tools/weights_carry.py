#!/usr/bin/env python3
"""Keep the saved PoB results useful after a patch: measure a sample on both versions, and let only the passives that still match count.

  python tools/weights_carry.py                         from the version most saved results have to the pinned one, and keep the outcome
  python tools/weights_carry.py --to <commit> --dry-run  what a newer PoB would change, before the pin moves
  python tools/weights_carry.py --from <commit> --builds "<folder>" --most 12 --loadouts 1

The sample: every passive in the saved results, tried alone on each build in examples/ and your private builds folder, once with the
old PoB and once with the new. Most saved results come from builds that no longer exist as files, so this compares the versions, not
the old rows one by one. The outcome is one line in vendor/pob-carried.jsonl; no saved result is changed or removed.

  matches   within half a point or a tenth of its size on every build: its old results count as if new
  silent    did nothing on any build of the sample and its text is the same: its old results count for half (a path goes by its goal)
  old       differs on a build, has other text, or is gone: kept, shown as old, never used for an estimate

Run it after a PoB update or a game patch, before the next tree. Until then every result of the old version is left out.
"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import json
import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402

GAME_VERSION = "1.0.0c"     # the game version the saved results are measured for; a new patch moves it (governance/new-patch.md)
RECORD = paths.ROOT / "vendor" / "pob-carried.jsonl"
LOCK = paths.ROOT / "vendor" / "pob-poe2.lock"
POINTS, SHARE = 0.5, 0.1     # two versions agree within half a percentage point, or a tenth of the effect


# ---------------------------------------------------------------- which saved results count


@functools.lru_cache(maxsize=None)
def now() -> str:
    """The pinned PoB, as the saved results name it."""
    return json.loads(LOCK.read_text(encoding="utf-8"))["commit"][:12]


@functools.lru_cache(maxsize=None)
def carried() -> list[dict]:
    if not RECORD.exists():
        return []
    rows = [json.loads(x) for x in RECORD.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r | {"old": set(r["old"]), "silent": set(r["silent"])} for r in rows]


def version(row: dict, game: str = GAME_VERSION) -> tuple[str, str]:
    """(PoB, game) a saved result was measured on. A summed-up row names no PoB, so it goes by its game version."""
    return row.get("pob_commit") or ("" if row["game_version"] != game else now()), row["game_version"]


def passives(row: dict) -> set[str]:
    """The passives a result stands or falls with. A list of passives that added nothing is judged one by one instead."""
    return set() if row.get("method") == "add-node-zero" else {str(row["key"]), *map(str, row.get("nodes", []))}


def weight(row: dict, game: str = GAME_VERSION, links: list[dict] | None = None) -> float:
    """How far a saved result counts today: 1, 0.5 for each step in which its passives were silent, 0 when it is old.

    game: the game version the tools are on. A newer version needs a link from the row's version, step by step, to today's."""
    at, today = version(row, game), (now(), game)
    links = carried() if links is None else links
    if at == today:
        return 1.0
    names = passives(row)
    out, seen = 1.0, set()
    while at != today:
        seen.add(at)
        step = next((x for x in reversed(links) if x["from"]["game_version"] == at[1] and at[0] in ("", x["from"]["pob_commit"])
                     and (x["to"]["pob_commit"], x["to"]["game_version"]) not in seen), None)
        if step is None or names & step["old"]:
            return 0.0
        out *= 0.5 if row["key"] in step["silent"] else 1.0   # the passives on the way there are often silent travel
        at = step["to"]["pob_commit"], step["to"]["game_version"]
    return out


# ---------------------------------------------------------------- comparing two versions


def agree(a: float, b: float) -> bool:
    return abs(a - b) <= max(POINTS, SHARE * max(abs(a), abs(b)))


def sort_out(before: list[dict[str, tuple]], after: list[dict[str, tuple]], text_before: dict[str, str], text_after: dict[str, str],
             wanted: set[str]) -> dict:
    """before, after: per build of the sample, passive -> (% DPS, % eHP). Which passives match, are silent, or are old, and why."""
    matches, silent, old = [], [], {}
    for n in sorted(wanted, key=int):
        pairs = [(a[n], b[n]) for a, b in zip(before, after) if n in a and n in b]
        if n not in text_after:
            old[n] = "gone"
        elif text_before.get(n) != text_after[n]:
            old[n] = "other text"
        elif bad := next(((a, b) for a, b in pairs if not all(map(agree, a, b))), None):
            old[n] = f"{bad[0][0]:+.1f}% DPS and {bad[0][1]:+.1f}% life became {bad[1][0]:+.1f}% and {bad[1][1]:+.1f}%"
        elif any(any(a) or any(b) for a, b in pairs):
            matches.append(n)
        else:
            silent.append(n)
    return {"matches": matches, "silent": silent, "old": old}


def measured(folder: Path, build: Path, loadout: str | None, wanted: set[str]) -> dict[str, tuple]:
    """What each wanted passive does to this build alone: added when it isn't taken, given back when it is."""
    from pob_headless import Pob
    from tree_weights import pct
    with Pob(folder=folder) as pob:
        info = pob.load(build)
        if loadout:
            info = pob.loadout(loadout)
        base, have = info["base"], {str(n["id"]) for n in pob.view()["nodes"]}
        out = {}
        for n in sorted(wanted, key=int):
            m = pob.eval(remove=[int(n)]) if n in have else pob.eval(add=[int(n)])
            a, b = (base, m) if n in have else (m, base)
            out[n] = pct(a["dps"], b["dps"]), pct(a["ehp"], b["ehp"])
        return out


def texts(folder: Path) -> dict[str, str]:
    """Each passive's words in this PoB's newest tree, with what its choices and other classes make of it."""
    import lua_table
    newest = max((folder / "src" / "TreeData").glob("[0-9]*/tree.lua"), key=lambda p: [int(x) for x in p.parent.name.split("_")])
    nodes = lua_table.loads(newest.read_text(encoding="utf-8"))["nodes"]
    return {str(i): json.dumps([n.get("stats"), n.get("options")], sort_keys=True, default=str) for i, n in nodes.items() if isinstance(n, dict)}


def sample(folder: Path | None, most: int, each: int) -> list[tuple[Path, str | None]]:
    """(build, loadout): the examples and your builds, the last loadouts of each."""
    from pob_headless import Pob
    files = [p for root in (paths.ROOT / "examples", folder) if root and root.is_dir() for p in sorted(root.rglob("*.xml"))
             if "archive" not in {x.lower() for x in p.relative_to(root).parts}][:most]
    out = []
    with Pob() as pob:
        for p in files:
            pob.load(p)
            names = pob.loadouts()
            out += [(p, n) for n in names[-each:]] if len(names) > 1 else [(p, None)]
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="old", metavar="COMMIT"); p.add_argument("--from-game", metavar="VERSION")
    p.add_argument("--to", metavar="COMMIT"); p.add_argument("--builds", type=Path)
    p.add_argument("--most", type=int, default=12, help="builds in the sample (default 12)")
    p.add_argument("--loadouts", type=int, default=1, help="loadouts of each build, the last ones (default 1)")
    p.add_argument("--dry-run", action="store_true", help="keep nothing")
    a = p.parse_args()
    import pob_headless
    import tree_weights
    game, rows = GAME_VERSION, tree_weights.read_ledger()
    out_of_date = Counter(version(r, game) for r in rows if not weight(r, game) or a.old or a.to)
    if a.old:
        out_of_date = Counter({v: n for v, n in out_of_date.items() if v[0] and (v[0].startswith(a.old) or a.old.startswith(v[0]))})
    if a.from_game:
        out_of_date = Counter({v: n for v, n in out_of_date.items() if v[1] == a.from_game})
    if a.to and a.to[:12] != now() and not a.dry_run:
        p.error("--to another version than the pinned one is a look ahead: add --dry-run")
    if not out_of_date:
        print(f"Nothing to do: all {len(rows):,} saved results are on today's version or were compared with it.")
        return 0
    (old, old_game), n = out_of_date.most_common(1)[0]
    if not old:
        p.error(f"the {n:,} results from {old_game} name no PoB version: give it with --from <commit>")
    wanted = {str(k) for r in rows for k in (r["key"], *r.get("nodes", [])) if str(k).isdigit()}
    homes = pob_headless.checkout(old), pob_headless.checkout(a.to or pob_headless.pinned_commit())
    mine = a.builds or paths.private("builds")
    builds = sample(mine, a.most, a.loadouts)
    text = [texts(h) for h in homes]
    both = wanted & text[0].keys() & text[1].keys()
    to = (a.to or now())[:12]
    print(f"{len(wanted):,} passives from {n:,} saved results, on {len(builds)} builds, PoB {old} against {to}")
    jobs = [(h, b, l) for b, l in builds for h in homes]
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        got = list(pool.map(lambda j: measured(*j, both), jobs))
    found = sort_out(got[0::2], got[1::2], *text, wanted)
    new = {"id": f"CW-{len(carried()) + 1:04d}", "date": dt.date.today().isoformat(), "from": {"pob_commit": old, "game_version": old_game},
           "to": {"pob_commit": to, "game_version": game}, "builds": len(builds), "matches": len(found["matches"]), "silent": found["silent"], "old": list(found["old"])}
    links = [*carried(), new | {"old": set(new["old"]), "silent": set(new["silent"])}]
    counts = Counter(w if to == now() else _ahead(r, new) for r in rows if version(r, game) == (old, old_game) for w in [weight(r, game, links)])
    print(f"{len(found['matches']):,} passives match, {len(found['silent']):,} did nothing on this sample and read the same, {len(found['old']):,} are old now")
    print(f"Of the {n:,} saved results, {counts[1.0]:,} count in full, {counts[0.5]:,} for half, {counts[0.0]:,} are kept as old")
    import tree_path
    names = tree_path.load_tree()
    for k, why in list(found["old"].items())[:25]:
        print(f"  old: {names.get(int(k), {}).get('name', '?')} ({k}): {why}")
    if len(found["old"]) > 25:
        print(f"  and {len(found['old']) - 25} more")
    if a.dry_run:
        print("Nothing was kept (--dry-run).")
        return 0
    with RECORD.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(new, separators=(",", ":")) + "\n")
    print(f"Kept as {new['id']} in vendor/pob-carried.jsonl")
    return 0


def _ahead(row: dict, link: dict) -> float:
    """What a saved result would count after this one step, for a look ahead."""
    names = passives(row)
    return 0.0 if names & set(link["old"]) else 0.5 if row["key"] in link["silent"] else 1.0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
