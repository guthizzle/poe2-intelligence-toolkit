#!/usr/bin/env python3
"""Tests of engine.py: it counts what a skill makes, finds the stat that refills itself through one piece in between, and sees a build that leaves it out.

  python tools/pob_headless.py setup && python tools/tests/test_engine.py
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import engine  # noqa: E402

BOMB = "Cluster Grenade"


def names(rows):
    return {engine.event_pairs.bare(r[1]) for r in rows}


class Engine(unittest.TestCase):
    def test_it_counts_what_one_use_makes(self):
        self.assertEqual(engine.profile(BOMB)["makes"]["explosion"][0], 19)        # the grenade and its 18 small ones
        self.assertEqual(engine.profile("Spark")["makes"]["hit"][0] > 5, True)
        self.assertNotIn("explosion", engine.profile("Exsanguinate")["makes"])

    def test_a_piece_in_between_is_followed(self):
        count, by, *_ = engine.chains(BOMB)["remnant or orb collected"]
        self.assertEqual(by, "Scrap Collector")
        self.assertAlmostEqual(count, 19 * .85)                                     # at its last level

    def test_the_stat_that_refills_itself_comes_first_on_the_class_that_has_it(self):
        first = engine.top(BOMB)[0]
        self.assertEqual((first["stat"], first["class"]), ("maximum mana", "Shaman"))
        self.assertGreater(first["loop"], .4)
        self.assertEqual(engine.concept(BOMB, "maximum mana", "Titan")["loop"], 0)  # bonded runes do nothing for another class
        self.assertLessEqual({"Eldritch Battery", "Mnemonic Ring"}, names(first["sides"]["feeds"]))
        self.assertIn("Mind Over Matter", names(first["sides"]["defence"]))
        self.assertIn("Mind of the Council", names(first["sides"]["damage"]))
        self.assertIn("Mana Remnants", names(first["sides"]["overflow"]))
        text = engine.told(BOMB)
        for piece in ("Atziri's Communion", "Magnum Opus", "Rite of Passage", "Vorana's Siege", "Cluster Bombs", "Vile Robe"):
            self.assertIn(piece, text)

    def test_what_a_skill_spends_is_its_stat(self):
        for skill, stat in (("Spiral Volley", "Frenzy Charges"), ("Falling Thunder", "Power Charges")):
            self.assertIn(stat, [c["stat"] for c in engine.top(skill)[:2]], skill)

    def test_an_engine_without_a_stat(self):
        """A unique that triggers on a state the skill can be made to cause, and what makes it cause that."""
        first = engine.payoffs("Exsanguinate")[0]
        self.assertEqual(first[3], "Screamcatcher")
        self.assertLessEqual({"Touch of the Grave", "Bushwhack", "Pin"}, names(engine.ways_to("Exsanguinate", first[1])))

    def test_it_says_when_no_stat_is_an_engine(self):
        self.assertIn("NO STAT STANDS OUT", "\n".join(engine.table("Gas Arrow")))
        self.assertNotIn("NO STAT STANDS OUT", "\n".join(engine.table(BOMB)))

    def test_lines_for_other_skills_are_left_out(self):
        self.assertFalse(engine.fits("Rain Skills fire an additional Projectile", engine.profile(BOMB)))
        self.assertTrue(engine.fits("85% chance when one of your Grenades or Traps Detonates", engine.profile(BOMB)))
        self.assertFalse(engine.worn("uniques", "Screamcatcher", engine.profile(BOMB)))      # a staff

    def test_a_build_that_leaves_the_classes_own_engine_out(self):
        self.assertIn("not even that piece", engine.missing(BOMB, "Shaman", "a helmet"))
        self.assertIn("Mind Over Matter", engine.missing(BOMB, "Shaman", "Rune of Reach, Mind of the Council"))
        self.assertEqual(engine.missing(BOMB, "Shaman", "Rune of Reach, Mind of the Council, Mind Over Matter"), "")
        self.assertEqual(engine.missing(BOMB, "Titan", "a helmet"), "")
        self.assertEqual(engine.missing("No Such Skill", "Shaman", ""), "")


if __name__ == "__main__":
    unittest.main()
