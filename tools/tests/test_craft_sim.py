#!/usr/bin/env python3
"""The route finder's data: which items a rune fits.

    python tools/tests/test_craft_sim.py

Stdlib only, no network. The rules themselves are tested in projects/craft-planner/tests/test_sim.js.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_sim  # noqa: E402


class WithoutTables(unittest.TestCase):
    """What needs no game tables, so it is tested in a fresh copy too."""

    def test_a_rune_fits_only_the_items_it_names(self) -> None:
        self.assertTrue(craft_sim.fits("Martial Weapon", "Bow", "Bow"))
        self.assertFalse(craft_sim.fits("Martial Weapon", "Wand", "Wand"))
        self.assertTrue(craft_sim.fits("Wand or Staff", "Wand", "Wand"))
        self.assertFalse(craft_sim.fits("All Equipment", "Belt", "Belt"))


if __name__ == "__main__":
    unittest.main()
