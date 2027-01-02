#!/usr/bin/env python3
"""What a build search keeps, what it never takes, and what it aims for: said once, in the same words, for every search.

  python tools/tree_weights.py optimise build.xml --loadout "..." --keep "item: Belt" --keep "passive: Resonance" --goal "dps * area ** 0.5" --hold "move >= 1.3"
  python tools/aims.py set "toads, maps" --keep "tree: Levels 20-40 (lvl 40)" --keep "modifier: Boots = movement speed" --hold "str >= 400"
  python tools/gear_tune.py build.xml --loadout "..." --aims "toads, maps"      a saved set, on any search; words beside it are added
  python tools/aims.py show ["toads, maps"]                                     the saved sets, or one of them
  python tools/aims.py drop "toads, maps"

--keep and --ban, each as often as you like. A search obeys the lines about what it can change and names the others:
  tree                       every passive taken now, so only new points are spent. "tree: <loadout>": every passive of that loadout,
                             and in `tree_weights.py stages` that stage and those before it stay as they are
  passive: <words or ids>    passives with these words in name or text, or by names or ids: "passive: Resonance, Far Shot", "passive: 2847, 50986"
  item: <slots or name>      "item: Ring 1, Belt", "item: Headhunter", "item: uniques" or "item: rares": the whole item stays
  base: <slots>              the base stays, its modifiers may change
  modifier: <slot> = <words> one line of an item, the rest may change. Without a slot: wherever it is worn
  rune: <slots>, anoint      what is socketed, and what the amulet allocates
  support: <skill> = <names> support gems, with commas. "support: <name>" on any skill, "support: <skill> = all" every one of that skill
Banned can be: passive, item (a unique), modifier, rune, support. Words without a kind are slots where they name slots, else a passive.

--goal   what to raise, a formula over PoB's numbers (tools/formula.py): "[Spark].dps", "dps * area ** 0.5 * move". Without it, Full DPS
--hold   a line that must be true at the end: "move >= 1.3", "str >= 400", "life_leech - life_cost_ps >= 500". May repeat.
         "travel >= 10" holds metres a second the fastest way this loadout has: Blink, dash, dodge roll or running (tools/map_speed.py)
         In a build job an endgame loadout is held to the owner's travel speed and to the area its main skill has now, without being asked: a search that
         only hears of damage sells both, and that is found out at the end. A line or goal of your own about travel, move or roll, or about area or radius, takes its place
"""
from __future__ import annotations

import argparse
import functools
import re
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tree_path  # noqa: E402
from formula import BadFormula, Formula, Hold  # noqa: E402

KEEP = ("tree", "passive", "item", "base", "modifier", "rune", "anoint", "support")
BAN = ("passive", "item", "modifier", "rune", "support")
SLOT = re.compile(r"(?:Weapon [123](?: Swap)?|Helmet|Body Armour|Gloves|Boots|Amulet|Ring [123]|Belt|Quiver|Flask [12]|Charm [1-6]|Jewel \d+)", re.I)
RARITIES = {"uniques": "UNIQUE", "rares": "RARE"}
SHORT, FELL = 3.0, 0.05   # what falling short of a line costs, in shares of the goal: for all of it, and for falling short at all
SAME_AREA = 0.95          # of the area it has now: a search may round, not sell it (our choice)
KIND = "search-aims"
TRAVEL = re.compile(r"\btravel\b")     # metres a second, in a goal or a line: written out for the loadout at hand (travelling)


class BadAim(BadFormula):
    pass


class Want(NamedTuple):
    kind: str
    what: str
    where: str     # a slot, a skill, or "" for anywhere
    said: str


def slots_in(text: str) -> list[str]:
    """The slots a list with commas names, spelled as PoB does; none when anything else is in it."""
    parts = [x.strip() for x in text.split(",") if x.strip()]
    return [re.sub(r"[a-z]+", lambda m: m[0].capitalize(), x.lower()) for x in parts] if parts and all(SLOT.fullmatch(x) for x in parts) else []


