#!/usr/bin/env python3
"""Separate passives for two weapon sets: one tree for maps and one for bosses, on one character, each with its own goal.

  python tools/tree_sets.py build.xml --loadout "Full juice (lvl 97)" --set1 "[Cyclone].dps * area" --set2 "[Earthquake].dps" --write split.xml

Every shared passive counts in both sets. Up to 24 points (what the campaign gives by the loadout's level; --own <n> says otherwise)
may be spent differently in each, and cost nothing extra. The search takes turns: set 1's tree for its goal, set 2's no further from it than the
points allow, then set 1's once more. Resistances, Spirit, attributes, mana and effective life are kept in both. Keystones and jewel
sockets stay shared, as the game allows no others. So do defensive passives, because what one set has of them is gone while the other is in hand: --own-defence lifts that.

With --from (or --character) the search starts at the tree somebody already has, fills the level's points and gives back only what pays for its refund:
--refund 1 asks 1% more damage for each, and --refund 100 gives nothing back and only adds. `respec_order.py` then says the order.

  --set1, --set2   what each set is for, a formula as for --goal (tools/aims.py): "[Skill]" alone means that skill's damage a second
  --keep, --ban, --hold, --aims, --also, --life-goal...   as in tree_weights.py optimise, for both sets
  --keep1, --keep2, --ban1, --ban2   the same for one set only: --keep1 "passive: Resonance" keeps it for set 1, and set 2 may leave it out

A skill named in one goal only is tied to that set in the written file, so PoB and the game swap to it. A skill in both goals stays
free. The weapons are yours to place: one weapon can serve both sets in game. PoB counts a tied skill with the weapons of its own set, so where
set 2 is empty the search puts set 1's weapons there too. The result is loaded in PoB again and refused when a passive is dropped.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aims  # noqa: E402
import build_stages  # noqa: E402
import build_xml  # noqa: E402
import metrics  # noqa: E402
import respec_order  # noqa: E402
import runlog  # noqa: E402
import tree_path as tp  # noqa: E402
import tree_search as ts  # noqa: E402
import tree_weights as tw  # noqa: E402
from formula import BadFormula  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

TURNS = ((1, 0.35), (2, 0.4), (1, 0.25))   # whose tree, and its share of the time
REFUND = 1.0                               # what giving back one passive costs a character in play, in % of damage
ONLY_ADD = 100                             # from this price on nothing is given back at all
SAME_WEAPONS = (("Weapon 1", "Weapon 1 Swap"), ("Weapon 2", "Weapon 2 Swap"))


class File:
    """One loadout of a build file, with what this tool changes in it."""

    def __init__(self, path: Path, loadout: str | None):
        self.path, self.xml = path, build_xml.parse(path)
        self.root = self.xml.getroot()
        self.spec = self._titled("Tree", "Spec", loadout, "activeSpec")
        self.skills, self.items = self._titled("Skills", "SkillSet", loadout, "activeSkillSet"), self._titled("Items", "ItemSet", loadout, "activeItemSet")

    def _titled(self, section: str, tag: str, loadout: str | None, active: str) -> ET.Element:
        box = self.root.find(section)
        rows = box.findall(tag) if box is not None else []
        found = next((r for r in rows if loadout and r.get("title") == loadout), None)
        if found is None and (not loadout or len(rows) == 1):
            found = next((r for n, r in enumerate(rows, 1) if (r.get("id") or str(n)) == box.get(active)), rows[0] if rows else None)
        if found is None:
            raise PobError(f"{self.path.name} has no {tag} called {loadout!r}")
        return found

    def trees(self) -> tuple[set[int], dict[int, set[int]]]:
        """(shared passives, {weapon set: its own})."""
        ids = lambda x: {int(i) for i in (x.get("nodes") or "").split(",") if i.strip()}  # noqa: E731
        own = {n: ids(w) if (w := self.spec.find(f"WeaponSet{n}")) is not None else set() for n in (1, 2)}
        return ids(self.spec) - own[1] - own[2], own

    def start_at(self, other: File) -> None:
        """The main tree and the attribute picks of another loadout; the ascendancy stays this one's."""
        shared, _ = self.trees()
        theirs, theirs_own = other.trees()
        main = tp.main_graph(tp.load_tree(), shared | theirs).keys()
        picks = ts.picks_of(self.spec) | ts.picks_of(other.spec)
        shared = shared - main | theirs & main
        self.set_trees(shared, theirs_own)
        self.set_picks({i: p for i, p in picks.items() if i in shared | theirs_own[1] | theirs_own[2]})

    def set_trees(self, shared: set[int], own: dict[int, set[int]]) -> None:
        self.spec.set("nodes", ",".join(map(str, sorted(shared | own[1] | own[2]))))
        for x in [*self.spec.findall("URL"), *(w for n in (1, 2) if (w := self.spec.find(f"WeaponSet{n}")) is not None)]:
            self.spec.remove(x)
        for n in (2, 1):
            if own[n]:
                self.spec.insert(0, ET.Element(f"WeaponSet{n}", nodes=",".join(map(str, sorted(own[n])))))

    def set_picks(self, picks: dict[int, str]) -> None:
        over = self.spec.find("Overrides")
        over = ET.SubElement(self.spec, "Overrides") if over is None else over
        for old in over.findall("AttributeOverride"):
            over.remove(old)
        ET.SubElement(over, "AttributeOverride", {a + "Nodes": ",".join(str(i) for i, p in sorted(picks.items()) if p == a) for a in ts.ATTRIBUTES})

    def tie(self, skill: str, number: int) -> bool:
        """Every copy of the skill works with this weapon set only. False when it was so already."""
        moved = False
        for g in self.skills.findall("Skill"):
            if any((x.get("nameSpec") or "").lower() == skill.lower() for x in g.findall("Gem")[:1]) and not g.get("source"):
                new = {f"set{n}": str(n == number).lower() for n in (1, 2, 3)}
                moved |= any(g.get(k, "true") != v for k, v in new.items())
                for k, v in new.items():
                    g.set(k, v)
        return moved

    def lend_weapons(self) -> bool:
        """The weapons of set 1 in set 2 as well, when that is empty."""
        slots = {s.get("name"): s for s in self.items.findall("Slot")}
        if any((s := slots.get(b)) is not None and s.get("itemId") not in (None, "", "0") for _, b in SAME_WEAPONS):
            return False
        for a, b in SAME_WEAPONS:
            if a in slots:
                if b not in slots:
                    slots[b] = ET.SubElement(self.items, "Slot", name=b)
                slots[b].set("itemId", slots[a].get("itemId") or "0")
        return True

    def save(self, to: Path) -> Path:
        build_xml.write(self.xml, to)
        return to


