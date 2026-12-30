#!/usr/bin/env python3
"""Tests for tools/build_stages.py: the stage of new and older loadout names, points and penalty by level, the boss of a map stage, and stages in a plan.

  python tools/tests/test_build_stages.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_stages as bs  # noqa: E402
import juice_boss  # noqa: E402
import make_build  # noqa: E402
import tree_picture  # noqa: E402
from pob_headless import level_in  # noqa: E402


class Stages(unittest.TestCase):
    def test_a_name_goes_there_and_back(self):
        for s in bs.stages():
            title = bs.title(s.id)
            self.assertEqual((bs.named(title), bs.of(title, 1), level_in(title)), (s, s, s.level), title)
        self.assertEqual(bs.title("Tiers 11-15", 87), "Tiers 11-15 (lvl 87)")
        self.assertEqual(bs.named("Levels 20 to 40, budget (lvl 38)").id, "20-40")
        self.assertIsNone(bs.named("Levels 20-405 (lvl 40)"))

    def test_an_older_name_goes_by_its_level(self):
        for title, level, want in (("Acts 1-2 (lvl 20)", 20, "1-20"), ("Act 3 (lvl 40)", 40, "20-40"), ("Act 6 (lvl 62)", 62, "60-80"), ("Early maps (lvl 74)", 74, "60-80"),
                                   ("Early maps (lvl 82)", 82, "tiers-1-5"), ("Midgame (lvl 84)", 84, "tiers-6-10"), ("Midgame (lvl 86)", 86, "tiers-11-15"), ("Endgame (lvl 96)", 96, "full-juice"), ("Endgame, budget", 85, "full-juice"), ("Ladder", 96, "full-juice")):
            self.assertEqual(bs.of(title, level).id, want, title)

    def test_what_a_level_has(self):
        self.assertEqual([(bs.quest_points(x), bs.penalty(x)) for x in (1, 13, 14, 20, 40, 60, 63, 64, 100)],
                         [(0, 0), (0, 0), (4, -10), (4, -10), (12, -30), (20, -50), (20, -50), (24, -60), (24, -60)])
        self.assertEqual(bs.points(80), 79 + 24)

    def test_only_map_stages_are_judged_by_best_gear(self):
        self.assertEqual([bs.early(s.name, s.level) for s in bs.stages()], [True] * 4 + [False] * (len(bs.stages()) - 4))

    def test_each_map_stage_has_its_own_boss(self):
        self.assertIsNone(bs.boss("Levels 40-60 (lvl 60)", 60))
        first, five, ten, fifteen, full = (bs.boss(bs.title(x), 80) for x in ("60-80", "tiers-1-5", "tiers-6-10", "tiers-11-15", "full-juice"))
        self.assertEqual([b["preset"] for b in (first, five, ten, fifteen, full)], ["tier-5", "tier-5", "tier-10", "tier-15", "full-juice-city"])
        self.assertLess(five["effective_hp"], ten["effective_hp"])
        self.assertLess(ten["effective_hp"], fifteen["effective_hp"])
        self.assertLess(fifteen["effective_hp"], full["effective_hp"])
        self.assertEqual((ten["monster_level"], ten["player_max_res"], ten["ele_pen_pct"]), (74, -6, 11))
        other = bs.boss("Tiers 11-15 (lvl 90)", 90, "giga-juice")
        self.assertEqual((other["preset"], other["own"], fifteen["own"]), ("giga-juice", False, True))

    def test_lower_tiers_leave_the_other_bosses_alone(self):
        self.assertEqual(juice_boss.build_boss(juice_boss.PRESETS["full-juice-6mod"])["player_max_res"], -11.2)

    def test_a_plan_can_name_stages(self):
        plan = make_build.staged({"loadouts": [{"stage": "20-40", "config": {"enemyDistance": 50}}, {"stage": "60-80", "like": "20-40"}, {"stage": "tiers-11-15", "level": 88, "called": "budget"}]})
        first, second, third = plan["loadouts"]
        self.assertEqual((first["name"], first["config"]), ("Levels 20-40 (lvl 40)", {"resistancePenalty": -30, "enemyDistance": 50}))
        self.assertEqual((second["like"], second["config"]), (first["name"], {"resistancePenalty": None}))   # taken off again: PoB counts all of it by itself
        self.assertEqual(third, {"name": "Tiers 11-15, budget (lvl 88)"})
        with self.assertRaises(make_build.BadPlan):
            make_build.staged({"loadouts": [{"stage": "act 3"}]})
        with self.assertRaises(make_build.BadPlan):
            make_build.staged({"loadouts": [{"stage": "20-40", "name": "x (lvl 40)"}]})

    def test_a_stage_has_one_colour_in_every_picture(self):
        if not tree_picture.tp.TREE.exists():
            self.skipTest("no passive tree here")
        some = sorted(tree_picture.places()[2])[:3]
        alone = tree_picture.staged([("Levels 60-80 (lvl 80)", {some[2]})])[0][some[2]]
        both = tree_picture.staged([("Levels 1-20 (lvl 20)", {some[0]}), ("Levels 60-80 (lvl 80)", {some[0], some[2]})])[0]
        self.assertEqual(alone, both[some[2]])
        self.assertNotEqual(both[some[0]], both[some[2]])
        older = tree_picture.staged([("Act 1 (lvl 14)", {some[0]}), ("Act 2 (lvl 28)", {some[0], some[1]})])[0]
        self.assertNotEqual(older[some[0]], older[some[1]])


if __name__ == "__main__":
    unittest.main()
