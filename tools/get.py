#!/usr/bin/env python3
"""Fetch one kind of data into this toolkit, whenever you want it. First setup runs all of these (tools/setup_toolkit.py).

  python tools/get.py                      every kind: what is here, how old it is, and where it comes from
  python tools/get.py monsters             fetch and build that kind when it is missing or behind its pin; several names are fine
  python tools/get.py all                  every kind that setup fetches
  python tools/get.py monsters --again     build it again even when it is current
  python tools/get.py items --replace      build over a table made from fuller sources (without this, that table is kept)

  python tools/get.py prices               today's prices: poe.ninja's economy pages and the official exchange feed
  python tools/get.py weights              real modifier weights from poe2db into the item tables. One page a second, about two
                                           minutes. Never part of setup or of "all"
  python tools/get.py wombgift_tree        the Genesis Tree's nodes and links from the newest client. Needs Node.js; again after a patch
  python tools/get.py atlas_tree           the atlas trees as the game draws them: nodes, links, options, what opens a node. The same way
  python tools/get.py listings             what the guarded trade search may do right now, and the listings already saved. It never searches
  python tools/get.py snapshot_meta        a dated snapshot of the meta: prices by itself, the ladder from a file you captured
        [--ladder <date>_poeninja-meta.jsonl] [--tree <date>_poeninja-tree.jsonl]

In Python: import get; get.get_monsters(). "get_monsters" works as a name on the command line too.

Game data comes from public exports on GitHub at the commits pinned in vendor/*.lock, so every copy builds the same tables:
Path of Building, RePoE and dat-export (the game client's own tables). A new patch moves the pins (governance/new-patch.md).
Nothing here opens the trade site. A failed kind is named with its reason, and the others still run. Exit code 1 when one failed.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import db  # noqa: E402
import pob_sync  # noqa: E402
import repoe_items_capture  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class Failed(Exception):
    """A kind that could not be fetched or built, with the reason."""


@dataclass(frozen=True)
class Kind:
    about: str
    build: Callable[[Path], None]
    folders: tuple[str, ...]            # the datasets in data/ that it writes
    shows: str                          # the file that is there once it is built
    sources: tuple[str, ...]            # the pins it is built from
    after: tuple[str, ...] = ()         # kinds it reads, built first and again when they change
    replaces: tuple[str, ...] = ()      # pins of a poorer table that an earlier setup built
    pages: tuple[str, ...] = ()         # what else it is made from, seen from research/: a later change to one makes it behind


def tool(name: str, *args: str) -> str:
    """What another tool of this folder prints. Its last words become the reason when it fails."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / name), *args], capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise Failed(f"tools/{name}: {(done.stderr.strip() or done.stdout.strip() or 'no message')[-1200:]}")
    return done.stdout


def fetch_pob() -> None:
    for name, args in (("pob-poe2", ()), ("pob-poe2-old", ("--old",))):
        if not pob_sync.ready(name):
            tool("pob_sync.py", *args)


# ---------------------------------------------------------------- one builder for each kind
def item_rows(tmp: Path) -> Path:
    """Every base and modifier of the client, plus the lists only Path of Building spells out: what a rune, the Genesis Tree or a
    liquid emotion adds to a base."""
    import pob_items_capture
    client, pob, both = tmp / "client.jsonl", tmp / "pob.jsonl", tmp / "items.jsonl"
    tool("repoe_items_capture.py", "--out", str(client))
    tool("pob_items_capture.py", str(pob))
    meta, *rows = (json.loads(x) for x in client.read_text(encoding="utf-8").splitlines())
    mods = {r["id"]: r for r in rows if r["kind"] == "mod"}
    bases = {r["id"]: r for r in rows if r["kind"] == "base"}
    pob_items_capture.add_own_damage(list(bases.values()))
    unlocked: dict[str, list[str]] = {"breach_otherworldly": [i for i, b in bases.items() if b["item_class"] in ("Ring", "Amulet", "Belt")]}
    for r in map(json.loads, pob.read_text(encoding="utf-8").splitlines()):
        if r["kind"] == "_meta":
            meta["sources"] += r["sources"]
        elif r["kind"] == "special" and r["list"] == "liquid":  # an emotion names its modifiers one by one
            rows.append({**r, "mods": [m for m in r["mods"] if m in mods]})
        elif r["kind"] == "special" and r["list"] != "breach_otherworldly":
            unlocked.setdefault(r["list"], []).extend(b for b in r["bases"] if b in bases)
    rows += special_rows(unlocked, bases, mods)
    both.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in [meta, *rows]), encoding="utf-8")
    return both


