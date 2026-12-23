#!/usr/bin/env python3
"""Tests for tools/gem_fit.py, and for reasons that name what a build doesn't have (tools/sources.py).

  python tools/tests/test_gem_fit.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gem_fit  # noqa: E402
import sources  # noqa: E402


class Weapons(unittest.TestCase):
    def test_a_wand_is_no_martial_weapon(self):
        need = gem_fit.weapons("Wind Dancer")
        self.assertEqual(need, "Any Martial Weapon")
        self.assertTrue(gem_fit.is_buff("Wind Dancer"))
        self.assertFalse(gem_fit.fits(need, gem_fit.held(["Twisted Wand", "Antler Focus"])))
        self.assertTrue(gem_fit.fits(need, gem_fit.held(["Greatsword"])))

    def test_a_casters_staff_is_no_quarterstaff(self):
        self.assertEqual(gem_fit.held(["Chiming Staff", "Sinister Quarterstaff"]), ["Staves", "Quarterstaves"])
        self.assertFalse(gem_fit.fits("Any Martial Weapon", ["Staves"]))

    def test_each_kind_of_need(self):
        for need, classes, good in (("Bow", ["Bows", "Quivers"], True), ("Spear, Bow", ["Crossbows"], False), ("Unarmed", [], True), ("Unarmed", ["Foci"], True),
                                    ("Any Melee Martial Weapon", ["Bows"], False), ("Any non-Talisman Melee Martial Weapon", ["Talismans"], False),
                                    ("Any Melee Martial Weapon or Unarmed", [], True), ("Any Shield", ["Wands", "Bucklers"], True), ("Armoured Shield", ["Wands", "Bucklers"], False),
                                    ("Dual Swords, Two Hand Sword", ["One Hand Swords"], False), ("Dual Swords, Two Hand Sword", ["One Hand Swords", "One Hand Swords"], True),
                                    ("Dagger & Parrying Shield, Dual Daggers", ["Daggers", "Bucklers"], True), ("", [], True), ("Bow", ["?"], True)):
            self.assertEqual(gem_fit.fits(need, classes), good, (need, classes))

    def test_a_skill_with_a_page_for_each_weapon(self):
        self.assertTrue(gem_fit.fits(gem_fit.weapons("Mace Strike"), ["Two Hand Maces"]))


class Numbers(unittest.TestCase):
    def test_ghost_dance_is_right_and_frost_bomb_is_not(self):
        self.assertNotIn("ghost dance", gem_fit.differences())
        self.assertIn("frost bomb", gem_fit.differences())


class Had(unittest.TestCase):
    LITURGY = "PoB does not read Moderate Liturgy's third line (PV-0023). Liminal Coil and The Vertex are worn"

    def test_a_line_for_a_jewel_that_is_not_worn(self):
        self.assertIn("Moderate Liturgy", sources.not_had(self.LITURGY, "Liminal Coil\nThe Vertex"))
        self.assertEqual(sources.not_had(self.LITURGY, "Liminal Coil\nThe Vertex\nGrants Moderate Liturgy Affinity"), "")

    def test_a_reason_must_name_what_gives_it(self):
        self.assertIn("names no item", sources.not_had("The notes say so (R-0090)", "Liminal Coil"))
        self.assertEqual(sources.not_had("gem/sigil-of-power: full after ten casts", "Sigil of Power"), "")

    def test_a_skill_that_a_worn_gem_triggers(self):
        have = "Doedre's Undoing\n" + gem_fit.text("Doedre's Undoing")
        self.assertEqual(sources.not_had("skills/dark-consequences: every landing triggers Dark Consequences", have), "")

    def test_no_reason_excuses_it(self):
        rows = [{"id": "not-in-build:a@endgame", "level": "fail", "what": "", "reason": "gem/sunder"}]
        sources.weigh(rows)
        self.assertIsNone(rows[0]["reason"])


if __name__ == "__main__":
    unittest.main()