def read(said: str, kinds: tuple[str, ...]) -> list[Want]:
    """One --keep or --ban as wants."""
    said = said.strip()
    kind, colon, what = (x.strip() for x in said.partition(":"))
    kind = kind.lower()
    if kind in ("tree", "anoint") and kind in kinds and (kind == "tree" or not colon):
        return [Want(kind, what, "", said)]
    if kind not in kinds and kind in ("tree", "anoint"):
        raise BadAim(f"{said!r}: only {', '.join(kinds)} can be said here")
    if not colon or kind not in KEEP:
        if colon and re.fullmatch(r"[a-z]+", kind):
            raise BadAim(f"{said!r}: {kind!r} is no kind of thing here; there are {', '.join(kinds)}")
        kind, what = "item" if slots_in(said) else "passive", said
    if kind not in kinds:
        raise BadAim(f"{said!r}: only {', '.join(kinds)} can be said here")
    if not what:
        raise BadAim(f"{said!r}: say which, such as \"{kind}: ...\"")
    if kind in ("item", "base", "rune") and (found := slots_in(what)):
        return [Want(kind, "", s, said) for s in found]
    if kind == "rune" and "," in what:
        return [Want(kind, x.strip(), "", said) for x in what.split(",") if x.strip()]
    if kind == "base":
        raise BadAim(f"{said!r}: name the slots, such as \"base: Weapon 1\"")
    if kind == "support":
        names = [x.strip() for x in what.partition("=")[2 if "=" in what else 0].split(",") if x.strip()]
        if odd := [x for x in names if x.lower() != "all" and not any(has(x, n) for n in supports())]:
            raise BadAim(f"{said!r}: no support gem is called {odd[0]!r}")
        return [Want(kind, x, what.partition("=")[0].strip() if "=" in what else "", said) for x in names]
    if kind == "passive" and re.fullmatch(r"\d+(\s*,\s*\d+)*", what):
        return [Want(kind, i.strip(), "", said) for i in what.split(",")]
    if kind == "passive" and "," in what and len(parts := [x.strip() for x in what.split(",") if x.strip()]) > 1 and all(x.lower() in passive_names() for x in parts):
        return [Want(kind, x, "", said) for x in parts]   # names with commas; any other text stays whole, as a modifier may hold a comma
    where, equals, rest = (x.strip() for x in what.partition("="))
    if equals and kind == "modifier":
        if not slots_in(where):
            raise BadAim(f"{said!r}: {where!r} is no slot; write \"modifier: Boots = movement speed\"")
        return [Want(kind, rest, slots_in(where)[0], said)]
    return [Want(kind, what, "", said)]


@functools.lru_cache(None)
def passive_names() -> set[str]:
    nodes = [n for n in tree_path.load_all()["nodes"].values() if isinstance(n, dict)]
    return {str(n.get("name")).lower() for n in nodes} | {s.lower() for n in nodes for s in tree_path.options(n).values()}


@functools.lru_cache(None)
def supports() -> tuple[str, ...]:
    import obtainable
    return tuple(row["name"] for row in obtainable.gem_index().values() if row["kind"] == "support")


TYPED_DAMAGE = re.compile(r"\bmore\b.*\bdamage\b|\bdamage\b.*\bas extra\b", re.I)
FACTOR = re.compile(r"(?<!\*)\*\s*\(?\s*[\d.]|(?<![\w.*])[\d.]+\)?\s*\*(?!\*)")   # times a number, not to the power of one


def has(words: str, text: str) -> bool:
    return words.lower() in text.lower()