SPECIAL_TAG = {"breach_caster": "genesis_tree_caster", "breach_minion": "genesis_tree_minion", "breach_otherworldly": "breach_desecration"}


def special_rows(unlocked: dict[str, list[str]], bases: dict[str, dict], mods: dict[str, dict]) -> list[dict]:
    """What a base can also roll once something gives it an extra tag, by the game's own rule: the first tag of a modifier that
    the base has decides. A rune's tag has modifiers whose published weight is 0, so for those the tag alone counts."""
    from item_catalogue_build import first_weight
    out: dict[tuple, dict] = {}
    for key, ids in unlocked.items():
        tag = SPECIAL_TAG.get(key, key)
        carry = {i: m for i, m in mods.items() if any(s["tag"] == tag for s in m.get("spawn_weights", []))}
        for b in ids:
            has = {*bases[b].get("tags", []), tag}
            found = [i for i, m in carry.items() if key not in SPECIAL_TAG or first_weight(m, has) > 0]
            if found:
                out.setdefault((key, bases[b]["item_class"], *found), {"kind": "special", "list": key, "mods": found, "bases": []})["bases"].append(b)
    return list(out.values())


def build_items(tmp: Path) -> None:
    none = tmp / "no-weights.jsonl"
    none.write_text("{}\n", encoding="utf-8")
    tool("item_catalogue_build.py", str(item_rows(tmp)), str(none))


def build_uniques(tmp: Path) -> None:
    tool("pob_uniques_capture.py", str(tmp / "uniques.jsonl"))
    tool("uniques_build.py", str(tmp / "uniques.jsonl"))


def build_affinities(tmp: Path) -> None:
    import affinities_build
    affinities_build.build()


def build_conditions(tmp: Path) -> None:
    import conditions_build
    db.forget()      # the tables it reads may have been built a moment ago
    conditions_build.build()


def build_monsters(tmp: Path) -> None:
    import monsters
    monsters.build(monsters.from_export(repoe_items_capture.export(), tmp), (datasets.pin("dat-export"),))


def build_keywords(tmp: Path) -> None:
    import keywords_build as k
    rows = [{**r, "client": [datasets.pin("dat-export")]} for r in k.build(k.from_export(repoe_items_capture.export()))]
    k.write(k.OUT, rows)
    datasets.stamp("keywords", [datasets.pin("dat-export")])


def build_pob_facts(tmp: Path) -> None:
    import pob_facts
    pob_facts.build()


def build_wombgift_rates(tmp: Path) -> None:
    import wombgift_tables
    wombgift_tables.build_rates(tmp)


def build_decorations(tmp: Path) -> None:
    import decorations
    decorations.build(repoe_items_capture.export())


def client(name: str) -> Callable[[Path], None]:
    def build(tmp: Path) -> None:
        import client_tables
        client_tables.build({name: client_tables.capture(repoe_items_capture.export(), "pinned", tmp)[name]}, (datasets.pin("dat-export"),))
    return build


def straight(name: str) -> Callable[[Path], None]:
    def build(tmp: Path) -> None:
        import client_tables
        client_tables.build_straight(name, repoe_items_capture.export())
    return build


