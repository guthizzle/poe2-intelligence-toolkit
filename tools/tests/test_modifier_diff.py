#!/usr/bin/env python3
"""Tests of the report on modifiers Path of Building and the game client disagree about (modifier_diff.py). Needs neither.

  python tools/tests/test_modifier_diff.py
"""
import json
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import modifier_diff as md  # noqa: E402


def mod(text, ilvl=65, affix="of Tests", tags=("ring",), domain="item"):
    return {"text": text, "ilvl": ilvl, "affix": affix, "tags": list(tags), "domain": domain}


def one(client: str, pob: str) -> str:
    """Where a pair of texts lands."""
    got = md.compare({"a": mod(client)}, {"a": mod(pob)})
    return "differs" if got["differences"] else "wording" if got["wording"] else "same"


class Texts(unittest.TestCase):
    def test_the_three_faults_of_december_2026_are_found(self):
        """The item data was a client version behind: these three were wrong here and right in Path of Building."""
        self.assertEqual(one("Opening Blows Leech 1% of Physical Attack Damage as Life", "Opening Blows Leech 30% of Physical Attack Damage as Life"), "differs")
        for low, high in ((14, 22), (20, 30)):
            self.assertEqual(one(f"({low}-{high})% increased Movement Speed Penalty while Readied", f"({low}-{high})% reduced Movement Speed Penalty while Readied"), "differs")

    def test_spelling_is_not_a_difference(self):
        for a, b in (("(25-17)% reduced Poison Duration on you", "(17-25)% reduced Poison Duration on you"),
                     ("Gains 0.20 Charges per Second", "Gains 0.2 Charges per Second"), ("+(1—2) to Spirit", "+(1-2) to spirit"),
                     ("Adds 100 Damage", "Adds  100 Damage"), ("One line\nAnother 5", "Another 5\nOne line")):
            self.assertEqual(one(a, b), "same", (a, b))

    def test_other_words_for_the_same_numbers_are_wording(self):
        self.assertEqual(one("(4-8)% increased Spirit Reservation Efficiency of Skills", "(4-8)% increased Spirit Reservation Efficiency"), "wording")

    def test_signs_and_whole_numbers_count(self):
        self.assertEqual(one("+(8-15)% to Fire Resistance", "-(8-15)% to Fire Resistance"), "differs")
        self.assertEqual(one("Adds 100 Damage", "Adds 10 Damage"), "differs")
        self.assertEqual(one("Empower (1-2) additional Attacks", "Empower an additional Attack"), "differs")


class Rest(unittest.TestCase):
    def test_level_name_and_bases_are_compared_too(self):
        got = md.compare({"a": mod("x")}, {"a": mod("x", ilvl=70, affix="of Others", tags=("belt",))})
        self.assertEqual({d["what"] for d in got["differences"]}, {"item level", "name", "where it rolls"})

    def test_what_only_one_side_has(self):
        got = md.compare({"tablet": mod("x", domain="tablet")}, {"rolls": mod("y"), "never": mod("z", tags=())})
        self.assertEqual([r["id"] for r in got["only_pob"]], ["rolls"])
        self.assertEqual(got["only_client"], {"tablet": 1})

    def test_an_explanation_fits_one_kind_of_difference_and_idle_ones_are_named(self):
        got = md.compare({"JewelA": mod("x"), "JewelB": mod("5 x")}, {"JewelA": mod("x", tags=("belt",)), "JewelB": mod("6 x")})
        known = {"Jewel*": {"what": "where it rolls", "right": "both", "why": "same set"}, "Gone": {"what": "text", "right": "client", "why": "old"}}
        new, unused = md.explain(got, known)
        self.assertEqual(([r["id"] for r in new], unused), (["JewelB"], ["Gone"]))

    def test_the_kept_explanations_are_whole(self):
        for key, entry in json.loads(md.KNOWN.read_text(encoding="utf-8")).items():
            re.compile(key.replace("*", ".*"))
            self.assertEqual(set(entry), {"what", "right", "why"}, key)
            self.assertIn(entry["right"], ("client", "pob", "both"), key)


if __name__ == "__main__":
    unittest.main()
