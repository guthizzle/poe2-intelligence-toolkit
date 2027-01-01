#!/usr/bin/env python3
"""Tests of the shared passive tree search (tree_search.py) and the commands on top of it, on a made-up build only.

  python tools/pob_headless.py setup && python tools/tests/test_tree_search.py
"""
import argparse
import contextlib
import io
import math
import random
import re
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import tree_path as tp  # noqa: E402
import tree_rough  # noqa: E402
import aims  # noqa: E402
import make_build  # noqa: E402
import tree_search as ts  # noqa: E402
import tree_weights as tw  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

MADE_UP = (HERE / "made-up-build.xml").read_text(encoding="utf-8")
EARLY, LATE = "Acts 1-2 (lvl 25)", "Endgame (lvl 90)"


def spec(path: Path, title: str) -> set[int]:
    found = next(s for s in ET.parse(path).iter("Spec") if s.get("title") == title)
    return {int(x) for x in found.get("nodes").split(",") if x}


def small_ring(s: ts.Search, tree: set[int]) -> set[int]:
    """The tree with attribute passives that close a ring in it."""
    roads = s.travel_kind - tree
    for u in sorted(tree | {s.start}):
        for first in sorted(s.graph[u] & roads):
            for piece in [tp.walk(s.graph, {first}, roads)]:
                far = sorted(v for v in piece if v != first and any(w in tree and w != u for w in s.graph[v]))
                if far:
                    return tree | set(tp.cheapest_path({i: near & (piece | {u}) for i, near in s.graph.items() if i in piece | {u}}, {u}, far[0]))
    raise AssertionError("no ring of attribute passives here")


def quietly(argv: list[str]) -> str:
    said = io.StringIO()
    with mock.patch.object(sys, "argv", ["tree_weights.py", *argv]), contextlib.redirect_stdout(said), contextlib.redirect_stderr(io.StringIO()):
        tw.main()
    return said.getvalue()