POB, OLD, DAT, REPOE = "pob-poe2", "pob-poe2-old", "dat-export", "repoe-poe2"
KINDS: dict[str, Kind] = {   # in the order setup runs them
    "items": Kind("item bases, every modifier they can roll, essences, runes and other socketables", build_items,
                  ("item-bases", "item-mods"), "item-mods/mods.jsonl", (REPOE, DAT, POB)),
    "uniques": Kind("unique items", build_uniques, ("uniques",), "uniques/uniques.jsonl", (POB, OLD)),
    "affinities": Kind("what each Affinity grants per equipped item with a modifier of its tag", build_affinities, ("affinities",), "affinities/affinities.jsonl", (POB,)),
    "ascendancies": Kind("ascendancies and their passives", lambda tmp: tool("ascendancy_build.py"), ("ascendancies",),
                         "ascendancies/README.md", (POB, OLD)),
    "passives": Kind("the passive tree's nodes", lambda tmp: tool("passives_build.py"), ("passives-1_0",), "passives-1_0/nodes.tsv", (POB, OLD)),
    "tree_changes": Kind("what changed on the passive tree since 0.5", lambda tmp: tool("tree_diff.py", "0_5", "1_0"),
                         ("passive-tree-diff-0_5-to-1_0",), "passive-tree-diff-0_5-to-1_0/changes.csv", (POB,)),
    "gems": Kind("skill, spirit and support gems", lambda tmp: tool("gem_catalogue.py"), ("skill-gems-1_0",), "skill-gems-1_0/gems.csv", (POB, OLD)),
    "trade_names": Kind("the trade site's modifier ids and item names, for making trade links offline", lambda tmp: tool("pob_names_build.py"),
                        ("trade",), "trade/stats.tsv", (POB,), ("items", "uniques")),
    "monsters": Kind("every monster: life, damage, armour, evasion, energy shield, resistances", build_monsters, ("monsters-1_0",),
                     "monsters-1_0/monsters.tsv", (DAT, POB)),
    "pob_facts": Kind("what only Path of Building's own files say: the tree's layout, gem ids, skill levels, weapon damage by type, flasks, spectres", build_pob_facts,
                      ("pob-facts",), "pob-facts/tree.jsonl", (POB,)),
    "keywords": Kind("the game's own definition of every keyword", build_keywords, ("keywords",), "keywords/keywords.jsonl", (DAT,)),
    "areas": Kind("every area: level, bosses, connections, waypoint", client("areas"), ("world-areas-1_0",), "world-areas-1_0/areas.tsv", (DAT,), replaces=(POB,)),
    "atlas": Kind("atlas passives", client("atlas"), ("atlas-passives-1_0",), "atlas-passives-1_0/nodes.md", (DAT,)),
    "constants": Kind("the game's tuning constants (stun, freeze, culling...)", client("constants"), ("game-constants-1_0",),
                      "game-constants-1_0/constants.md", (DAT,)),
    "achievements": Kind("achievements and league challenges", client("achievements"), ("achievements-1_0",), "achievements-1_0/achievements.md", (DAT,)),
    "conditions": Kind("every state the game's lines wait for, such as Surrounded: what brings it about and what it switches on", build_conditions, ("conditions",),
                       "conditions/conditions.jsonl", (POB,), ("items", "uniques", "ascendancies", "passives", "gems", "keywords")),
    "wombgift_rates": Kind("what each wombgift costs and gives: Hiveblood, points, logged births, lowest levels, labelled estimates", build_wombgift_rates,
                           ("wombgift-rates",), "wombgift-rates/rates.tsv", (DAT,), pages=("raw/2026-12-25_genesis-tree-births-tables.md", "curated/endgame/wombgift-odds.md")),
    "decorations": Kind("hideout decorations: name, category, whether it is paid, how many looks", build_decorations, ("hideout-decorations",), "hideout-decorations/decorations.tsv", (DAT,)),
    "client_stats": Kind("every stat of the client, the pieces that modifiers, passives and buffs are made of", straight("client_stats"), ("client-stats",), "client-stats/stats.tsv", (DAT,)),
    "buffs": Kind("every buff and debuff with the stats it gives", straight("buffs"), ("buffs",), "buffs/buffs.jsonl", (DAT,)),
    "dialogue": Kind("every NPC's dialogue options with the quest flags that open, close and switch them off", straight("dialogue"), ("npc-dialogue",), "npc-dialogue/lines.jsonl", (DAT,)),
}