def allowance(level: int) -> int:
    """The passives each weapon set may have of its own by this level: the quest points."""
    return build_stages.quest_points(level)


def split(path: Path, a: argparse.Namespace, say=print) -> dict:
    began, goals = time.time(), {1: a.set1, 2: a.set2}
    want = {n: aims.of(argparse.Namespace(**{**vars(a), "goal": g, "keep": a.keep + getattr(a, f"keep{n}"), "ban": a.ban + getattr(a, f"ban{n}")})) for n, g in goals.items()}
    level = a.level or level_in(a.loadout or "")
    if level is None:
        raise BadFormula("the loadout's name gives no level: say it with --level")
    own = a.own if a.own is not None else allowance(level)
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        ready, on = tw.with_conditions(path, a.loadout, a.level, a.on, str(folder))
        f = File(ready, a.loadout)
        both = set(want[1].skills) & set(want[2].skills)
        for n in want:
            for skill in want[n].skills:
                if skill not in both and f.tie(skill, n):
                    say(f"{skill} works with weapon set {n} from now on")
        if f.lend_weapons():
            say("Weapon set 2 was empty: it has the weapons of set 1 now, as one weapon can serve both sets")
        had = None
        if a.was or a.character:
            f.start_at(File(*respec_order.source_of(a.from_file or path, a.was, a.character)))
        if a.was or a.character or a.refund:
            had = f.trees()
        start = f.save(folder / "tied.xml")
        shared, alone = f.trees()
        tree, picks, kept, got, seen = {n: shared | alone[n] for n in (1, 2)}, ts.picks_in(start, [f.spec.get("title")]), {}, {}, {}
        must = tw.trees_of(path, [t for t in want[1].trees() if t])
        for n, share in TURNS:
            whole, name = File(start, a.loadout), f"turn {len(seen)} {n}.xml"   # every passive of this set as a shared one
            whole.set_trees(tree[n], {1: set(), 2: set()})
            whole.set_picks({i: p for i, p in picks.items() if i in tree[n]})
            file = whole.save(folder / name)
            with ts.Workers(file, a.loadout, a.level, skill=want[n].only_skill) as w:
                points = a.points or max(len(on_tree(w, tree[k])) for k in (1, 2))
                if (a.was or a.character) and not a.points:
                    points = max(points, build_stages.points(level) + int(w.view["points"]["extra"] or 0))
                theirs = on_tree(w, tree[3 - n])
                mine = had and had[0] | had[1][n]
                s = ts.Search(w, tw.Estimator(w.info["context"]), points=points, aims=want[n], must=must | mine if had and a.refund >= ONLY_ADD else must, beside=(theirs, own), same_defence=bool(seen) and not a.own_defence, bought=mine, given={i: p for i, p in picks.items() if i in theirs}, **tw.knobs(a))
                if len(seen) == 0 and (said := tw.spent(level, points, w.view["points"]["extra"])):
                    say(said)
                found = s.run(max(1.0, share * (60 * a.minutes - 5)))
                m = ts.prove(s, file, a.loadout, found)
                kept.setdefault(n, s.base)
                got[n], seen[len(seen)] = m, (n, round(found["score"], 1), found["checks"])
                picks = {**{i: p for i, p in picks.items() if i in theirs or i in found["tree"]}, **s.picks(found["tree"])}
                tree[n] = tree[n] - s.first | found["tree"]
                say(f"weapon set {n}: {s.base['goal']:,.4g} to {m['goal']:,.4g} ({ts.pct(m['goal'], s.base['goal']):+.1f}%), effective life {m['ehp']:,.0f}, {found['checks']} trees"
                    + (f"; still lacks {found['shortfall']}" if found["shortfall"] else ""))
                for line in s.told_alone(found):
                    say(f"weapon set {n}: {line}")
                graph, first, nodes, main = s.graph, s.start, s.nodes, on_tree(w, tree[1] | tree[2])
        joined = tp.connected(graph, first, tree[1] & tree[2] & main | {first})
        shared = (tree[1] | tree[2]) - (main - joined)
        final = File(start, a.loadout)
        alone = {n: tree[n] - shared for n in (1, 2)}
        final.set_trees(shared, alone)
        final.set_picks({i: p for i, p in picks.items() if i in shared | alone[1] | alone[2]})
        out = final.save(Path(a.write) if a.write else folder / "split.xml")
        with Pob() as pob:
            info = pob.load(out)
            if a.loadout:
                info = pob.loadout(a.loadout, a.level)
            view = {x["id"]: x.get("weapon_set") or 0 for x in pob.view()["nodes"] if not x.get("granted")}
            pob.watch(sorted({*want[1].skills, *want[2].skills}))
            m = {**info["base"], **pob.eval()}
        dropped = (shared | alone[1] | alone[2]) - view.keys()
        wrong = [i for n in (1, 2) for i in alone[n] if view.get(i) != n]
        if dropped or wrong:
            raise PobError(f"PoB does not take this split: it drops {sorted(dropped)[:8]} and moves {wrong[:8]}")
    # A free skill is shown by PoB for set 1 only, so only a tied one can be read off the finished file.
    proof = {n: want[n].value(m) for n in want if want[n].skills and not set(want[n].skills) & both and want[n].only_skill}
    back = {i for i in given_back(had, shared, alone) if i in main} if had else None
    metrics.quality(own_1=len(alone[1]), own_2=len(alone[2]))
    return {"shared": shared, "own": alone, "allowed": own, "got": got, "first": kept, "aims": want, "proof": proof, "nodes": nodes, "on": on, "seconds": time.time() - began, "turns": seen, "tied": not both, "back": back}


