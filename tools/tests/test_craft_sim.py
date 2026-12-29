#!/usr/bin/env python3
"""The craft simulator's data: walkthroughs that can't be played are refused, and the usual weapon recipe becomes one that can.

    python tools/tests/test_craft_sim.py

Stdlib only, no network. The rules themselves are tested in projects/craft-planner/tests/test_sim.js.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_sim  # noqa: E402
from own_data import needs  # noqa: E402


def step(**more: object) -> dict:
    return {"id": "a", "title": "One", **more}


CRAFT = {"id": "x", "status": "make", "steps": ["Add runes only when they show 700 or more."], "materials": [{"name": n} for n in ("Greater Essence of Haste", "Omen of Dextral Exaltation", "Preserved Jawbone", "Greater Iron Rune")],
         "buy": [{"search": {"item": "Dreaming Quarterstaff", "rarity": "magic", "mod": ["+4 to Level of all Melee Skills"], "any": ["Adds 93 to 142 Fire Damage"]}}]}


class Walkthroughs(unittest.TestCase):
    def bad(self, **more: object) -> str:
        return " ".join(craft_sim.problems("x", {"base": "Dreaming Quarterstaff", "ilvl": 81, "steps": [step(**more)]}))

    def test_the_shipped_examples_can_be_played(self) -> None:
        self.assertEqual(craft_sim.check([craft_sim.EXAMPLES]), [])

    def test_an_essence_must_give_what_its_step_says(self) -> None:
        self.assertIn("doesn't give 'increased Attack Speed'", self.bad(use="Perfect Essence of Haste", gives="increased Attack Speed"))
        self.assertEqual(self.bad(use="Greater Essence of Haste", gives="increased Attack Speed"), "")
        self.assertIn("The data says", self.bad(use="Greater Essence of Haste"))

    def test_unknown_names_and_steps_are_refused(self) -> None:
        self.assertIn("Omen of Luck", self.bad(use="Chaos Orb", omens=["Omen of Luck"]))
        self.assertIn("isn't a step", self.bad(use="Chaos Orb", next=[{"go": "b"}]))
        self.assertIn("doesn't know", self.bad(use="Orb of Luck"))
        self.assertIn("no craftable base", craft_sim.problems("x", {"base": "Oak Stick", "steps": []})[0])


class WithoutTables(unittest.TestCase):
    """What needs no game tables, so it is tested in a fresh copy too."""

    def test_a_rune_fits_only_the_items_it_names(self) -> None:
        self.assertTrue(craft_sim.fits("Martial Weapon", "Bow", "Bow"))
        self.assertFalse(craft_sim.fits("Martial Weapon", "Wand", "Wand"))
        self.assertTrue(craft_sim.fits("Wand or Staff", "Wand", "Wand"))
        self.assertFalse(craft_sim.fits("All Equipment", "Belt", "Belt"))


Walkthroughs = needs("client items")(Walkthroughs) or unittest.TestCase

if __name__ == "__main__":
    unittest.main()