# ---------------------------------------------------------------- is it here, and may it be built over
def state(name: str) -> str:
    """missing | current | behind | damaged | fuller. "fuller" was built from sources this command doesn't have, such as poe2db's weights."""
    kind, now = KINDS[name], datasets.pins()
    if not (datasets.DATA / kind.shows).exists():
        return "missing"
    for folder in kind.folders:
        path = datasets.DATA / folder
        was = datasets.read(path)
        shipped = lambda s: s.endswith((".md", "lineage-levels.tsv", "not-in-pob.tsv"))  # a note this repository holds, not data someone added
        built = [datasets.PIN.fullmatch(s) for s in was.get("built_from", []) if not shipped(s)]
        if not built or not all(m and m[1] in (*kind.sources, *kind.replaces) for m in built):
            return "fuller"
        if was.get("fingerprint") != datasets.fingerprint(path):
            return "damaged"
        if {m[1]: m[2] for m in built} != {s: now[s] for s in kind.sources if s in {m[1] for m in built}} or DAT in kind.sources and DAT not in {m[1] for m in built}:
            return "behind"
        if datasets.other_code(path):
            return "behind"
        if any((ROOT / "research" / p).stat().st_mtime > (path / datasets.STAMP).stat().st_mtime for p in kind.pages):
            return "behind"
    return "current"


def in_git(name: str) -> bool:
    listed = subprocess.run(["git", "ls-files", "--", f"data/{KINDS[name].shows}"], cwd=ROOT, capture_output=True, text=True)
    return bool(listed.stdout.strip())


def fetch(name: str, again: bool = False, replace: bool = False) -> str:
    """Bring one kind up to date. What happened, in a line."""
    kind, before = KINDS[name], state(name)
    if in_git(name):
        return f"kept    {name}: this copy keeps it in Git, so it isn't built over"
    if name == "conditions" and os.name == "nt" and before != "current":
        return f"left    {name}: Path of Building's reader doesn't run on Windows. Your saved tables bring it (setup_toolkit.py --save-tables on another copy)"
    if before == "fuller" and not replace:
        return f"kept    {name}: your table comes from fuller sources ({', '.join(datasets.read(datasets.DATA / kind.folders[0]).get('built_from', ['unknown']))})"
    if before == "current" and not again:
        return f"ready   {name}"
    fetch_pob()
    said = io.StringIO()
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(said):
            kind.build(Path(tmp))
    except SystemExit as e:
        raise Failed(str(e)) from None
    except (OSError, ValueError, KeyError, IndexError, subprocess.CalledProcessError) as e:
        raise Failed(f"{type(e).__name__}: {getattr(e, 'stderr', '') or e}") from e
    return f"built   {name}: {count(name)} from {', '.join(datasets.pin(s) for s in kind.sources)}"


def count(name: str) -> str:
    return f"{datasets.count(datasets.DATA / KINDS[name].shows):,} rows"


def fetch_all(names: list[str], again: bool = False, replace: bool = False) -> int:
    """Each kind with what it reads first. How many failed; a kind whose own source failed is not tried."""
    order = [n for n in KINDS if n in names or any(n in KINDS[m].after and state(n) == "missing" for m in names)]
    failed: set[str] = set()
    changed: set[str] = set()
    for n in order:
        try:
            if missing := failed & set(KINDS[n].after):
                raise Failed(f"needs {', '.join(sorted(missing))}, which failed")
            said = fetch(n, again and n in names or bool(changed & set(KINDS[n].after)), replace and n in names)
            changed |= {n} if said.startswith("built") else set()
            print(said, flush=True)
        except Failed as e:
            failed.add(n)
            print(f"FAILED  {n}: {e}", flush=True)
    return len(failed)


# ---------------------------------------------------------------- prices, weights, listings, the meta
def newest_prices() -> str:
    """The newest poe.ninja snapshot's folder name, or nothing."""
    import prices
    return max((p.parent.name for p in prices.PRICES.glob("20*/prices.tsv")), default="")