class Aims:
    def __init__(self, keep=(), ban=(), goal: str = "", hold=(), name: str = ""):
        goal = f"{goal.strip()}.dps" if re.fullmatch(r"\s*\[[^\]]+\]\s*", goal or "") else goal or ""   # a skill alone means its damage
        self.name, self.said = name, {"keep": list(keep), "ban": list(ban), "goal": goal or "", "hold": list(hold)}
        self.keep = [w for x in keep for w in read(x, KEEP)]
        self.ban = [w for x in ban for w in read(x, BAN)]
        self.formula, self.holds = Formula(goal or "dps"), [Hold(h) for h in hold]
        self.own_goal = bool(goal) and goal.strip() != "dps"

    # --- the goal
    @property
    def skills(self) -> list[str]:
        """The skills whose own numbers the goal and the lines need (Pob.watch)."""
        return sorted({s for f in (self.formula, *self.holds) for s in f.skills})

    @property
    def only_skill(self) -> str:
        """The one skill the goal is about, when it is about no other damage."""
        return self.formula.skills[0] if len(self.formula.skills) == 1 and not re.search(r"(?<![.\w])(?:dps|hit_dps|dot_dps|speed|crit|ignite_dps)\b", self.formula.text) else ""

    def value(self, m: dict) -> float:
        return self.formula.of(m)

    def of_life(self) -> bool:
        """Whether the goal itself says what effective life is worth, so a search adds nothing of its own for it."""
        return bool(re.search(r"(?<![.\w])ehp\b", self.formula.text))

    def of_damage(self) -> bool:
        """Whether the goal rises with the main skill's crits and speed, as damage does."""
        return bool(re.search(r"dps|hit\b", self.formula.text))

    def short(self, m: dict) -> dict[str, float]:
        """{a line that isn't kept: how far short, as a share of it}."""
        return {h.said: x for h in self.holds if (x := h.short(m)) > 1e-6}

    def cost(self, m: dict) -> float:
        """What falling short costs, as a share of the goal's value (a logarithm)."""
        return sum(FELL + SHORT * x for x in self.short(m).values())

    def twice(self, typed) -> str:
        """The typed damage lines that a goal with a factor of its own may count a second time; blank without any."""
        lines = [x for x in typed or [] if TYPED_DAMAGE.search(x)] if self.own_goal and FACTOR.search(self.formula.text) else []
        return f"CHECK: the goal multiplies damage by a number of its own, and the build has typed in: {'; '.join(lines)}. If both stand for the same effect it counts twice: take one out" if lines else ""

    def check(self, m: dict, typed=()) -> None:
        """Say at once what can't be worked out for this build, m: PoB's numbers for it, and what `typed`, its typed lines, may count twice."""
        if said := self.twice(typed):
            print(said, flush=True)
        if (v := self.value(m)) <= 0:
            raise BadAim(f"the goal {self.formula.text!r} is {v:g} for the build as it is, so nothing can be compared with it")
        self.short(m)

    def floors(self) -> dict[str, float]:
        """{"str": the least a line asks for}: attributes that passives may be picked for."""
        out: dict[str, float] = {}
        for h in self.holds:
            if m := re.fullmatch(r"(str|dex|int)\s*>=\s*([\d.]+)", h.said):
                out[m[1]] = max(out.get(m[1], 0), float(m[2]))
        return out

    def told(self, before: dict, after: dict) -> list[str]:
        """How the goal and each line came out."""
        out = []
        if self.own_goal:
            a, b = self.value(before), self.value(after)
            out.append(f"goal {self.formula.text}: {a:,.4g} to {b:,.4g} ({100 * (b / a - 1) if a else 0:+.1f}%)")
        return out + [f"{'kept' if not h.short(after) else 'NOT REACHED'}: {h.said} (it is {h.left.of(after):,.4g})" for h in self.holds]

    # --- passives
    def trees(self) -> list[str]:
        """The loadouts whose whole tree stays, "" for the one at hand."""
        return [w.what for w in self.keep if w.kind == "tree"]

    def names_passive(self, i: int, text: str, ban: bool = False) -> bool:
        return any(w.what == str(i) if w.what.isdigit() else has(w.what, text) for w in (self.ban if ban else self.keep) if w.kind == "passive")

    # --- gear
    def slots(self, items: dict[str, str]) -> set[str]:
        """The slots whose item stays whole."""
        out = set()
        for w in self.keep:
            if w.kind == "item":
                out |= {w.where} if w.where else {s for s, raw in items.items() if (f"Rarity: {RARITIES[w.what.lower()]}" in raw if w.what.lower() in RARITIES else has(w.what, "\n".join(raw.strip().split("\n")[:3])))}
        return out

    def base_stays(self, slot: str) -> bool:
        return any(w.kind == "base" and w.where == slot for w in self.keep)

    def runes_stay(self, slot: str) -> bool:
        return any(w.kind == "rune" and w.where == slot for w in self.keep)

    def anoint_stays(self) -> bool:
        return any(w.kind == "anoint" for w in self.keep)

    def line_stays(self, slot: str, line: str) -> bool:
        return any(w.kind == "modifier" and w.where in ("", slot) and has(w.what, line) for w in self.keep)

    def no(self, kind: str, text: str, where: str = "") -> bool:
        """Whether this unique, modifier, rune or support is banned."""
        return any(w.kind == kind and w.where in ("", where) and has(w.what, text) for w in self.ban)

    # --- supports
    def support_stays(self, skill: str, gem: str) -> bool:
        return any(w.kind == "support" and w.where.lower() in ("", skill.lower()) and w.what.lower() in ("all", gem.lower()) for w in self.keep)

    # --- a line that names nothing is a slip of the pen
    def missing(self, items: dict[str, str] | None = None, passives: dict[int, str] | None = None, supports: list[tuple[str, str]] | None = None) -> list[str]:
        """The --keep lines that fit nothing the build has. Each argument is what the asking search can see; the rest isn't judged."""
        out = []
        for w in self.keep:
            alone = Aims()
            alone.keep = [w]
            if items is not None and (w.kind == "item" and not alone.slots(items) & items.keys() or w.kind in ("base", "rune") and w.where not in items
                                      or w.kind == "modifier" and not any(alone.line_stays(s, line) for s, raw in items.items() for line in raw.split("\n"))):
                out.append(w.said)
            if passives is not None and w.kind == "passive" and not any(alone.names_passive(i, t) for i, t in passives.items()):
                out.append(w.said)
            if supports is not None and w.kind == "support" and not any(alone.support_stays(s, g) for s, g in supports):
                out.append(w.said)
        return list(dict.fromkeys(out))

    def refuse_missing(self, **seen) -> None:
        if gone := self.missing(**seen):
            raise BadAim(f"nothing in this loadout fits --keep {'; '.join(map(repr, gone))}")

    def others(self, *kinds: str) -> list[str]:
        """The lines a search that only changes these kinds has no part in."""
        return list(dict.fromkeys(w.said for w in (*self.keep, *self.ban) if w.kind not in kinds))

    def words(self) -> list[str]:
        """These aims as command line words, for a search that starts another."""
        return [x for k in ("keep", "ban", "hold") for v in self.said[k] for x in (f"--{k}", v)] + (["--goal", self.said["goal"]] if self.said["goal"] else [])