class OnPob(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.build = Path(cls.dir.name) / "made up.xml"
        cls.build.write_text(MADE_UP, encoding="utf-8")
        cls.workers = ts.Workers(cls.build, LATE, n=2)
        cls.est = tw.Estimator(cls.workers.info["context"], rows=[])

    @classmethod
    def tearDownClass(cls):
        cls.workers.close()
        cls.dir.cleanup()

    def search(self, **more) -> ts.Search:
        return ts.Search(self.workers, self.est, **{"points": 12, "reach": 4, "shortlist": 8, "from_nothing": True, **more})

    def test_a_class_gets_its_own_passives(self):
        """Some passives differ by class. Names, lines and scores must be the class's own: 56910 is Untouchable on a Duelist."""
        own = Path(self.dir.name) / "duelist.xml"
        own.write_text(MADE_UP.replace('className="Sorceress"', 'className="Duelist"').replace('classId="7"', 'classId="3"'), encoding="utf-8")
        self.addCleanup(self.search)   # the other tests see the Sorceress's again
        with ts.Workers(own, LATE, n=1) as w:
            s = ts.Search(w, tw.Estimator(w.info["context"], rows=[]), points=12, from_nothing=True)
            different = sorted(i for i in s.graph if "Duelist" in (s.nodes[i].get("options") or {}))
            self.assertIn(56910, different)
            self.assertEqual(tp.view(s.nodes[56910])["name"], "Untouchable")
            scored = w.pobs[0].eval(add=[56910])
            ts.write(own, own.with_name("with it.xml"), LATE, {56910}, set(), {})
        with Pob() as pob:   # what PoB scores for a passive is what a tree that has it shows
            pob.load(own.with_name("with it.xml"))
            worn = pob.loadout(LATE)
            shown = {n["id"]: n for n in pob.view()["nodes"]}
        if 56910 in shown:
            self.assertEqual((shown[56910]["name"], shown[56910]["stats"]), ("Untouchable", tp.stats(s.nodes[56910])))
        self.assertEqual({k: scored[k] for k in ("armour", "dps")}, {k: worn["base"][k] for k in ("armour", "dps")})

    def test_passives_that_only_look_good_are_left_alone(self):
        s = self.search()
        mana = next(i for i in s.nodes if tp.view(s.nodes[i]).get("name") == "Mind Over Matter")
        blood = next(i for i in s.nodes if tp.view(s.nodes[i]).get("name") == "Blood Magic")
        close = next(i for i in s.nodes if tp.view(s.nodes[i]).get("name") == "In Your Face")
        self.assertTrue({mana, blood} <= set(s.mirages))
        self.assertFalse({mana, blood} & set(s.graph))
        self.assertIn(mana, self.search(allow=["Mind Over Matter"]).graph)
        reach = self.workers.reach_m
        for metres, there in ((1.9, False), (6.5, True)):
            s.w.reach_m = metres
            self.assertEqual(close in s._mirages([]), there and close in s.graph)
        s.w.reach_m = reach

    def test_a_new_passive_that_does_nothing_is_given_back(self):
        s = self.search()
        tree = s.grow(s.anchor)
        worth = s.scores([tree])[0]
        # a neighbour that PoB shows no change for
        idle = next(j for i in sorted(tree) for j in sorted(s.graph[i]) if j not in tree and j != s.start and j not in s.travel_kind and abs(s.scores([tree | {j}])[0] - worth) < ts.IDLE / 2)
        s.points = len(tree) + 1
        left = s.without_idle(tree | {idle})
        self.assertNotIn(idle, left)
        self.assertGreater(s.scores([left])[0], worth - 0.1)

    def test_the_first_look_finds_the_same_with_and_without_what_it_remembers(self):
        """Passives expected to do nothing are asked about many at once; a wrong expectation may cost time, never a result."""
        def look(hints: set[str]) -> dict:
            s = self.search()
            s.hints, s._remember_idle = hints, lambda lines: None
            s.look_wide(s.grow(s.anchor), 0.1, 1)
            return s.known
        plain = look(set())
        s = self.search()
        for hints in ({s._lines(i) for i, c in plain.items() if not any(c)}, {s._lines(i) for i in plain}):
            packed = look(hints)
            self.assertEqual(plain.keys(), packed.keys())
            for i, c in plain.items():
                for x, y in zip(c, packed[i]):
                    self.assertAlmostEqual(x, y, places=9, msg=str(i))

    def test_lessons_put_the_error_on_what_the_wrong_trees_share(self):
        off = ts.lessons([({1: 1, 2: 1}, -8.0), ({1: 1, 3: 1}, -8.0), ({2: 1, 3: 1}, 0.0), ({2: 1}, 0.0), ({3: 1}, 0.0)], shy=0.1)
        self.assertLess(off[1], -6)
        self.assertLess(abs(off[2]) + abs(off[3]), 2)

    def test_a_gem_that_starts_to_work_is_counted_once(self):
        s = self.search()
        pure = next(i for i in s.graph if i in s.travel_kind)
        both = next(i for i in s.graph if i not in s.travel_kind and i != s.start)
        now = {**s.base, "str": 9, "req_str": 10}
        alone = {i: {**now, "str": 14} for i in (pure, both)}
        kinds = {i: [0.0] * (tree_rough.FIRST + 1) for i in alone}
        kinds[pure][tree_rough.REST], kinds[both][tree_rough.REST], kinds[both][tree_rough.EHP] = 0.06, 0.16, 0.1
        s.rest_now = 1.0
        steps = s._gem_steps(set(), now, alone, kinds)
        self.assertAlmostEqual(steps[both][tree_rough.REST], 0.06)
        self.assertEqual(steps[both][tree_rough.EHP], 0.0)
        self.assertEqual(s.jumps, {("str", True): 0.06})

    def test_a_longer_way_costs_a_little(self):
        s = self.search()
        way = min(s.travel_kind)
        self.assertAlmostEqual(s.unseen[way], -ts.TRAVEL)

    def test_a_second_skill_counts_beside_full_dps(self):
        s = self.search()
        m = {**s.base, "damage of Other": 200.0}
        s.base, s.skills = {**s.base, "damage of Other": 100.0}, {"Other": 0.5}
        self.assertAlmostEqual(s.score(m, s.first) - s.score({**m, "damage of Other": 100.0}, s.first), 50 * math.log(2))
        self.assertIn("Other, which Full DPS leaves out, 100 to 200 (+100%)", s.compare(m))
        with self.assertRaises(PobError):
            self.search(skills={"No Such Skill": 1.0})

    def test_a_banned_passive_leaves_the_tree_and_is_never_taken(self):
        plain = self.search()
        tree = plain.grow(plain.anchor)
        name = next(tp.view(plain.nodes[i])["name"] for i in sorted(tree - plain.travel_kind))
        named = {i for i in plain.graph if name.lower() in " ".join([tp.view(plain.nodes[i])["name"], *tp.stats(plain.nodes[i])]).lower()}
        grown = Path(self.dir.name) / "grown.xml"
        ts.write(self.build, grown, LATE, tree, set(), {})
        with ts.Workers(grown, LATE, n=1) as w:
            s = ts.Search(w, self.est, reach=4, shortlist=8, ban=[name])
            self.assertTrue(named & tree and named & tree <= s.wrong)
            self.assertFalse(named & s.run(0)["tree"])

    def test_passives_that_need_a_pressed_flask_go_even_on_the_way_to_a_socket(self):
        """Four life flask passives once led to a jewel socket in fifteen builds, because sockets were always kept."""
        plain = self.search()
        flasks = tp.flask_only(plain.nodes, "")
        free = tp.main_graph(plain.nodes)
        socket = next(i for i in sorted(free) if tp.kind(plain.nodes[i]) == "jewel socket" and any(v in flasks for v in free[i]))
        door = next(v for v in sorted(free[socket]) if v in flasks)
        way = set(tp.cheapest_path(free, {plain.start}, door)) | {socket}
        grown = Path(self.dir.name) / "flasks.xml"
        ts.write(self.build, grown, LATE, way, set(), {})
        with ts.Workers(grown, LATE, n=1) as w:
            s = ts.Search(w, self.est, reach=4, shortlist=8)
            self.assertIn(door, s.wrong)
            self.assertFalse(set(flasks) & s.run(0)["tree"])

    def test_it_spends_the_budget_on_a_joined_tree_that_helps(self):
        s = self.search()
        got = s.run(0)
        self.assertGreater(got["score"], s._scored(s.anchor))  # this loadout has no tree yet, so it starts well below 0
        self.assertLessEqual(len(got["tree"]), 12)
        self.assertEqual(tp.connected(s.graph, s.start, got["tree"] | {s.start}), got["tree"] | {s.start})

    def test_the_result_is_proved_in_pob_and_the_build_is_left_alone(self):
        s = self.search()
        got = s.run(0)
        out = Path(self.dir.name) / "copy.xml"
        shown = ts.prove(s, self.build, LATE, got, out)
        self.assertGreaterEqual(shown["dps"], 0.99 * got["m"]["dps"])
        self.assertEqual(spec(out, LATE), got["tree"])
        self.assertEqual(spec(out, EARLY), set())
        self.assertEqual(self.build.read_text(encoding="utf-8"), MADE_UP)

    def test_it_never_writes_over_the_build(self):
        with self.assertRaisesRegex(PobError, "never over the build itself"):
            ts.write(self.build, self.build, LATE, {1}, set(), {})
        with self.assertRaises(SystemExit):
            quietly(["stages", str(self.build), "--write", str(self.build)])
        self.assertEqual(self.build.read_text(encoding="utf-8"), MADE_UP)

    def test_a_tree_pob_drops_part_of_is_refused(self):
        s = self.search()
        far = max(i for i in s.graph if i not in s.graph[s.start] and tp.kind(s.nodes[i]) == "notable")
        with self.assertRaisesRegex(PobError, "PoB does not take this tree"):
            ts.prove(s, self.build, LATE, {"tree": {far}, "m": s.base})

    def test_locked_passives_are_never_offered(self):
        locked = {i for i, n in self.search().nodes.items() if isinstance(n, dict) and n.get("unlockConstraint")}
        self.assertTrue(locked)
        self.assertFalse(locked & set(self.search().graph))

    def test_the_wide_look_offers_joined_trees_within_the_budget(self):
        s = self.search()
        best = s.grow(s.anchor)
        for tree in s.look_wide(best, 0.5, seed=1):
            self.assertLessEqual(len(tree), s.points)
            self.assertTrue(s._whole(tree))

    def test_whole_clusters_are_bought_within_the_budget(self):
        s = self.search(points=20)
        best = s.grow(s.anchor)
        for sets in s.cluster_sets(best, 12):
            for new in sets:
                self.assertLessEqual(len(new), 12)
                self.assertFalse(new & best)
                self.assertEqual(best | new, tp.connected(s.graph, s.start, best | new | {s.start}) - {s.start})
        found = s.look_clusters(best, time.time() + 5)
        self.assertTrue(found)
        for tree in found:
            self.assertTrue(s._whole(tree))
            self.assertTrue(s.keep <= tree)

    def test_other_numbers_count_only_when_asked_for(self):
        faster = {**self.search().base, "move": self.search().base["move"] * 1.1}
        self.assertEqual(self.search().beside(faster), 0)
        self.assertAlmostEqual(self.search(also={"move": 2.0}).beside(faster), 200 * math.log(1.1))
        self.assertTrue(any("movement speed" in line for line in self.search().compare(faster)))
        with self.assertRaises(PobError):
            self.search(also={"loot": 1.0})

    def test_life_paid_instead_of_mana_is_missed(self):
        s = self.search()
        bled = {**s.base, "mana": 0, "life_cost_ps": s.base["life_regen"] + s.base["life_leech"] + 50}
        self.assertAlmostEqual(s.shortfall(bled, s.first)["life paid for skills"], 50 - max(0.0, s._bled(s.base)))
        s.extra_life = 50     # a life flask that gives it back
        self.assertAlmostEqual(s._bled(bled), 0.0)

    def test_an_old_attribute_choice_gives_way_to_the_new_one(self):
        s = self.search()
        new = min(s.travel_kind - s.first)
        old, out = Path(self.dir.name) / "old choice.xml", Path(self.dir.name) / "new choice.xml"
        ts.write(self.build, old, LATE, set(), set(), {new: "int"})
        ts.write(old, out, LATE, {new}, set(), {new: "str"})
        found = next(x for x in ET.parse(out).iter("Spec") if x.get("title") == LATE).find("Overrides/AttributeOverride")
        self.assertEqual([a for a in ts.ATTRIBUTES if str(new) in found.get(a + "Nodes").split(",")], ["str"])

    def test_passives_another_ascendancy_unlocks_are_given_back(self):
        """PoB lets anyone take the Oracle's passives; the search used to leave them in and then build on air."""
        ready, bad, out = (Path(self.dir.name) / f"{n}.xml" for n in ("ready", "oracle", "without"))
        s = self.search()
        ts.write(self.build, ready, LATE, s.grow(s.anchor), set(), {})
        with mock.patch.object(ts.tp, "locked", return_value=set()):
            ts.write(ready, bad, LATE, {11861, 17729}, set(), {})
        self.assertTrue(spec(bad, LATE) >= {11861, 17729})
        with ts.Workers(bad, LATE, n=1) as w:
            s = ts.Search(w, self.est, reach=4, shortlist=8)
            got = s.run(0)
            self.assertFalse(got["tree"] & {11861, 17729})
            ts.prove(s, bad, LATE, got, out)
        self.assertFalse(spec(out, LATE) & {11861, 17729})

    def test_old_choices_are_cleared_before_a_search(self):
        s = self.search()
        new, mine = sorted(s.travel_kind - s.w.alloc)[:2]
        old, out = Path(self.dir.name) / "stale.xml", Path(self.dir.name) / "tidy.xml"
        ts.write(self.build, old, LATE, {mine}, set(), {new: "str", mine: "int"})
        self.assertTrue(ts.drop_old_choices(old, out))
        pick = next(x for x in ET.parse(out).iter("Spec") if x.get("title") == LATE).find("Overrides/AttributeOverride")
        self.assertEqual((pick.get("strNodes"), pick.get("intNodes")), ("", str(mine)))
        self.assertFalse(ts.drop_old_choices(out, old))

    def test_a_new_tree_takes_what_the_weapons_need(self):
        s = self.search()
        held = [{"slot": f"Weapon {i}", "name": n, "type": "Two Hand Sword", "lines": []} for i, n in ((1, "A"), (2, "B"))]
        with mock.patch.dict(s.w.view, {"items": held}):
            taken = s._grips(set(s.graph))
            old = self.search(from_nothing=False)   # an old tree that lacks it gets it too
        self.assertEqual([s.nodes[i]["name"] for i in taken], ["Giant's Blood"])
        self.assertTrue(taken <= old.keep & old.anchor and old.first < old.anchor)

    def test_from_hardly_a_tree_gear_needs_and_mana_must_be_met(self):
        s = self.search(points=60)
        short = {**s.base, **{"req_" + a: s.base[a] for a in ts.ATTRIBUTES}, "req_str": s.base["str"] + 20}
        self.assertTrue(s.draft)
        with mock.patch.object(s, "base", short):
            self.assertEqual(s.shortfall(short, set())["attributes"], 20)

    def test_two_small_attribute_gaps_need_two_passives(self):
        s = self.search()
        new = sorted(i for i in s.travel_kind if i not in s.w.alloc)[:3]
        needs = {"req_str": 1, "req_dex": 2, "req_int": 0}
        with mock.patch.object(s, "base", {**s.base, **needs}), mock.patch.object(s, "rooted", dict.fromkeys(ts.ATTRIBUTES, 0)), mock.patch.object(s, "main", "int"):
            self.assertEqual(s.picks(set(new)), dict(zip(new, ("dex", "str", "int"))))

    def test_shared_passives_never_hang_on_a_weapon_sets_own(self):
        """PoB dropped four passives of a Frenzy Spiral tree that were joined to the start only through weapon set 1's."""
        s = self.search()
        paths = s.reach_from(set(), 4)
        road = min((p for v, p in paths.items() if len(p) == 4 and len(s.graph[v]) > 1), default=None)
        shared, own = road[:2], road[2:]
        path = Path(self.dir.name) / "weapon sets.xml"
        path.write_text(MADE_UP, encoding="utf-8")
        root = ET.fromstring(MADE_UP)
        spec_ = next(x for x in root.iter("Spec") if x.get("title") == LATE)
        spec_.set("nodes", ",".join(map(str, road)))
        ET.SubElement(spec_, "WeaponSet1", nodes=",".join(map(str, own)))
        path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
        with contextlib.closing(ts.Workers(path, LATE, n=2)) as w:
            t = ts.Search(w, self.est, points=10, reach=4, shortlist=8, from_nothing=True)
            self.assertEqual(t.fixed_sets, set(own))
            self.assertIn(shared[-1], t.keep)
            self.assertFalse(set(own) & set(t.graph))
            got = t.run(0)
            self.assertLessEqual({shared[-1]}, got["tree"])
            ts.prove(t, path, LATE, got)
            with self.assertRaisesRegex(PobError, "weapon set 1 passives"):
                ts.Search(w, self.est, points=10, inside=set(own))

    def test_a_goal_and_a_line_to_hold_steer_the_tree(self):
        s = self.search(aims=aims.Aims(goal="dps * move ** 2", hold=["str >= 22"]))
        got = s.run(0)
        self.assertAlmostEqual(got["m"]["goal"], got["m"]["dps"] * got["m"]["move"] ** 2, delta=1)
        self.assertGreater(s.score({**s.base, "move": 1.2 * s.base["move"]}, set()), s.score(s.base, set()))
        low, enough = ({**s.base, "str": n} for n in (12, 22))
        self.assertIn("str >= 22", s.shortfall(low, set()))
        self.assertNotIn("str >= 22", s.shortfall(enough, set()))
        self.assertGreater(s.score(enough, set()), s.score(low, set()))
        attribute = sorted(s.fresh)[:40]
        s.rooted = {"str": 7, "dex": 7, "int": 999}
        self.assertGreaterEqual(list(s.picks(set(attribute)).values()).count("str"), 3, "attribute passives are picked for the line")

    def test_kept_and_banned_passives_are_said_in_one_way(self):
        plain = self.search()
        near = min(plain.graph[plain.start])
        self.assertNotIn(near, self.search(aims=aims.Aims(ban=[f"passive: {near}"])).run(0)["tree"])
        self.assertIn(near, self.search(must={near}, ban=[str(near)]).run(0)["tree"], "what must stay wins")

    def test_a_stage_stays_inside_the_next_ones_tree(self):
        whole = self.search().run(0)["tree"]
        part = self.search(points=5, inside=whole).run(0)["tree"]
        self.assertTrue(part)
        self.assertLessEqual(part, whole)

    def test_a_stage_gives_up_what_nothing_speaks_for_when_its_points_are_few(self):
        """A stage of 23 points came out at 37 to 58: empty jewel sockets and passives PoB can't judge stayed, whatever they cost."""
        plain = self.search()
        near = plain.reach_from(set(), len(plain.graph))
        socket = min((i for i in plain.graph if tp.kind(plain.nodes[i]) == "jewel socket" and i in near), key=lambda i: (len(near[i]), i))
        road = plain._joined({socket})
        with mock.patch.object(ts.Search, "_jewels", lambda s: {}), mock.patch.object(ts.Search, "split_sockets", lambda s, free: vars(s).update(sockets={socket}, loose=set(), locked={}, jewels=0)):
            tight, wide = (self.search(points=n, inside=road) for n in (len(road) - 1, len(road)))
        self.assertEqual((tight.given_up, tight.sockets), ({socket}, set()))
        self.assertEqual((wide.given_up, wide.sockets), (set(), {socket}))

    def test_lines_that_only_count_close_by(self):
        for line in ("40% increased Melee Damage with Hits on targets within 2 metres", "Projectiles deal 15% increased Damage with Hits against Enemies within 2m", "3% increased Attack Speed per Enemy within 2 metres"):
            self.assertTrue(ts.WITHIN.search(line), line)
        for line in ("40% increased Projectile Damage while there are no Enemies within 3m", "30% increased Stun Buildup against enemies within 2 metres", "Enemies within 2 metres of your Shades are Haunted"):
            self.assertFalse(ts.WITHIN.search(line), line)

    def test_lost_resistance_life_and_mana_cost_score(self):
        s = self.search()
        s.draft = False                       # judged against the tree it was, not as a new one
        self.assertEqual(s.shortfall(s.base, set()), {})
        worse = {**s.base, "fire_res": s.base["fire_res"] - 10, "ehp": s.base["ehp"] * 0.8, "mana_regen": s.base["mana_regen"] - 1000}
        lacks = s.shortfall(worse, set())
        self.assertEqual(lacks["fire_res"], 10)
        self.assertAlmostEqual(lacks["effective life %"], 10)
        self.assertGreater(lacks["mana"], 0)
        self.assertLess(s.score(worse, set()), s.score({**s.base, "ehp": s.base["ehp"] * 0.8}, set()))

    def test_the_only_maker_of_charges_stays(self):
        s = self.search()
        s.first = {1, 2}
        seen = {1: {"id": 1, "name": "Resonance", "stats": ["Gain a Power Charge when you Stun"]}, 2: {"id": 2, "name": "Other", "stats": ["10% increased Damage"]}}
        ticked = [{"var": "usePowerCharges", "value": "true"}]
        maker = {"slot": "Ring 1", "name": "A ring", "lines": ["Gain a Power Charge on Kill"]}
        for var, items, kept in ((ticked, [], [1]), ([], [], []), (ticked, [maker], [])):
            with mock.patch.dict(s.w.view, {"items": items, "groups": [], "nodes": list(seen.values())}), mock.patch.object(s.w.pobs[0], "settings", return_value=var):
                self.assertEqual(list(s._sources(seen)), kept)
        seen = {1: {"id": 1, "name": "Short Temper", "stats": ["Gain 5 Rage on Melee Hit if you've spent a Frenzy Charge Recently"]}, 2: {"id": 2, "name": "Rage when Hit", "stats": ["Gain 2 Rage when Hit by an Enemy"]}}
        for value, kept in ((30, [1]), (0, [])):
            with mock.patch.dict(s.w.view, {"items": [], "groups": [], "nodes": list(seen.values())}), mock.patch.object(s.w.pobs[0], "settings", return_value=[{"var": "multiplierRage", "value": value}]):
                self.assertEqual(list(s._sources(seen)), kept, value)

    def test_effective_life_counts_most_until_the_goal(self):
        s = self.search()
        s.draft = False
        life = s.base["ehp"]
        better = {**s.base, "ehp": 1.2 * life}
        s.life_goal = 0
        usual = s.score(better, set())
        s.life_goal = 2 * life
        self.assertAlmostEqual(s.score(better, set()) - usual, s.gain(1.2, 1) * ts.GOAL_WEIGHT, places=1)
        s.life_goal = life
        self.assertAlmostEqual(s.score(better, set()), usual, msg="past the goal only the usual weight is left")

    def test_mana_from_a_flask_counts_when_it_is_told(self):
        s = self.search()
        before = s.mana(s.base)
        s.extra_mana = 50
        self.assertAlmostEqual(s.mana(s.base), before + 50)

    def test_effective_life_cannot_buy_most_of_the_damage(self):
        s = self.search(from_nothing=False)
        s.draft = False
        lopsided = {**s.base, "dps": s.base["dps"] * 0.23, "ehp": s.base["ehp"] * 5.1}
        self.assertLess(s.score(lopsided, s.first), s.score(s.base, s.first))

    def test_effects_pob_does_not_count_can_be_given_a_value(self):
        node = next(i for i, n in tp.load_tree().items() if isinstance(n, dict) and "increased Curse Duration" in " ".join(tp.stats(n)))
        self.assertEqual(self.search()._unseen(node), 0)
        self.assertGreater(self.search(value={"Curse Duration": 0.2})._unseen(node), 0)

    def test_from_nothing_never_ends_below_the_tree_it_came_with(self):
        s = self.search(from_nothing=True)
        self.assertGreaterEqual(s.run(0)["score"], s.score(s.base, s.first) - 0.05)

    def small_ends(self, s, tree):
        return tp.small_dead_ends(s.nodes, s.graph, s.start, tree, s.keep)

    def test_no_step_ever_leaves_small_passives_that_lead_nowhere(self):
        s = self.search(points=20)
        grown = s.grow(s.anchor)
        self.assertTrue(any(tp.kind(s.nodes[i]) == "notable" for i in grown))
        cut = s.shrink(grown, 3)
        for tree in (grown, cut, *s.look_wide(grown, 0.2, 1), *s.look_clusters(grown, time.time() + 5)):
            self.assertFalse(self.small_ends(s, tree))
        stub = next(grown | {v} for u in sorted(grown) for v in sorted(s.graph[u]) if v not in grown and self.small_ends(s, grown | {v}))
        self.assertFalse(s._whole(stub))
        self.assertEqual(s.closed(stub), s.closed(grown))

    def test_small_passives_that_beat_every_cluster_are_let_in_and_filler_goes_back(self):
        s = self.search(points=20)
        grown = s.grow(s.anchor)
        with mock.patch.object(ts.small_passives, "best_cluster", return_value=(0.0, set())), mock.patch.object(ts.small_passives, "LEAST", 0.0):
            found = s.look_singles(grown)
            self.assertTrue(s.alone and found)
            tree = max(found, key=s._scored)
            self.assertTrue(s._whole(tree) and self.small_ends(s, tree) & s.alone)
            self.assertFalse(self.small_ends(s, tree) - s.alone)
        with mock.patch.object(ts.small_passives, "LEAST", 1e9):
            left, said = s.without_filler(tree)
        self.assertFalse(self.small_ends(s, left) or said.pay)

    def test_a_second_way_to_what_the_tree_reaches_is_given_back(self):
        s = self.search(points=20)
        tree = s.prune(s.grow(s.anchor))
        ways = small_ring(s, tree)
        self.assertGreater(len(ways), len(tree))
        self.assertLessEqual(len(s.prune(ways)), len(tree))

    def test_a_refund_can_cost_score(self):
        free, dear = self.search(), self.search(refund=2.0)
        tree = set(sorted(free.first)[3:])
        lost = len(free.first) - len(tree)
        m = free.measure([tree])[0]
        self.assertAlmostEqual(free.score(m, tree) - dear.score(m, tree), 2.0 * lost, places=6)
        self.assertAlmostEqual(free.score(free.base, free.first), dear.score(dear.base, dear.first), places=6)

    def test_a_cut_takes_the_way_to_the_notable_along(self):
        s = self.search(points=20)
        tree = s.grow(s.anchor)
        for i in sorted(tree):
            if tp.kind(s.nodes[i]) == "notable":
                self.assertFalse(self.small_ends(s, tree - s.branch(tree, i)))

    def test_a_stage_spends_what_is_left_on_the_way_to_the_next_cluster(self):
        whole = self.search(points=20)
        later = whole.grow(whole.anchor)
        s = self.search(points=2, inside=later)
        got = s.run(0.5)
        self.assertEqual(len(got["tree"]), 2)
        lost, begun = tp.on_the_way(s.nodes, whole.graph, s.start, got["tree"], [later])
        self.assertFalse(lost, begun)

    def test_mark_passives_need_a_mark_and_a_goal_about_one_enemy(self):
        marked, s = 44280, self.search()   # Mark Effect
        self.assertIn("no skill", s.mirages[marked])
        with mock.patch("build_check.supplies", return_value="Voltaic Mark. Mark a target"):
            self.assertNotIn(marked, self.search().mirages)
            self.assertIn("clearing", self.search(aims=aims.Aims(goal="ehp * (1 + area)")).mirages[marked])

    def test_passives_the_build_cannot_use_or_that_drain_life_are_named(self):
        """T-tree-weights-leave-out-passives-the-build-can-t-us, passives-that-only-count-sometimes-ag and leaving-out-passives-that-drain-life."""
        s = self.search()
        plain = {"items": [], "groups": [], "nodes": []}
        gains = {**plain, "nodes": [{"name": "Made up", "stats": ["Gain a Frenzy Charge on Kill"]}]}
        frenetic, duration, noble, fresh, drain, maker = 40270, 19027, 2745, 42959, 52191, 59387
        ids = [frenetic, duration, noble, fresh, drain, maker]
        got = ts.out_of_reach(s.nodes, ids, plain)
        self.assertIn("Frenzy Charges", got[frenetic])
        self.assertIn("poisoned", got[fresh])
        self.assertIn("life", got[drain])
        self.assertEqual({duration, maker} & set(got), {duration})   # one gains Power Charges itself
        self.assertFalse({frenetic, duration} & set(ts.out_of_reach(s.nodes, ids, gains)))
        self.assertTrue(set(ts.out_of_reach(s.nodes, s.graph, self.workers.view)) <= set(s.mirages))

    def test_a_socket_may_go_only_when_asked_and_without_a_radius(self):
        plain, wide = 1, 2
        with mock.patch.object(ts.Search, "_jewels", return_value={plain: "Ruby", wide: "Time-Lost Ruby\nRadius: Large"}):
            for free, loose in ((False, set()), (True, {plain})):
                s = self.search()
                s.sockets = {plain, wide}
                s.split_sockets(free)
                self.assertEqual((s.loose, s.sockets), (loose, {plain, wide} - loose))
            s.aims = ts.wishes.Aims(["item: Ruby"])
            s.sockets = {plain, wide}
            s.split_sockets(True)
            self.assertFalse(s.loose, "a jewel named by --keep stays")

    def test_bolts_need_a_crossbow_skill(self):
        with self.assertRaisesRegex(PobError, "no crossbow bolts"):
            self.search(bolts=True)

    def test_bolt_passives_are_read_and_bow_ones_are_not(self):
        self.assertEqual(ts.BOLT.match("+8% Surpassing chance to fire an additional Projectile")[1], "8")
        self.assertTrue(ts.BOLT.match("Skills fire an additional Projectile"))
        self.assertIsNone(ts.BOLT.match("Bow Attacks have +10% Surpassing chance to fire an additional Projectile"))

    def test_what_the_build_always_meets_is_turned_on(self):
        with Pob() as pob:
            pob.load(self.build)
            info = pob.loadout(LATE)
            on = ts.met(pob, info)
            before = info["base"]["dps"]
        self.assertIn("conditionCastSpellRecently", on)
        self.assertNotIn("conditionTriggeredSkillRecently", on, "nothing in this build is triggered")
        copy = Path(self.dir.name) / "ticked.xml"
        ts.turn_on(self.build, copy, LATE, ["conditionTriggeredSkillRecently"])
        dynamism = 3688  # 40% increased Damage if you've Triggered a Skill Recently
        with Pob() as pob:
            pob.load(copy)
            pob.loadout(LATE)
            self.assertGreater(pob.eval(add=[dynamism])["dps"], before)
            self.assertNotIn(dynamism, pob.conditions()["waiting"])
            pob.load(self.build)
            pob.loadout(LATE)
            self.assertAlmostEqual(pob.eval(add=[dynamism])["dps"], before)
            self.assertEqual(pob.conditions()["waiting"][dynamism], ["conditionTriggeredSkillRecently"])
        self.assertEqual(self.build.read_text(encoding="utf-8"), MADE_UP)

    def test_what_a_setting_that_is_off_would_bring_is_measured(self):
        """The owner, 31 Dec 2026: a search silently passed over every passive about surrounded enemies."""
        s = self.search()
        got = s.skipped(set(s.first))
        self.assertTrue(got)
        self.assertEqual(len({x.var for x in got}), len(got))
        ahead = [x.alone + x.gain - x.instead for x in got]
        for a, b in zip(ahead, ahead[1:]):
            self.assertGreaterEqual(round(a - b, 6), 0)
        for x in got:
            self.assertTrue(x.passives and 0 < x.points <= ts.MOST_POINTS and x.alone + x.gain > 0, x)
        with Pob() as pob:
            pob.load(self.build)
            off = pob.loadout(LATE)["base"]["dps"]
            var = "conditionTriggeredSkillRecently"
            bare, on = pob.with_setting_and({var: True}, [[], [3688]])
            self.assertGreater(on["dps"], bare["dps"])
            self.assertAlmostEqual(pob.eval()["dps"], off, msg="the setting is off again afterwards")

    def test_a_search_that_found_nothing_is_not_made_again(self):
        """Nine searches of a two-set tree, 56 minutes, brought nothing (the owner's agents, 31 Dec 2026)."""
        import runlog
        said: list[str] = []
        ask = lambda *more, minutes=1.0, build=self.build: tw.known_fruitless(build, argparse.Namespace(build=str(build), minutes=minutes, again="again" in more, keep=[m for m in more if m != "again"], ehp_weight=0.1, write=None))  # noqa: E731
        with mock.patch.object(runlog, "on", return_value=True), mock.patch.object(runlog, "saw", side_effect=lambda what, x: said.append(x)), \
                mock.patch.object(runlog, "seen", side_effect=lambda job: {"no gain": said}), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertFalse(ask("passive: A"))
            runlog.no_gain(*tw.search_key(self.build, argparse.Namespace(keep=["passive: A"], ehp_weight=0.1)), 1.0, "+0.0")
            self.assertTrue(ask("passive: A"))
            self.assertTrue(ask("passive: A", "passive: B"), "more to keep can only find less")
            self.assertFalse(ask("passive: B"))
            self.assertFalse(ask("passive: A", minutes=5))
            self.assertFalse(ask("passive: A", "again"))
            other = Path(self.dir.name) / "other gear.xml"
            other.write_text(MADE_UP.replace('level="19"', 'level="20"', 1), encoding="utf-8")
            self.assertFalse(ask("passive: A", build=other))
        self.assertIn("NOT SEARCHED AGAIN, 0 trees measured", out.getvalue())

    def test_what_switches_a_setting_on_is_looked_up(self):
        said = ts.what_does_it("Is the enemy Surrounded?") or ts.what_does_it("Are you Surrounded?")
        self.assertRegex(said, r"(?i)enem")
        self.assertEqual(ts.what_does_it("Made up?"), "")

    def test_a_jewel_may_move_but_not_be_multiplied(self):
        with mock.patch.object(ts.Search, "_jewels", return_value={1: "Ruby", 2: "Time-Lost Ruby\nRadius: Large"}):
            s = self.search(jewels=ts.Spread({7: "Ruby", 8: "Ruby"}, {1: 4.0}))
            s.sockets, s.first = {1, 2}, frozenset({1, 2})
            s.split_sockets(True)
        self.assertEqual((s.loose, s.jewels, set(s.locked)), ({1, 7, 8}, 1, {2}))
        self.assertIn("passives around it", s.locked[2])
        self.assertEqual((s.crowd({1, 2}), s.crowd({7, 2}), s.crowd({7, 1, 2})), (0, 0, 1))
        self.assertEqual((s.moved({7, 2}), s.moved({1, 2})), ({7: 1}, {}))

    def test_empty_sockets_get_the_middle_jewel_and_a_move_is_written(self):
        s, there, worn = self.search(), Path(self.dir.name) / "spread.xml", Path(self.dir.name) / "a jewel.xml"
        self.assertIsNone(ts.spread_jewels(self.build, there, LATE), "a build without a jewel has none to try")
        ways = s.reach_from(set(), 30)
        socket = min((i for i in ways if tp.kind(s.nodes[i]) == "jewel socket"), key=lambda i: len(ways[i]))
        tree = ET.parse(self.build)
        late = ts.spec_of(tree, self.build, LATE)
        late.set("nodes", ",".join(map(str, ways[socket])))
        for at in late.findall("Sockets"):
            late.remove(at)
        ET.SubElement(ET.SubElement(late, "Sockets"), "Socket", nodeId=str(socket), itemId="77")
        ET.SubElement(tree.getroot().find("Items"), "Item", id="77").text = "\nRarity: RARE\nMade Up\nSapphire\nItem Level: 80\nImplicits: 0\n15% increased Spell Damage\n"
        tree.write(worn)
        got, old = ts.spread_jewels(worn, there, LATE), {socket: "77"}
        self.assertGreater(got.worth[socket], 0)
        new = {int(x.get("nodeId")): x.get("itemId") for x in ts.spec_of(ET.parse(there), there, LATE).iter("Socket")}
        self.assertTrue(set(got.tried) <= set(new) and set(new[i] for i in got.tried) <= set(old.values()))
        self.assertTrue(set(got.worth).isdisjoint(got.tried))
        to, was, out = min(got.tried), min(got.worth), Path(self.dir.name) / "moved.xml"
        ts.write(worn, out, LATE, {to}, {was}, {}, {to: was})
        held = {int(x.get("nodeId")): x.get("itemId") for x in ts.spec_of(ET.parse(out), out, LATE).iter("Socket")}
        self.assertEqual((held[to], was in held), (old[was], False))

    def test_supports_are_tried_one_at_a_time_without_touching_the_build(self):
        got = tw.try_supports(self.build, LATE)
        self.assertGreater(got["base"]["dps"], 0)
        self.assertEqual(self.build.read_text(encoding="utf-8"), MADE_UP)
        for skill in got["skills"]:
            self.assertEqual(skill["swaps"], sorted(skill["swaps"], key=lambda x: -x["score"]))

    def test_earlier_stages_are_cut_from_a_finished_tree(self):
        # from nothing a stage stopped at 84 of its 113 points, and --keep tree of the last stage refused to work at all (2027-01-01)
        out, full, most = Path(self.dir.name) / "cut.xml", Path(self.dir.name) / "full.xml", 12
        nodes, cls = make_build.tree_data()["nodes"], self.workers.info["context"]["class"]
        main, start, _, _ = make_build.graphs(nodes, cls, None)
        near, todo = {start}, [start]
        while len(near) < 40:
            todo += (new := sorted(j for j in main[todo.pop(0)] - near if not nodes[j].get("classesStart")))
            near |= set(new)
        ts.write(self.build, full, LATE, near - {start}, set(), {})
        whole = spec(full, LATE)
        with contextlib.redirect_stdout(io.StringIO()) as said, mock.patch.object(sys, "argv", ["tree_weights.py", "stages", str(full), "--cut-from", LATE, "--points", f"{most},0", "--minutes", "0.02",
                                                                                              "--free-res", "--write", str(out), "--no-picture"]):
            tw.main()
        self.assertEqual(spec(out, LATE), whole)
        self.assertGreater(len(whole), 30)
        early = spec(out, EARLY)
        self.assertIn(f"{EARLY}: {most} of {most} points", said.getvalue())
        self.assertTrue(early <= whole, early - whole)

    def test_supports_that_wait_for_a_state_are_listed_apart(self):
        # Armour Implosion ranked first at +195% on a build that breaks no armour (2027-01-01)
        row = {"old": "Payload", "dps_pct": 1.0, "ehp_pct": 0.0, "mana_ps": 0.0}
        got = {"skills": [{"skill": "Cluster Grenade", "tried": 2, "swaps": [{**row, "new": "Armour Implosion", "score": 195.0}, {**row, "new": "Heft", "score": 5.0}]}]}
        a = argparse.Namespace(loadout=None, level=3, ehp_weight=0.1, lineage=False, top=8)
        with mock.patch.object(tw, "try_supports", return_value=got), mock.patch.object(tw.aims, "of", return_value=SimpleNamespace(own_goal=False, holds=[])), contextlib.redirect_stdout(io.StringIO()) as said:
            tw.cmd_supports(Path("x.xml"), a)
        said = said.getvalue()
        self.assertLess(said.index("-> Heft"), said.index("Only while something holds"))
        self.assertLess(said.index("Only while something holds"), said.index("-> Armour Implosion"))

    def test_one_open_pob_can_try_supports_too(self):
        import mana_fix
        text = MADE_UP.replace('<Gem nameSpec="Spark" level="19" quality="20" enabled="true" enableGlobal1="true" enableGlobal2="true" count="1" corrupted="true" corruptLevel="1"/>',
                               '<Gem nameSpec="Spark" level="19" quality="20" enabled="true" enableGlobal1="true" enableGlobal2="true" count="1"/>'
                               '<Gem nameSpec="Considered Casting" level="1" quality="0" enabled="true" enableGlobal1="true" enableGlobal2="true" count="1"/>')
        self.assertNotEqual(text, MADE_UP)
        path = Path(self.dir.name) / "supported.xml"
        path.write_text(text, encoding="utf-8")
        every = mana_fix.support_gems(3, False, False)
        allowed = {n: every[n] for n in list(every)[:25]}
        with Pob() as pob:
            pob.load(path)
            info = pob.loadout(LATE)
            got = tw.supports_on(pob, 1, allowed, info["base"])
            self.assertEqual(pob.loadout(LATE)["base"]["dps"], info["base"]["dps"])
        self.assertEqual(got["skill"], "Spark")
        self.assertGreater(got["tried"], 0)
        self.assertTrue(got["swaps"])
        self.assertEqual({x["old"] for x in got["swaps"]}, {"Considered Casting"})

    def test_the_goals_the_help_offers_can_be_worked_out(self):
        """T-tree-weights-an-average-that-counts-crit-resistant, a-search-that-knows-hits-per-projecti, disk-duration-not-counted-as-boss-dam."""
        m = {"dps": 120.0, "hit_dps": 100.0, "dot_dps": 20.0, "crit": 50.0, "crit_multi": 3.0, "area": 4.0, "duration": 2.0, "life_leech": 500, "life_regen": 200}
        goals = re.findall(r'--goal "([^"]+)"', tw.__doc__.partition("Where PoB's DPS")[2])
        self.assertEqual([round(aims.Aims(goal=g).value(m), 2) for g in goals], [80.0, 240.0, 60.0])
        hold = re.search(r'--hold "(life_leech[^"]+)"', tw.__doc__)[1]
        self.assertTrue(aims.Aims(hold=[hold]).short(m))
        self.assertEqual(tw.values(["projectile speed=-0.3"]), {"projectile speed": -0.3})

    def test_values_are_read_or_refused(self):
        self.assertEqual(tw.values(["Curse Duration=0.2"]), {"Curse Duration": 0.2})
        with self.assertRaises(SystemExit):
            tw.values(["Curse Duration"])


class Opened(unittest.TestCase):
    def test_a_passive_that_others_open_stays_with_them(self):
        """Path of the Renegade needs three notables. A search gave one back, and PoB then dropped it from the written file."""
        search = SimpleNamespace(nodes=ts.tp.load_tree())
        three = {9535, 50239, 61309}
        self.assertEqual(ts.Search._opened(search, three | {51850}), three | {51850})
        self.assertEqual(ts.Search._opened(search, three), set())


class Rough(unittest.TestCase):
    """The wide look around: a made-up tree where taking the best passive each time ends in a dead end."""

    def model(self, **more):
        # 0 is the start. 1: +10% damage and a mana drain. 2-3: mana first, then +30%. 4-5: a socket that must stay.
        near = [[1, 2, 4], [0], [0, 3], [2], [0, 5], [4]]
        does = {1: {tree_rough.REST: 0.1, tree_rough.FIRST: -5.0}, 2: {tree_rough.FIRST: 1.0}, 3: {tree_rough.REST: 0.3, tree_rough.FIRST: -1.0}}
        return tree_rough.Model(**{"near": near, "effects": self.effects(does), "sums": self.build(), "limits": [(0.0, 3.0)], "points": 4, "ehp_weight": 0.3, "keep": [5],
                                   "fresh": [], "attributes": set(), "any_attribute": 5, "extra": [0.0] * 6, **more})

    @staticmethod
    def effects(does: dict[int, dict[int, float]]) -> list[list[float]]:
        return [[does.get(i, {}).get(k, 0.0) for k in range(tree_rough.FIRST + 1)] for i in range(6)]

    @staticmethod
    def build(**more) -> list[float]:
        """A build without passives: damage, effective life and speed as they are, never a critical hit."""
        out = [1.0, 1.0, 100.0, 0.0, 1.0, 1.0, 1.0, 0.0]
        for k, v in more.items():
            out[getattr(tree_rough, k)] = v
        return out

    def test_it_finds_the_tree_that_pays_and_keeps_what_must_stay(self):
        found, tried = tree_rough.search(self.model(), [({1, 4, 5}, 1, 3.0), (set(), 2, 3.0)], 0.3)
        self.assertGreater(tried, 100)
        self.assertEqual(found[0][1], {2, 3, 4, 5})
        self.assertAlmostEqual(found[0][0], 100 * math.log(1.3))

    def test_both_languages_give_a_tree_the_same_score(self):
        does = {i: {k: (i * 7 + k * 3) % 5 * 0.05 for k in range(tree_rough.FIRST + 1)} for i in range(1, 6)}
        m = self.model(effects=self.effects(does), sums=self.build(CRIT=0.1, MULTI=2.0, FIRST=-9.0), half=60.0, life=[(2.0, 1.2)], attributes={tree_rough.FIRST}, fresh=[4],
                       extra=[0, 1, 0, 2, 0, 0.5])
        for score, tree in tree_rough.search(m, [(set(), 1, 3.0)], 0.1)[0]:
            self.assertAlmostEqual(score, m.score(tree), places=6)

    def test_it_finds_the_best_tree_there_is(self):
        """Against every tree of a small made-up map, so a faster search that finds less is noticed."""
        luck = random.Random(5)
        near = [[j for j in (i - 1, i + 1) if 0 <= j < 25 and j // 5 == i // 5] + [j for j in (i - 5, i + 5) if 0 <= j < 25] for i in range(25)]
        does = [[0.0] * (tree_rough.FIRST + 1) for _ in range(25)]
        for i in range(1, 25):
            does[i][luck.choice([tree_rough.REST, tree_rough.EHP, tree_rough.CRIT, tree_rough.MULTI, tree_rough.SPEED, tree_rough.APARTLY])] = luck.choice([0.0, 0.0, 0.05, 0.1, 0.3])
            does[i][tree_rough.FIRST] = luck.choice([0.0, 0.0, -1.0, 1.0])
        m = self.model(near=near, effects=does, sums=self.build(CRIT=0.2, MULTI=1.5), points=8, keep=[7], extra=[0.0] * 25)
        trees = layer = {frozenset()}
        for _ in range(m.points):
            layer = {t | {j} for t in layer for i in t | {0} for j in near[i] if j and j not in t}
            trees = trees | layer
        best = max(m.score(set(t)) for t in trees if 7 in t)
        found, _ = tree_rough.search(m, [(set(), seed, 3.0) for seed in range(2)], 0.4)
        self.assertAlmostEqual(found[0][0], best, places=6)

    def test_a_branch_only_ends_where_it_may(self):
        # 1 is a small passive worth much alone; 2-3 lead to the notable 3; 4 closes a ring between 2 and 3
        near = [[1, 2], [0], [0, 3, 4], [2, 4], [2, 3], []]
        does = {1: {tree_rough.REST: 0.5}, 2: {tree_rough.REST: 0.01}, 3: {tree_rough.REST: 0.1}, 4: {tree_rough.REST: 0.05}}
        m = self.model(near=near, effects=self.effects(does), keep=[], points=4)
        self.assertEqual(tree_rough.search(m, [(set(), 1, 3.0)], 0.1)[0][0][1], {1, 2, 3, 4})
        m = self.model(near=near, effects=self.effects(does), keep=[], points=4, ends=[3])
        found = tree_rough.search(m, [(set(), 1, 3.0), ({1, 2}, 2, 3.0)], 0.1)[0]
        self.assertEqual(found[0][1], {2, 3, 4})
        self.assertFalse([t for _, t in found if 1 in t])

    def test_equal_passives_add_up_instead_of_multiplying(self):
        m = self.model(effects=self.effects(dict.fromkeys(range(1, 6), {tree_rough.REST: 0.1})))
        self.assertAlmostEqual(m.score({1, 2, 3}), 100 * math.log(1.3))

    def test_penetration_multiplies_increased_damage(self):
        m = self.model(effects=self.effects({1: {tree_rough.REST: 0.5}, 2: {tree_rough.APARTLY: 0.2}}))
        self.assertAlmostEqual(m.score({1, 2}), 100 * math.log(1.5 * 1.2))

    def test_critical_chance_is_worth_more_beside_critical_damage(self):
        m = self.model(effects=self.effects({1: {tree_rough.CRIT: 0.2}, 2: {tree_rough.MULTI: 1.0}}), sums=self.build(CRIT=0.1, MULTI=2.0))
        alone = [m.score(t) - m.score(set()) for t in ({1}, {2})]
        self.assertGreater(m.score({1, 2}) - m.score(set()), sum(alone))

    def test_accuracy_is_worth_nothing_past_a_sure_hit(self):
        m = self.model(effects=self.effects({1: {tree_rough.ACCURACY: 100.0}, 2: {tree_rough.ACCURACY: 400.0}}), half=60.0)
        self.assertGreater(m.score({1}), m.score(set()))
        self.assertAlmostEqual(m.score({2}), m.score({1, 2}))

    def test_effective_life_short_of_its_goal_costs_score(self):
        self.assertAlmostEqual(self.model(life=[(2.0, 1.2)]).score(set()), -120 * math.log(2))

    def test_another_counted_number_scores_like_damage(self):
        m = self.model(effects=self.effects({2: {tree_rough.FIRST: 0.5}}), sums=self.build(FIRST=1.0), limits=[(0.0, 0.5)], counted={tree_rough.FIRST}, keep=[])
        self.assertAlmostEqual(m.score({2}), 50 * math.log(1.5))
        found = tree_rough.search(m, [(set(), 1, 3.0)], 0.1)[0]
        self.assertAlmostEqual(found[0][0], m.score(found[0][1]), places=6)

    def test_a_shortage_costs_score(self):
        self.assertAlmostEqual(self.model().score({1}), 100 * math.log(1.1) - 3 * 5)

    def test_new_attribute_passives_fill_a_gap_once(self):
        m = self.model(sums=self.build(FIRST=-4.0), attributes={tree_rough.FIRST}, fresh=[4])
        self.assertAlmostEqual(m.score(set()), -3 * 5)
        self.assertAlmostEqual(m.score({4}), 0.0)


class Picks(unittest.TestCase):
    def test_a_passive_gives_the_same_attribute_in_every_stage(self):
        none = dict.fromkeys(ts.ATTRIBUTES, 0)
        early = {"travel": {1, 2, 3}, "has": none, "needs": {**none, "int": 5}, "main": "str"}
        late = {"travel": {1, 2, 3, 4}, "has": none, "needs": {"str": 0, "dex": 10, "int": 5}, "main": "str"}
        self.assertEqual(ts.shared_picks([early, late]), {1: "int", 2: "dex", 3: "dex", 4: "str"})


class Stages(unittest.TestCase):
    def test_every_stage_adds_to_the_one_before(self):
        with tempfile.TemporaryDirectory() as d:
            first, build, out = Path(d) / "empty.xml", Path(d) / "grown.xml", Path(d) / "staged.xml"
            first.write_text(MADE_UP, encoding="utf-8")
            # The stages keep the number of points each has, so give both some.
            for title, points, src, dst in ((LATE, 14, first, Path(d) / "half.xml"), (EARLY, 6, Path(d) / "half.xml", build)):
                with ts.Workers(src, title, n=2) as w:
                    s = ts.Search(w, tw.Estimator(w.info["context"], rows=[]), points=points, reach=3, shortlist=6, from_nothing=True)
                    ts.prove(s, src, title, s.run(0), dst)
            said = quietly(["stages", str(build), "--minutes", "0.02", "--reach", "3", "--write", str(out)])
            self.assertIn("Every stage only adds", said)
            self.assertTrue(spec(out, EARLY))
            self.assertLess(spec(out, EARLY), spec(out, LATE))
            frozen = Path(d) / "frozen.xml"
            quietly(["stages", str(build), "--minutes", "0.02", "--reach", "3", "--keep", f"tree: {EARLY}", "--write", str(frozen)])
            self.assertEqual(spec(frozen, EARLY), spec(build, EARLY))
            self.assertLess(spec(frozen, EARLY), spec(frozen, LATE))
            # What the early stage has already bought stays, in it and after it, beside a bigger budget and a goal of its own.
            own = Path(d) / "own.xml"
            said = quietly(["stages", str(build), "--minutes", "0.02", "--reach", "3", "--at", EARLY, "--keep tree --points 10 --goal ehp --hold 'dps >= 1'", "--write", str(own)])
            self.assertLessEqual(spec(build, EARLY), spec(own, EARLY))
            self.assertLessEqual(spec(own, EARLY), spec(own, LATE))
            self.assertRegex(said, rf"{re.escape(EARLY)}: \d+ of 10 points")
            self.assertRegex(said, rf"{re.escape(EARLY)}: [^\n]*ehp")
            self.assertNotRegex(said, rf"{re.escape(LATE)}: [^\n]*ehp")
            with self.assertRaises(SystemExit):
                quietly(["stages", str(build), "--at", "No such stage", "--points 3", "--write", str(own)])
            # A passive kept only until the later stage: the early one may have it, the later one doesn't.
            only = max(spec(build, EARLY), key=lambda i: sum(1 for j in tp.main_graph(tp.load_tree(), spec(build, EARLY))[i] if j in spec(build, EARLY)) * -1)
            kept = Path(d) / "kept.xml"
            said = quietly(["stages", str(build), "--minutes", "0.02", "--reach", "3", "--respec", f"90={only}", "--write", str(kept)])
            self.assertIn(f"({only})", said)
            self.assertIn(only, spec(kept, EARLY))
            self.assertNotIn(only, spec(kept, LATE))
            self.assertLess(spec(kept, EARLY) - {only}, spec(kept, LATE))


class NothingWon(unittest.TestCase):
    def test_a_search_that_won_nothing_says_so(self):
        self.assertIn("NOTHING BETTER", tw.beaten(True, 5, 5))
        self.assertIn("WORSE THAN THE START", tw.beaten(False, 5, 3))
        self.assertEqual(tw.beaten(False, 5, 6), "")

    def test_a_tree_that_lost_its_goal_is_not_written(self):
        self.assertTrue(tw.gave_up(2.35e6, 0.56e6, False))
        self.assertFalse(tw.gave_up(2.35e6, 0.56e6, True), "the start lacked something, so the loss may buy it")
        self.assertFalse(tw.gave_up(100, 95, False))


if __name__ == "__main__":
    unittest.main()