def get_prices() -> str:
    said = tool("prices_refresh.py").strip().splitlines()
    return "\n".join(["built   prices: snapshot " + newest_prices(), *(f"        {x}" for x in said)])


def get_weights(replace: bool = False) -> str:
    """poe2db's weights into the item tables. The capture is kept, so the tables can be rebuilt without asking again."""
    if in_git("items"):
        return "kept    items: this copy keeps them in Git, so weights aren't added here"
    if state("items") == "fuller" and not replace:
        return "kept    items: your tables already come from fuller sources. --replace builds them from today's poe2db pages"
    day = f"{datetime.now(timezone.utc):%Y-%m-%d}"
    saved = datasets.RAW / f"{day}_poe2db-modpools.jsonl"
    if not saved.exists():
        tool("poe2db_modpools.py", day)
    fetch_pob()
    with tempfile.TemporaryDirectory() as tmp:
        said = json.loads(tool("item_catalogue_build.py", str(item_rows(Path(tmp))), str(saved)).strip().splitlines()[-1])
    return f"built   items with {said.get('normal_matched', 0):,} weights from poe2db ({saved.name}); {said.get('natural_without_weight', 0):,} rolls have none"


def get_wombgift_tree() -> str:
    """The Genesis Tree's nodes, effects and links, from the newest client. The tab of the owner's app is written again too."""
    import wombgift_tables
    try:
        return wombgift_tables.build_tree()
    except SystemExit as e:
        raise Failed(str(e)) from None


def get_stonefist() -> str:
    """What each glove modifier becomes with Way of the Stonefist, one page of poe2db."""
    import stonefist
    try:
        return stonefist.build()
    except SystemExit as e:
        raise Failed(str(e)) from None


def get_atlas_tree() -> str:
    """The atlas trees' nodes, links and options, from the newest client."""
    import atlas_trees
    try:
        return atlas_trees.build_tree()
    except SystemExit as e:
        raise Failed(str(e)) from None


def get_listings() -> str:
    """Whether a live search is allowed now, and what is saved. Reads only: a search is a booked visit (governance/trade-access.md)."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "trade_service.py"), "status"], capture_output=True, encoding="utf-8", errors="replace")
    live = (done.stdout.strip() or done.stderr.strip()).splitlines()
    import listings
    saved = len(listings.saved_rows())
    return "\n".join(["live search, as the trade service reports it:", *(f"        {x}" for x in live[:8]),
                      f"saved listings: {saved:,}. Search them with: python tools/listings.py find",
                      "A live search is never made by this command. It is off until the owner turns it on in their own words: governance/trade-access.md"])


LADDER = """ladder: not taken. poe.ninja's build pages refuse a program, and its API page says builds and profiles are "not available for
        third-party use", so this needs a person's browser: run tools/ladder_capture.js there (about 30 minutes; steps 1 to 3 in
        data/ladder/README.md), then: python tools/get.py snapshot_meta --ladder <file> [--tree <file>]"""


def snapshot_meta(ladder: Path | None = None, tree: Path | None = None) -> str:
    """Prices now, and the ladder's builds, skills, uniques and gear when a capture is given. Both are kept by date."""
    out = []
    if ladder or tree:
        for file, builder in ((ladder, "ladder_build.py"), (tree, "ladder_tree_build.py")):
            if file:
                out.append(f"built   ladder: {tool(builder, str(file)).strip().splitlines()[-1]}")
    out.append(get_prices())
    if not ladder:
        have = max((p.name for p in (datasets.DATA / "ladder").glob("20*") if p.is_dir()), default="")
        out += [LADDER, f"        Newest ladder snapshot here: {have or 'none'}"]
    return "\n".join(out)


OTHERS = {
    "prices": ("prices of currency, materials and uniques", "poe.ninja's economy API and the official exchange feed"),
    "weights": ("real modifier weights, added to the item tables", "poe2db.tw, only when you ask"),
    "wombgift_tree": ("the Genesis Tree: every node, its effects and links", "the newest client and poe2db.tw, only when you ask"),
    "atlas_tree": ("the atlas trees as the game draws them: every node, its links, options and what opens it", "the newest client and poe2db.tw, only when you ask"),
    "stonefist": ("what each glove modifier becomes on a Martial Artist with Way of the Stonefist", "poe2db.tw, only when you ask"),
    "listings": ("rare items on the trade site", "the guarded trade search: off until the owner turns it on; never run from here"),
    "snapshot_meta": ("a dated snapshot of the meta", "prices by itself; the ladder from a capture made in a browser"),
}


