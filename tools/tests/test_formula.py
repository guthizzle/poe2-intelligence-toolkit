#!/usr/bin/env python3
"""Tests for the formulas a caller writes over PoB's numbers (tools/formula.py). Run: python tools/tests/test_formula.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from formula import NUMBERS, BadFormula, Formula, Hold  # noqa: E402

M = {"dps": 100.0, "life_leech": 30.0, "life_cost_ps": 20.0, "speed": 0, "skills": {"Living Bomb": {"hit": 5.0, "ignite_s": 4.0}, "Spark": None}}


class Formulas(unittest.TestCase):
    def test_numbers_of_the_loadout_and_of_a_skill(self):
        for text, value in {"dps * 0.5 + [Living Bomb].hit * [Living Bomb].ignite_s": 70, "min(life_leech - life_cost_ps, 5)": 5, "-dps + 2 ** 3": -92, "dps > 50": 1}.items():
            self.assertEqual(Formula(text).of(M), value, text)
        self.assertEqual(Formula("[Living Bomb].hit + [Spark].hit").skills, ["Living Bomb", "Spark"])
        self.assertEqual(Formula("dps / speed").of(M), 0)

    def test_nothing_but_arithmetic(self):
        for text in ("__import__('os')", "dps.real", "open(1)", "[x for x in y]", "dps +", "'a'", "(lambda: 1)()"):
            with self.subTest(text), self.assertRaises(BadFormula):
                Formula(text).of(M)

    def test_a_wrong_name_says_what_there_is(self):
        with self.assertRaisesRegex(BadFormula, "no number is called 'dsp'.*ehp"):
            Formula("dsp").of(M)
        with self.assertRaisesRegex(BadFormula, "no enabled skill"):
            Formula("[Spark].hit").of(M)

    def test_a_line_to_keep(self):
        self.assertEqual(Hold("life_leech - life_cost_ps >= 10").short(M), 0)
        self.assertEqual(Hold("life_leech >= 40").short(M), 0.25)
        self.assertEqual(Hold("dps <= 50").short(M), 1)
        with self.assertRaises(BadFormula):
            Hold("dps")


class Numbers(unittest.TestCase):
    def test_every_number_a_formula_may_name_is_one_pob_sends(self):
        import re
        said = (Path(__file__).resolve().parents[1] / "pob/server.lua").read_text(encoding="utf-8")
        made = set(re.findall(r"\b(\w+) = ", said)) | {"area"}   # area comes from the skill's radius in Python
        self.assertEqual([n for n in NUMBERS if n not in made and not n.startswith("minion_")], [])
        self.assertIn("ward_regen", NUMBERS, "a search couldn't hold Runic Ward or Deflect")


if __name__ == "__main__":
    unittest.main()
