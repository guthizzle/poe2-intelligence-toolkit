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

    def test_the_weapon_recipe_becomes_a_walkthrough_and_another_does_not(self) -> None:
        g = craft_sim.weapon(CRAFT)
        self.assertEqual(craft_sim.problems("x", g), [])
        self.assertEqual(g["start"]["mods"][0], {"is": "+# to Level of all Melee Skills", "min": 4.0})
        self.assertEqual(g["steps"][-1]["skip"], {"not": {"damage": 700}})
        self.assertIsNone(craft_sim.weapon({**CRAFT, "materials": []}))

    def test_a_craft_that_redoes_a_weak_bone_line_gets_the_step_for_it(self) -> None:
        g = craft_sim.weapon({**CRAFT, "redo": {"physical": 50, "flat": 60, "elemental": 100}})
        self.assertEqual(craft_sim.problems("x", g), [])
        steps = {s["id"]: s for s in g["steps"]}
        self.assertEqual([s["id"] for s in g["steps"]][3:7], ["reveal", "redo", "last", "repair"])
        self.assertTrue(steps["redo"]["hold"])
        self.assertEqual(steps["redo"]["mark"]["not"]["any"][0]["min"], 50)
        self.assertEqual(steps["last"]["first"]["go"], "redo")
        self.assertNotIn("redo", [s["id"] for s in craft_sim.weapon(CRAFT)["steps"]])

    def test_a_walkthrough_written_by_hand_is_left_alone(self) -> None:
        with tempfile.TemporaryDirectory() as d, mock.patch.object(craft_sim.paths, "private", lambda *p: Path(d, p[-1])):
            Path(d, "steps.json").write_text(json.dumps({"crafts": [CRAFT, {**CRAFT, "id": "mine"}]}), encoding="utf-8")
            Path(d, "guides.json").write_text(json.dumps({"mine": {"steps": []}}), encoding="utf-8")
            self.assertEqual(craft_sim.recipes(), ["x"])
            self.assertEqual(json.loads(Path(d, "guides.json").read_text(encoding="utf-8"))["mine"], {"steps": []})


class WithoutTables(unittest.TestCase):
    """What needs no game tables, so it is tested in a fresh copy too."""

    def test_a_searched_line_becomes_a_condition(self) -> None:
        self.assertEqual(craft_sim.line_of("+4 to Level of all Melee Skills"), {"is": "+# to Level of all Melee Skills", "sum": 4})
        self.assertEqual(craft_sim.line_of("Adds 93 to 142 Fire Damage"), {"is": "Adds # to # Fire Damage", "sum": 235})

    def test_a_rune_fits_only_the_items_it_names(self) -> None:
        self.assertTrue(craft_sim.fits("Martial Weapon", "Bow", "Bow"))
        self.assertFalse(craft_sim.fits("Martial Weapon", "Wand", "Wand"))
        self.assertTrue(craft_sim.fits("Wand or Staff", "Wand", "Wand"))
        self.assertFalse(craft_sim.fits("All Equipment", "Belt", "Belt"))


Walkthroughs = needs("client items")(Walkthroughs) or unittest.TestCase

if __name__ == "__main__":
    unittest.main()
