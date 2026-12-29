#!/usr/bin/env python3
"""Tests of sources.py: which sources prove a line typed into PoB, and when a build is only conditional.

  python tools/tests/test_sources.py
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sources  # noqa: E402

PROVEN, UNPROVEN = sources.PROVEN, sources.UNPROVEN


def finding(ident, level="fail", reason=None, **rests):
    return {"id": ident, "level": level, "what": "typed", "reason": reason, "loadout": "Endgame", **({"rests": rests} if rests else {})}


class Standing(unittest.TestCase):
    def test_first_hand_sources_prove(self):
        for ref in ("R-0090", "gem/sunder", "keyword/sundered-armour", "PV-0011", "data/item-bases/bases.jsonl"):
            self.assertEqual(sources.standing(ref), PROVEN, ref)

    def test_open_tests_and_likely_rows_do_not(self):
        for ref in ("T-0038", "C-0096"):
            self.assertEqual(sources.standing(ref), UNPROVEN, ref)

    def test_what_is_not_here_is_no_source(self):
        for ref in ("R-9999", "gem/no-such-gem", "keyword/no-such-word", "data/no/such.md", "mechanics/no-such-page"):
            self.assertIsNone(sources.standing(ref), ref)

    def test_an_item_base_id_is_read_with_its_capitals(self):
        self.assertEqual(sources.judge("Its base says so (base/FourTwoHandSwordVerisium3b)."), (["base/FourTwoHandSwordVerisium3b"], PROVEN))
        self.assertEqual(sources.judge("base/NoSuchBase"), ([], None))

    def test_a_ledger_row_of_now_has_a_long_id(self):
        row = {"C-179804914214504355": ("combos", {"id": "C-179804914214504355", "confidence": "confirmed"}), "PD-179804914214504355012345": ("pob-deltas", {"confidence": "measured"})}
        with mock.patch.object(sources, "_rows", lambda: row):
            self.assertEqual(sources.judge("Tried in a map (C-179804914214504355).")[0], ["C-179804914214504355"])
            self.assertEqual(sources.judge("Measured, PD-179804914214504355012345")[0], ["PD-179804914214504355012345"])

    def test_the_weakest_source_and_a_guess_decide(self):
        self.assertEqual(sources.judge("Sunder gives it (gem/sunder)."), (["gem/sunder"], PROVEN))
        self.assertEqual(sources.judge("gem/sunder, for the count see T-0038")[1], UNPROVEN)
        self.assertEqual(sources.judge("gem/sunder, how long it lasts is not proven")[1], UNPROVEN)
        self.assertEqual(sources.judge("The official notes say so."), ([], None))


class Weighing(unittest.TestCase):
    def test_a_reason_without_a_source_does_not_excuse_a_typed_line(self):
        rows = [finding("custom-modifier:a@endgame", reason="PoB leaves it out", dps=-0.2), finding("rarity@endgame", reason="a boss set"),
                finding("custom-modifier:b@endgame", reason="gem/sunder", dps=-0.2), finding("custom-modifier:c@endgame", reason="T-0038", dps=-0.5)]
        sources.weigh(rows)
        self.assertEqual([bool(r["reason"]) for r in rows], [False, True, True, True])
        self.assertIn("names no source", rows[0]["what"])
        self.assertEqual([r["id"] for r in sources.leans_on(rows)], ["custom-modifier:c@endgame"])

    def test_a_line_that_only_makes_it_worse_is_nothing_to_lean_on(self):
        rows = [finding("custom-modifier:a@endgame", reason="T-0038", dps=0.05)]
        sources.weigh(rows)
        self.assertEqual(sources.leans_on(rows), [])
        rows = [finding("custom-modifier:a@endgame", reason="half a second lost to the mark", dps=0.05)]
        sources.weigh(rows)
        self.assertTrue(rows[0]["reason"])  # needs no source either

    def test_a_gem_that_stands_in_for_another_is_never_proof(self):
        rows = [finding("not-in-game:armour-break@endgame", reason="Break Endurance does the same (R-0090)")]
        sources.weigh(rows)
        self.assertEqual(len(sources.leans_on(rows)), 1)

    def test_a_setting_nobody_gave_a_source_for(self):
        rows = [finding("condition:multiplierrage@endgame", "warn", dps=-0.67), finding("condition:usefrenzycharges@endgame", "info", dps=-0.1),
                finding("assumption:count-leap-slam@endgame", "warn", dps=-0.82), finding("assumption:c-0001@endgame", "warn")]
        sources.weigh(rows)
        self.assertEqual([r["id"].split("@")[0] for r in sources.leans_on(rows)], ["condition:multiplierrage", "assumption:count-leap-slam"])
        self.assertEqual(sources.amount(rows[0]["rests"]), "DPS -67%")


if __name__ == "__main__":
    unittest.main()
