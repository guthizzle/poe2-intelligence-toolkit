#!/usr/bin/env python3
"""tools/build_view.py: the numbers shown under each skill, and what it says of the tree and the gems."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_view as bv  # noqa: E402


def cast(name, **over):
    return {"name": name, "group": 1, "cast": 0, "cooldown": 0, "use_time": 0, "mana": 0, "mana_ps": 0, "projectiles": 0, "damage": {},
            "spell": False, "attack": False, "triggered": False, "prices": [], "detail": {}, **over}


class SkillNumbers(unittest.TestCase):
    def one(self, *casts, gems=("Comet",)):
        return dict(bv.skill_numbers(list(casts), 1, list(gems)))

    def test_a_spell_shows_its_cast_time_beside_its_cooldown(self):
        n = self.one(cast("Comet", spell=True, cast=1.49, cooldown=3.04, use_time=1.49, mana=799, prices=[{"resource": "Mana", "cost": 799}],
                          damage={"cold": 30, "fire": 10}, detail={"hit": 100.0, "crit": 46.0, "crit_multi": 5.0, "repeats": 4}))["Comet"]
        self.assertEqual((n["cast"], n["cd"], n["cost"], n["types"], n["repeats"]), (1.49, 3.04, [["Mana", 799]], [["cold", 75], ["fire", 25]], 3))

    def test_a_cooldown_that_pob_repeats_as_the_use_time_is_not_a_cast_time(self):
        self.assertNotIn("cast", self.one(cast("Comet", spell=True, cooldown=5.0, use_time=5.0))["Comet"])

    def test_a_buff_that_stays_on_shows_only_what_it_holds(self):
        rows = cast("Blink", cast=0.5, use_time=0.5, detail={"spirit": 54}), cast("Blink", spell=True, cast=0.4, cooldown=0.6, use_time=0.6)
        self.assertEqual(self.one(rows[0], gems=["Blink"])["Blink"], {"spirit": 54})
        self.assertEqual(self.one(*rows, gems=["Blink"])["Blink"], {"spirit": 54, "cd": 0.6, "cast": 0.4})

    def test_the_basic_attack_pob_answers_with_instead_is_left_out(self):
        self.assertEqual(self.one(cast("Punch", attack=True, cast=0.5, detail={"hit": 9})), {})

    def test_what_a_support_triggers_is_kept_and_has_no_cast_time(self):
        n = self.one(cast("Dark Consequences", spell=True, triggered=True, use_time=0.05, detail={"hit": 5}))["Dark Consequences"]
        self.assertEqual((n["trig"], n["hit"], "cast" in n), (1, 5, False))


class Tree(unittest.TestCase):
    def test_a_small_passive_shows_what_it_really_gives(self):
        more, by = bv.small_effect([{"name": "Hulking Form", "stats": ["50% increased effect of Small Passive Skills"]}])
        self.assertEqual((more, by), (50, "Hulking Form"))
        self.assertEqual(bv.raised("25% increased Attack Damage while Surrounded", more, by), "37% increased Attack Damage while Surrounded (25% before Hulking Form)")
        self.assertEqual(bv.raised("+20 to Armour", more, by), "+30 to Armour (20 before Hulking Form)")
        self.assertEqual(bv.raised("Regenerate 0.2% of maximum Life per second", more, by), "Regenerate 0.3% of maximum Life per second (0.2% before Hulking Form)")

    def test_it_says_what_the_numbers_count_on(self):
        self.assertEqual(bv.counts_on({"enemyDistance": "70", "multiplierTailwind": "10", "conditionEnemyCriticalWeakness": "true", "conditionHitRecently": "true",
                                       "conditionEnemyShocked": "false", "enemyLevel": "82", "multiplierRage": "0"}), ["the enemy 7 m away", "10 tailwind", "enemy critical weakness"])

    def test_a_rare_is_called_by_its_base(self):
        item = {"lines": ["Searched", "Emerald", "", "+5 to Dexterity"], "title": "Searched", "name": "Searched, Emerald", "base": "Emerald", "rarity": "RARE"}
        self.assertEqual([bv.item_view(item, False)[k] for k in "nb"], ["Emerald", ""])
        self.assertEqual([bv.item_view({**item, "title": "Mageblood", "rarity": "UNIQUE"}, False)[k] for k in "nb"], ["Mageblood", "Emerald"])

    def test_nothing_is_said_without_a_change(self):
        self.assertEqual(bv.small_effect([{"name": "Node", "stats": ["10% increased Damage"]}]), (0, ""))
        self.assertEqual(bv.raised("10% increased Damage", 0, ""), "10% increased Damage")
        self.assertEqual(bv.raised("Gain 1 Rage on Hit", 50, "Hulking Form"), "Gain 1 Rage on Hit")
        self.assertEqual(bv.raised("Cannot be Stunned", 50, "Hulking Form"), "Cannot be Stunned")

    def test_a_point_of_each_weapon_set_is_one_point(self):
        nodes = [{}] * 45 + [{"weapon_set": 1}] * 6 + [{"weapon_set": 2}] * 6
        self.assertEqual(bv.tree_points(nodes), 51)
        self.assertEqual(bv.tree_points(nodes[:-2]), 51)


class Gems(unittest.TestCase):
    def test_a_renamed_gem_says_what_it_does(self):
        gems = bv.gem_catalogue()
        for name in ("Seismic Upheaval", "Upheaval II"):
            self.assertIn("Create 2 additional fissures", bv.support_lines(gems[name]), name)


if __name__ == "__main__":
    unittest.main()
