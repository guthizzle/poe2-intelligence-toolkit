#!/usr/bin/env python3
"""Tests of the shared passive tree search (tree_search.py) and the commands on top of it, on a made-up build only.

  python tools/pob_headless.py setup && python tools/tests/test_tree_search.py
"""
import contextlib
import io
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import tree_path as tp  # noqa: E402
import tree_rough  # noqa: E402
import tree_search as ts  # noqa: E402
import tree_weights as tw  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

MADE_UP = (HERE / "made-up-build.xml").read_text(encoding="utf-8")
EARLY, LATE = "Acts 1-2 (lvl 25)", "Endgame (lvl 90)"


def spec(path: Path, title: str) -> set[int]:
    found = next(s for s in ET.parse(path).iter("Spec") if s.get("title") == title)
    return {int(x) for x in found.get("nodes").split(",") if x}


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
        new = next(i for i in s.travel_kind if i not in s.w.alloc)
        short = {**s.base, "str": s.base["req_str"] - 1, "dex": s.base["req_dex"] - 2, "int": s.base["req_int"] + 9}
        whole = {**s.base, **{a: s.base["req_" + a] for a in ts.ATTRIBUTES}}
        with mock.patch.object(s, "base", whole):
            self.assertEqual(s.shortfall(short, {new})["attributes"], ts.ATTRIBUTE_GAIN)
            self.assertNotIn("attributes", s.shortfall({**short, "dex": whole["dex"]}, {new}))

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

    def test_a_stage_stays_inside_the_next_ones_tree(self):
        whole = self.search().run(0)["tree"]
        part = self.search(points=5, inside=whole).run(0)["tree"]
        self.assertTrue(part)
        self.assertLessEqual(part, whole)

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

    def test_a_socket_may_go_only_when_asked_and_without_a_radius(self):
        plain, wide = 1, 2
        with mock.patch.object(ts.Search, "_jewels", return_value={plain: "Ruby", wide: "Time-Lost Ruby\nRadius: Large"}):
            for free, loose in ((False, set()), (True, {plain})):
                s = self.search()
                s.sockets = {plain, wide}
                s.split_sockets(free)
                self.assertEqual((s.loose, s.sockets), (loose, {plain, wide} - loose))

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

    def test_passives_waiting_for_a_setting_are_named(self):
        s = self.search(reach=40)
        self.assertIn("Dynamism (3688)", s.waiting(set())["Have you Triggered a skill Recently?"])

    def test_supports_are_tried_one_at_a_time_without_touching_the_build(self):
        got = tw.try_supports(self.build, LATE)
        self.assertGreater(got["base"]["dps"], 0)
        self.assertEqual(self.build.read_text(encoding="utf-8"), MADE_UP)
        for skill in got["skills"]:
            self.assertEqual(skill["swaps"], sorted(skill["swaps"], key=lambda x: -x["score"]))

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

    def test_values_are_read_or_refused(self):
        self.assertEqual(tw.values(["Curse Duration=0.2"]), {"Curse Duration": 0.2})
        with self.assertRaises(SystemExit):
            tw.values(["Curse Duration"])


class Rough(unittest.TestCase):
    """The wide look around: a made-up tree where taking the best passive each time ends in a dead end."""

    def model(self, **more):
        # 0 is the start. 1: +10% damage and a mana drain. 2-3: mana first, then +30%. 4-5: a socket that must stay.
        near = [[1, 2, 4], [0], [0, 3], [2], [0, 5], [4]]
        up = tree_rough.math.log
        effects = [[0.0, 0.0, 0.0], [up(1.1), 0.0, -5.0], [0.0, 0.0, 1.0], [up(1.3), 0.0, -1.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
        return tree_rough.Model(**{"near": near, "effects": effects, "sums": [0.0, 0.0, 0.0], "limits": [(0.0, 3.0)], "points": 4, "ehp_weight": 0.3, "keep": [5],
                                   "fresh": [], "attributes": set(), "any_attribute": 5, "extra": [0.0] * 6, **more})

    def test_it_finds_the_tree_that_pays_and_keeps_what_must_stay(self):
        found, tried = tree_rough.search(self.model(), {1, 4, 5}, 0.5, seed=1, heat=3.0)
        self.assertGreater(tried, 10)
        self.assertEqual(found[0][1], {2, 3, 4, 5})
        self.assertAlmostEqual(found[0][0], 30.0)

    def test_a_shortage_costs_score(self):
        self.assertAlmostEqual(self.model().score({1}), 10 - 3 * 5)

    def test_new_attribute_passives_fill_a_gap_once(self):
        m = self.model(sums=[0.0, 0.0, -4.0], attributes={2}, fresh=[4])
        self.assertAlmostEqual(m.score(set()), -3 * 5)
        self.assertAlmostEqual(m.score({4}), 0.0)

    def test_two_runs_with_one_seed_draw_the_same(self):
        m = self.model(points=3, keep=[])
        self.assertEqual(m.fill(set(), tree_rough.random.Random(4), 0.6), m.fill(set(), tree_rough.random.Random(4), 0.6))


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


class NothingWon(unittest.TestCase):
    def test_a_search_that_won_nothing_says_so(self):
        self.assertIn("NOTHING BETTER", tw.beaten(True, 5, 5))
        self.assertIn("WORSE THAN THE START", tw.beaten(False, 5, 3))
        self.assertEqual(tw.beaten(False, 5, 6), "")


if __name__ == "__main__":
    unittest.main()
