"""A few made-up bases and modifiers in the shape of db/game.sqlite, for tests that must not depend on the game's data. `play(test)` puts it in place of db.game()."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import db  # noqa: E402
import records  # noqa: E402

BASES = [  # id, name, class, pool, release state
    ("B/stick", "Oak Stick", "Bow", "sticks", "released"), ("B/ring", "Tin Ring", "Ring", "rings", "released"),
    ("B/twin1", "Twin Belt", "Belt", "belts", "released"), ("B/twin2", "Twin Belt", "Belt", "belts", "released"), ("B/old", "Old Ring", "Ring", "rings", "legacy")]
MODIFIERS = [  # id, domain, kind, family, level, text, {pool: tier}
    ("Life2", "item", "prefix", "Life", 1, "+(10-19) to maximum Life", {"sticks": 2, "rings": 2}), ("Life1", "item", "prefix", "Life", 60, "+(20-29) to maximum Life", {"sticks": 1, "rings": 1}),
    ("Speed1", "item", "suffix", "Speed", 1, "(10-20)% increased Attack Speed", {"sticks": 1}), ("Mana1", "item", "prefix", "Mana", 1, "+(5-9) to maximum Mana", {"rings": 1}),
    ("Hybrid1", "item", "prefix", "Hybrid", 1, "(5-9)% increased Physical Damage\n+(30-39) to Accuracy Rating", {"sticks": 1}),
    ("Bone1", "desecrated", "suffix", "Bone", 1, "(3-5)% increased Bone Size", {"sticks": 1}), ("Spite1", "item", "suffix", "Spite", 1, "(1-5)% increased Spite", {}),
    ("Taint1", "item", "corrupted", "Taint", 1, "+1 to Level of all Sticks", {"sticks": 1})]


def game() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
    for f in db.GAME_SQL:
        con.executescript((ROOT / "schema" / f).read_text(encoding="utf-8"))
    put = lambda table, **row: con.execute(f'insert into "{table}" ({", ".join(row)}) values ({", ".join("?" * len(row))})', list(row.values()))   # noqa: E731
    put("built_from", file="data/item-mods/made-up", size=1, changed=1)
    for i, name, kind, pool, state in BASES:
        put("item_base", **{"id": i, "name": name, '"class"': kind, "domain": "item", "pool": pool, "release_state": state, "obtainable": "yes"})
    for i, domain, kind, family, level, text, pools in MODIFIERS:
        put("modifier", id=i, domain=domain, kind=kind, family=family, item_level=level, text=text, obtainable="yes")
        for pool, tier in pools.items():
            put("pool_modifier", modifier_id=i, pool=pool, tier=tier, weight=100)
    put("essence", name="Essence of Spite", target="Ring", modifier_id="Spite1", id=1)
    put("essence_class", **{"essence_id": 1, '"class"': "Ring"})
    put("modifier", id="Tin1", domain="item", kind="implicit", text="+(1-3) to Tin", obtainable="yes")
    put("base_line", base_id="B/ring", n=1, kind="implicit", modifier_id="Tin1", text="+(1-3) to Tin")
    put("socketable", name="Rune", type="Rune", target="Bow", grants="+5 to Sharpness", obtainable="yes")
    return con


def play(test, con: sqlite3.Connection | None = None) -> sqlite3.Connection:
    """Every tool of this process works on the made-up game until the test ends."""
    con = con or game()
    patch = mock.patch.object(db, "game", lambda: con)
    patch.start()
    test.addCleanup(patch.stop)
    records._links_of.cache_clear()
    test.addCleanup(records._links_of.cache_clear)
    return con


HEAD = "time\tid\tstate\tsearch\tlisted\tprice\tbase\tilvl\tstats\tmods\tsource\tleague"


def listing(at: str, i: str, price: str, base: str, lines: str, search: str = "s1", state: str = "listed", stats: str = "cheapest=1") -> str:
    import prices
    return "\t".join([at, i, state, search, at, price, base, "80", stats, lines, "test", prices.LEAGUE])


def listings(folder: Path, *rows: str, name: str = "prices/2026-12-20/listings.tsv") -> Path:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([HEAD, *rows]) + "\n", encoding="utf-8")
    return path


def sale(folder: Path, i: str, at: str, amount: float, base: str, lines: list[str]) -> None:
    import prices
    path = folder / "sales" / "history.test.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"item_id": i, "time": at, "league": prices.LEAGUE, "price": {"amount": amount, "currency": "divine"}, "item": {"baseType": base, "rarity": "Rare", "explicitMods": lines}}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def craft_run(craft: str, at: str, lines: list[tuple[str, str]], base: str = "Oak Stick") -> dict:
    """A saved run of a craft that sells one kind of item, with these (line, what it is counted as)."""
    return {"id": f"{craft}@{at}", "craft": craft, "at": at, "name": craft, "base": base, "pool": "sticks", "bank": 300.0, "start": "", "start_rarity": "magic", "item_level": 82, "start_cost": 1.0,
            "start_most": 6.0, "start_listed": 3, "profit": 5.0, "promised": 4.0, "error": 0.5, "typical": 4.0, "loses": 0.1, "spent": 2.0, "spent_bad": 4.0, "sells_day": 9.0, "buyers_pool": "sticks",
            "proof": "market", "profit_day": 20.0, "priced_at": at[:16].rstrip("Z") + "Z", "places": [{"n": 1, "looks": "a", "role": "sell", "use": None, "met": 1, "worth": 7, "sells": 7}], "omens": [],
            "lines": [{"n": 1, "at_line": n, "text": text, "side": "prefix", "made": "roll", "locked": 0, "good": good} for n, (text, good) in enumerate(lines, 1)], "leads": [],
            "basis": [{"what": "odds", "basis": "community", "says": "x", "ref": "craft_weight", "seen": None}]}