def given_back(had: tuple[set[int], dict[int, set[int]]], shared: set[int], own: dict[int, set[int]]) -> set[int]:
    """Passives the character has to give back: those it loses, and those that move between the shared tree and a weapon set."""
    return had[0] - shared | had[1][1] - own[1] | had[1][2] - own[2]


def on_tree(w: ts.Workers, ids: set[int]) -> set[int]:
    """Those that cost points of the main tree."""
    if not hasattr(w, "main_"):
        nodes = tp.load_tree()
        w.main_ = {i for i in tp.main_graph(nodes, ids) if not nodes[i].get("isFreeAllocate") and not nodes[i].get("classesStart")}
    return ids & w.main_


def show(r: dict) -> None:
    names = lambda ids: ", ".join(sorted(tp.view(r["nodes"][i]).get("name", "?") for i in ids if tp.kind(r["nodes"][i]) == "notable")) or "no notables"  # noqa: E731
    print(f"\n{len(r['own'][1])} passives of its own for weapon set 1, {len(r['own'][2])} for set 2 (each may have {r['allowed']})")
    for n in (1, 2):
        for line in r["aims"][n].told(r["first"][n], r["got"][n]):
            print(f"Set {n}: {line}")
        print(f"Set {n} alone has: {names(r['own'][n])}")
        if n in r["proof"]:
            print(f"Set {n} in the finished file: {r['proof'][n]:,.4g}")
            if r["proof"][n] < 0.99 * r["got"][n]["goal"]:
                print(f"WARNING: the search measured {r['got'][n]['goal']:,.4g} for set {n}. The finished file's number counts: look at its weapons and buffs in that set.")
    if r["back"] is not None:
        print(f"Given back from the tree you have: {len(r['back'])} passives" + (f" ({names(r['back'])})" if r["back"] else ""))
    for line in r["on"]:
        print(f"turned on in PoB, as the build always meets it or you asked: {line}")
    print(f"{r['seconds']:.0f} s")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--level", type=int, help="character level, when the loadout's name gives none")
    ap.add_argument("--set1", required=True, metavar="GOAL", help="what weapon set 1 is for")
    ap.add_argument("--set2", required=True, metavar="GOAL", help="what weapon set 2 is for")
    ap.add_argument("--own-defence", action="store_true", help="let one set take defensive passives the other doesn't have")
    for n in (1, 2):
        ap.add_argument(f"--keep{n}", action="append", default=[], metavar="WHAT", help=f"what stays in weapon set {n}, in the words of --keep; may repeat")
        ap.add_argument(f"--ban{n}", action="append", default=[], metavar="WHAT", help=f"what weapon set {n} never takes, in the words of --ban; may repeat")
    one = ap.add_mutually_exclusive_group()
    one.add_argument("--from", dest="was", metavar="LOADOUT", help="start at this loadout's tree, the one the character has, instead of the loadout's own")
    one.add_argument("--character", metavar="NAME", help="start at the tree of a saved character (tools/characters.py)")
    ap.add_argument("--from-file", type=Path, metavar="XML", help="the file --from is in, when it is another one")
    ap.add_argument("--own", type=int, help="passives each set may have of its own (default: the campaign's points at this level)")
    ap.add_argument("--points", type=int, help="passive points of the main tree for each set (default: as many as it spends now, or all the level gives with --from)")
    ap.add_argument("--write", metavar="COPY.xml", help="write the build with both trees here; the build itself is never changed")
    ap.add_argument("--minutes", type=float, default=3)
    tw.search_options(ap)
    a = ap.parse_args()
    if (a.was or a.character) and not a.refund:
        a.refund = REFUND
    if a.goal:
        ap.error("each set has a goal of its own: --set1 and --set2")
    if a.write and Path(a.write).resolve() == a.build.resolve():
        ap.error("the result goes in a copy, never over the build itself")
    import toolkit
    toolkit.turn(f"tree_sets.py {a.build.name}")
    if tw.known_fruitless(a.build, a):
        return 0
    try:
        r = split(a.build, a, say=lambda line: print(line, flush=True))
        show(r)
        gained = {n: max(ts.pct(r["got"][n][k], r["first"][n][k]) for k in ("goal", "ehp")) for n in (1, 2)}
        if max(gained.values()) < tw.GAIN:
            print("NOTHING BETTER in either set. The same search again finds nothing either: change the gear, a gem or the goals first, or go on with another part of the build.")
            runlog.no_gain(*tw.search_key(a.build, a), a.minutes, ", ".join(f"{g:+.1f}% for set {n}" for n, g in gained.items()))
    except (PobError, BadFormula) as e:
        print(e, file=sys.stderr)
        return 1
    if a.write:
        print(f"Written to {a.write}. Run tools/build_check.py on it.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