# --- on a command line -------------------------------------------------------------
def option(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--keep", action="append", default=[], metavar="WHAT", help='what stays, such as "item: Ring 1, Belt", "modifier: Boots = movement speed", "passive: Resonance", "support: Rage", tree (tools/aims.py lists all); may repeat')
    ap.add_argument("--ban", action="append", default=[], metavar="WHAT", help='what it never takes: "passive: Culling", "item: Mageblood", "modifier: ...", "support: ..."; may repeat')
    ap.add_argument("--goal", default="", metavar="FORMULA", help='what to raise, over PoB\'s numbers: "[Spark].dps", "dps * area ** 0.5" (tools/formula.py). Default: Full DPS')
    ap.add_argument("--hold", action="append", default=[], metavar='"A >= B"', help='a line that must hold, such as "travel >= 10" (metres a second) or "str >= 400"; may repeat')
    ap.add_argument("--aims", metavar="NAME", help="a set saved with tools/aims.py set or save_search_aims; what stands beside it is added")


def of(a: argparse.Namespace) -> Aims:
    """The aims of a command: the saved set it names, with its own words added. Its own goal counts before the set's."""
    s = saved(a.aims) if a.aims else {}
    goal, hold = a.goal or s.get("goal", ""), [*s.get("hold", ()), *a.hold]
    hold += usual(a, goal, hold)
    if any(TRAVEL.search(x) for x in (goal, *hold)):
        way = travelling(getattr(a, "build", None), getattr(a, "loadout", None))
        goal, hold = TRAVEL.sub(way, goal), [TRAVEL.sub(way, x) for x in hold]
    return Aims([*s.get("keep", ()), *a.keep], [*s.get("ban", ()), *a.ban], goal, hold, a.aims or "")


def usual(a: argparse.Namespace, goal: str, hold: list[str]) -> list[str]:
    """The lines a search of a build job holds although nobody said them, each unless the goal or a line speaks of it: travel speed and area."""
    import builds
    import jobs
    build, loadout, said = getattr(a, "build", None), getattr(a, "loadout", None), " ".join((goal, *hold))
    if not build or not isinstance(loadout, (str, type(None))) or (jobs.current() or {}).get("kind") != "build":
        return []
    speed, free = builds.least("travel speed"), (not re.search(r"\b(?:travel|move|roll)\b", said), not re.search(r"\b(?:area|radius|areas)\b", said))
    if not any(free):
        return []
    import build_stages
    from pob_headless import Pob
    with Pob() as pob:
        info = pob.load(build)
        info = pob.loadout(loadout) if loadout else info
    if (info["context"].get("level") or 0) < build_stages.LATE:
        return []
    area = info["base"].get("area") or 0
    out = [f"travel >= {speed:g}"] * bool(speed and free[0]) + [f"area >= {SAME_AREA * area:.3g}"] * bool(area and free[1])
    if out:
        print(f"Held without being asked, as this is a build job: {'; '.join(out)}. A --hold of your own about the same takes its place", flush=True)
    return out


def travelling(build, loadout) -> str:
    """"travel" for this loadout: its fastest way in metres a second, over PoB's numbers (map_speed.as_formula)."""
    if not build or not isinstance(loadout, (str, type(None))):
        raise BadAim("\"travel\" is worked out from one build and its loadout, and this search has none: write the line python tools/map_speed.py prints")
    import map_speed
    from pob_headless import Pob
    with Pob() as pob:
        info = pob.load(build)
        info = pob.loadout(loadout) if loadout else info
        return f"({map_speed.as_formula(map_speed.travel(info['base'], pob.costs(), pob.gem_text()['groups']))})"


# --- saved sets ----------------------------------------------------------------------
def sets() -> dict[str, dict]:
    import records
    return {r["id"].lower(): r for r in records.kept(KIND) if not r.get("dropped")}


def saved(name: str) -> dict:
    found = sets()
    if name.lower() not in found:
        raise BadAim(f"no aims are saved as {name!r}" + (f"; there are {', '.join(repr(r['id']) for r in found.values())}" if found else ""))
    return found[name.lower()]


def save(name: str, keep=(), ban=(), goal: str = "", hold=(), note: str = "", drop: bool = False, check_only: bool = False) -> dict:
    """Save a set under a name, in place of the one that had it. Refuses words no search could read."""
    from datetime import datetime, timezone

    import records
    if not name.strip():
        raise BadAim("give the set a name")
    Aims(keep, ban, TRAVEL.sub("move", goal), [TRAVEL.sub("move", x) for x in hold])
    row = {"id": name.strip(), "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"), "keep": list(keep), "ban": list(ban), "goal": goal, "hold": list(hold), "note": note}
    if drop:
        row["dropped"] = row["at"]
    if not check_only:
        records.save(KIND, row)
    return row


def show(r: dict) -> str:
    lines = [f"  {k}: {x}" for k in ("keep", "ban", "hold") for x in r.get(k) or []] + ([f"  goal: {r['goal']}"] if r.get("goal") else [])
    return "\n".join([r["id"] + (f" ({r['note']})" if r.get("note") else ""), *lines])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("set", help="save a set; it replaces the one of that name")
    p.add_argument("name")
    option(p)
    p.add_argument("--note", default="", help="what it is for")
    sub.add_parser("show").add_argument("name", nargs="?")
    sub.add_parser("drop").add_argument("name")
    a = ap.parse_args()
    try:
        if a.cmd == "set":
            x = of(a)
            print(show(save(a.name, **x.said, note=a.note)))
        elif a.cmd == "drop":
            save(saved(a.name)["id"], drop=True)
            print(f"{a.name} is gone")
        else:
            print("\n".join(show(r) for r in ([saved(a.name)] if a.name else sets().values())) or "No aims are saved.")
    except BadFormula as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
