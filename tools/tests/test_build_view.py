#!/usr/bin/env python3
"""tools/build_view.py: the numbers shown under each skill."""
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


if __name__ == "__main__":
    unittest.main()
