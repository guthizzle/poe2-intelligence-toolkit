#!/usr/bin/env python3
"""Tests for `craft_profit.py odds`: bases that also have corrupted mods get their odds, on made-up weights.

  python tools/tests/test_craft_odds.py
"""
import argparse
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_profit  # noqa: E402


ROWS = """base	group	affix	mod	values	ilvl	weight
Made-up Boots	Base	prefix	#% increased Speed	[10]	1	100
Made-up Boots	Base	prefix	#% increased Speed	[20]	40	100
Made-up Boots	Base	prefix	+# to Life	[[5, 9]]	1	300
Made-up Boots	Base	suffix	+#% to Cold	[[6, 10]]	1	500
Made-up Boots	Base	corrupted	#% increased Speed	[5]	1	1000
Plain Boots	Base	prefix	#% increased Speed	[10]	1	100
Plain Boots	Base	prefix	#% increased Speed	[20]	40	100
Plain Boots	Base	prefix	+# to Life	[[5, 9]]	1	300
Plain Boots	Base	suffix	+#% to Cold	[[6, 10]]	1	500
Unknown Boots	Base	prefix	#% increased Speed	[10]	1	1
Unknown Boots	Base	corrupted	#% increased Speed	[5]	1	1000
"""


class Odds(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        weights = Path(folder.name) / "weights.tsv"
        weights.write_text(ROWS, encoding="utf-8")
        patch = mock.patch.object(craft_profit, "WEIGHTS", weights)
        patch.start()
        self.addCleanup(patch.stop)

    def odds(self, pool: str, text: str) -> str:
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            craft_profit.cmd_odds(argparse.Namespace(pool=pool, text=text, ilvl=82, floor=1, min=None))
        return said.getvalue()

    def test_a_base_with_corrupted_mods_answers(self):
        """This stopped with KeyError: 'corrupted' for 63 of the 80 real bases."""
        # first roll 200/1000, or a suffix first (500/1000) and then 200/500
        self.assertIn("floor 1: 40.000%", self.odds("Made-up Boots", "Speed"))

    def test_corrupted_mods_change_nothing(self):
        for text in ("Speed", "Cold", ""):
            self.assertEqual(self.odds("Made-up Boots", text), self.odds("Plain Boots", text))

    def test_placeholder_weights_are_refused_whatever_the_corrupted_ones_say(self):
        with self.assertRaisesRegex(SystemExit, "the real odds are unknown"):
            self.odds("Unknown Boots", "Speed")


if __name__ == "__main__":
    unittest.main()