def status() -> list[dict]:
    """Every kind with its state, for people and for the agent tool."""
    out = [{"name": n, "holds": k.about, "state": s, "source": ", ".join(datasets.read(datasets.DATA / k.folders[0]).get("built_from", k.sources) if s != "missing" else k.sources)}
           for n, k in KINDS.items() for s in [state(n)]]
    newest = newest_prices()
    for n, (about, source) in OTHERS.items():
        have = {"prices": newest or "missing", "snapshot_meta": max((p.name for p in (datasets.DATA / "ladder").glob("20*") if p.is_dir()), default="no ladder"),
                "weights": "in the item tables" if any("poe2db" in s for s in datasets.read(datasets.DATA / "item-mods").get("built_from", [])) else "missing",
                "wombgift_tree": "here" if (datasets.DATA / "wombgift-tree" / "nodes.jsonl").exists() else "missing",
                "atlas_tree": "here" if (datasets.DATA / "atlas-tree" / "nodes.jsonl").exists() else "missing",
                "stonefist": "here" if (datasets.DATA / "stonefist" / "changes.jsonl").exists() else "missing"}.get(n, "ask")
        out.append({"name": n, "holds": about, "state": have, "source": source})
    return out


def _named(name: str) -> str:
    """"get_monsters()", "get_monsters" and "monsters" are the same."""
    return re.sub(r"\(\)$", "", name.strip().lower()).removeprefix("get_").replace("-", "_")


def __getattr__(name: str):
    """get.get_monsters() and the like, one for each row of KINDS."""
    kind = name.removeprefix("get_")
    if name.startswith("get_") and kind in KINDS:
        return lambda again=False, replace=False: fetch(kind, again, replace)
    raise AttributeError(name)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", type=_named)
    ap.add_argument("--again", action="store_true")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--ladder", type=Path)
    ap.add_argument("--tree", type=Path)
    ap.add_argument("--log", type=Path, help=argparse.SUPPRESS)  # for the agent tool: say everything there, and at the end how it went
    a = ap.parse_args()
    if a.log:
        code = 1
        with a.log.open("w", encoding="utf-8") as fh, contextlib.redirect_stdout(fh):
            try:
                code = run(a, ap)
            except (Exception, SystemExit) as e:
                print(f"FAILED  {type(e).__name__}: {e}")
            print(f"EXIT {code}")
        return code
    return run(a, ap)


def run(a: argparse.Namespace, ap: argparse.ArgumentParser) -> int:
    if not a.names:
        for r in status():
            print(f"{r['name']:14} {r['state']:12} {r['holds']}  [{r['source']}]")
        return 0
    if unknown := [n for n in a.names if n not in (*KINDS, *OTHERS, "all")]:
        ap.error(f"nothing here is called {', '.join(unknown)}. Kinds: {', '.join([*KINDS, *OTHERS, 'all'])}")
    if (a.ladder or a.tree) and "snapshot_meta" not in a.names:
        ap.error("--ladder and --tree go with snapshot_meta")
    names = list(KINDS) if "all" in a.names else [n for n in a.names if n in KINDS]
    bad = fetch_all(names, a.again, a.replace)
    for n in (n for n in OTHERS if n in a.names):
        try:
            print({"prices": get_prices, "weights": lambda: get_weights(a.replace), "wombgift_tree": get_wombgift_tree, "atlas_tree": get_atlas_tree, "stonefist": get_stonefist, "listings": get_listings,
                   "snapshot_meta": lambda: snapshot_meta(a.ladder, a.tree)}[n](), flush=True)
        except Failed as e:
            bad += 1
            print(f"FAILED  {n}: {e}", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
