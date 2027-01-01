"""The states of the game (Surrounded, Blinded, Low Life ...) as rows: what brings each about, what waits for it, and how much of a fight it holds. No command of its own:
packages.py lists them and measures them on a build, skill_brief.py goes from a skill's tags to them. conditions_build.py fills the tables."""
from __future__ import annotations

from functools import lru_cache

import db

THING = {"unique_id": "unique", "node": "passive", "gem_id": "gem", "modifier_id": "modifier", "item": "rune or other"}
SCENES = ("boss", "pack")
UNKNOWN = 0.5       # the share of the time a state counts for when nobody settled it: our choice, and always said


def things(side: str, where: str = "", args: tuple = ()) -> list[dict]:
    """Rows of condition_enabler or condition_payoff, each with the kind of thing it is and its name. What nobody can get any more is left out."""
    con = db.game()
    rows = con.execute(f"""select c.*, coalesce(u.name, t.name, g.name, c.modifier_id, c.item, c.modifier_id) as thing, u.slot, t.ascendancy, coalesce(u.obtainable, g.obtainable) as obtainable
        from condition_{side} c left join unique_item u on u.id = c.unique_id left join tree_node t on t.node = c.node left join gem g on g.id = c.gem_id
        {where} order by c.condition_id, c.id""", args)
    names = [d[0] for d in rows.description]
    out = [dict(zip(names, r)) for r in rows]
    return [{**r, "kind": next(k for c, k in THING.items() if r[c] is not None)} for r in out if r["obtainable"] != "no"]


def states() -> dict[str, dict]:
    con = db.game()
    rows = con.execute("select c.id, c.name, c.who, c.setting, c.label, coalesce(k.text, c.rule) as rule from condition c left join keyword k on k.id = c.keyword_id")
    names = [d[0] for d in rows.description]
    return {r[0]: dict(zip(names, r)) for r in rows}


def missing() -> str:
    """Why nothing can be said here, when this copy has no table of states yet."""
    return "" if db.game().execute("select 1 from condition limit 1").fetchone() else "this copy has no table of states yet: python tools/get.py conditions (on Windows it comes with your saved tables)"


def called(s: dict) -> str:
    return s["name"] if s["who"] == "player" else f"enemy {s['name'].lower()}"


@lru_cache(None)
def uptimes() -> dict[tuple[str, str | None, str], dict]:
    con = db.game()
    rows = con.execute("select condition_id, enabler_id, scene, share, near, needs, basis, why from condition_uptime")
    names = [d[0] for d in rows.description]
    return {r[:3]: dict(zip(names, r)) for r in map(tuple, rows)}


def share(state: str, enablers: list[str], scene: str, near: float = 1.0) -> tuple[float, dict | None]:
    """(how much of the time the state holds with these enablers, the row that says so). Without a row it is UNKNOWN. near: how much of a fight the main skill is played within a few metres."""
    known = uptimes()
    rows = [r for e in enablers if (r := known.get((state, e, scene)))]
    best = max(rows, key=lambda r: r["share"], default=None if enablers else known.get((state, None, scene)))
    if best and near < 1 and best["near"]:
        best = {**best, "share": best["share"] * near, "needs": f"{best['needs']}; counted at {near:.0%} of that, the share of a fight the main skill is played that close"}
    return (best["share"], best) if best else (UNKNOWN, None)
