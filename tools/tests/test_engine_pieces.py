#!/usr/bin/env python3
"""Tests of engine_pieces.py: the heart of an engine goes on first, every piece is measured there, and what Path of Building can't count is listed, not dropped.

  python tools/pob_headless.py setup && python tools/tests/test_engine_pieces.py
"""
import contextlib
import io
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import engine  # noqa: E402
import engine_pieces as ep  # noqa: E402

BUILD = ROOT / "examples" / "lightning-arrow-deadeye.xml"
MANA = "maximum mana"


class Words(unittest.TestCase):
    def test_every_kind_of_piece_has_a_place(self):
        self.assertEqual(ep.places("bases", "Mnemonic Ring", "Lightning Arrow"), ["base: Ring 1 = Mnemonic Ring", "base: Ring 2 = Mnemonic Ring"])
        self.assertEqual(ep.places("runes", "Rune of Reach in Helmets", "Lightning Arrow"), ["rune: Helmet 1 = Rune of Reach"])
        self.assertEqual(ep.places("uniques", "Rite of Passage", "Lightning Arrow"), ["item: Charm 1 = Rite of Passage"])
        self.assertEqual(ep.places("passives", "Magnum Opus (notable)", "Lightning Arrow"), ["anoint: Magnum Opus"])       # no path reaches it
        self.assertIn(ep.BUFF, ep.places("supports", "Atziri's Communion", "Lightning Arrow")[0])                          # it goes on a buff, not on the attack

    def test_the_glossary_gives_lines_for_what_pob_leaves_out(self):
        cat = ep.spelled(["Possessed by Spirit Of The Cat for (10-20) seconds on use"])["Spirit Of The Cat"]
        self.assertIn("30% increased Critical Hit chance", cat)
        self.assertTrue(ep.spelled(["Possessed by Spirit Of The Serpent"])["Spirit Of The Serpent"][0].startswith("Gain 20% of Damage as Extra"))
        self.assertEqual(ep.spelled(["10% increased Attack Speed"]), {})

    def test_a_line_finds_the_setting_it_waits_for(self):
        options = [{"var": "conditionLowLife"}, {"var": "conditionEnemyIsolated"}, {"var": "conditionMoving"}]
        self.assertEqual(ep.settings("30% more Damage while you are on Low Life", options), ["conditionLowLife"])
        self.assertEqual(ep.settings("25% more Damage with Hits against Isolated targets", options), ["conditionEnemyIsolated"])
        self.assertEqual(ep.settings("30% more Damage", options), [])

    def test_the_line_that_stands_for_gear_never_reaches_a_file(self):
        self.assertEqual(ep.unpushed({"tried 1": "+2752 to maximum Mana", "mine": "10% more Damage"}, "+2752 to maximum Mana"), {"mine": "10% more Damage"})


class OnABuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.b = ep.Bench(BUILD, None, cls.tmp.name)
        cls.b.stat = MANA

    @classmethod
    def tearDownClass(cls):
        cls.b.crew.close()
        cls.tmp.cleanup()

    def test_pieces_are_measured_on_the_engine_not_on_the_draft(self):
        b, said = self.b, []
        c = next(c for c in engine.top(b.skill, b.who, len(engine.STATS)) if c["stat"] == MANA)
        ways = ep.heart(b, c)
        self.assertEqual(ways[0], ["passive: +Eldritch Battery"])
        every = {(p.source, engine.event_pairs.bare(p.name)): p for p in ep.pieces(b, c)}
        few = [every[k] for k in (("passives", "Raw Mana"), ("bases", "Mnemonic Ring"), ("uniques", "Dream Fragments"), ("passives", "Magnum Opus"), ("uniques", "Rite of Passage"))]
        r = ep.worked(b, MANA, ways, few, said.append)
        self.assertTrue(any("Eldritch Battery" in x for x in r.heart))
        self.assertGreater(b.pool(r.m), 3800)                                       # the gear it doesn't have yet is stood in for
        self.assertTrue(r.line.endswith("to maximum Mana"))
        by = {p.name: p for p in r.pieces}
        self.assertGreater(b.pool(by["Dream Fragments"].m), b.pool(r.m) * 1.05)      # worth more on a big pool than on a draft's
        self.assertNotIn(r.line, str(ep.unpushed(r.best[0]["loadouts"][0]["custom"], r.line)))
        text = "\n".join(ep.said(b, r, 10))
        blind = text[text.index("NOT MEASURED"):]
        self.assertIn("Magnum Opus", blind)                                          # Path of Building counts nothing of them, so they are named
        self.assertRegex(blind, r"Rite of Passage.*typed in as the glossary says \(Spirit Of The \w+")
        for p in few:
            self.assertIn(re.sub(r" \(.*", "", p.name), text)                        # no piece goes without a word

    def test_a_support_that_has_to_be_fed_is_no_gain_by_itself(self):
        """Zerphi's Infamy takes 50 Glory a use, which most builds never have: PoB counts its damage as always there."""
        fits = mock.patch.object(ep, "pieces", lambda b, c: [ep.Piece("supports", "Vorana's Siege", ["35% increased Area of Effect"], "reaches more", ep.places("supports", "Vorana's Siege", b.skill))])
        with fits, mock.patch.object(ep.obtainable, "fed_by", lambda name: "50 Glory before each use"):
            r = ep.of_own(self.b, "repeats", "passive: +Blinding Strike", lambda x: None)
        self.b.stat = MANA
        p, = r.pieces
        self.assertTrue(p.fed)
        self.assertIn("50 Glory", p.held[0])
        self.assertEqual((r.pile, r.pairs), ([], []))
        self.assertIn("Helps on it (0)", "\n".join(ep.said(self.b, r, 10)))

    def test_a_support_that_sets_something_off_has_no_gem_to_ask_for(self):
        self.assertEqual(ep.helpers("Coursing Current"), [])
        self.assertIn("Pure Brutality", ep.helpers("Eternal Screams"))

    def test_an_engine_of_ones_own(self):
        with mock.patch.object(ep, "pieces", lambda b, c: [ep.Piece("supports", "Vorana's Siege", ["35% increased Area of Effect"], "reaches more", ep.places("supports", "Vorana's Siege", b.skill))]):
            r = ep.of_own(self.b, "repeats", "passive: +Blinding Strike; item: Ring 1 = Dream Fragments", lambda x: None)
        self.b.stat = MANA
        self.assertIn("Dream Fragments in Ring 1", r.heart)
        self.assertTrue(r.pieces[0].m["area"] > r.m["area"])

    def test_a_search_waits_until_every_piece_is_in_or_out(self):
        import paths
        old = os.environ.get("POE2_DATA_DIR")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"POE2_DATA_DIR": tmp}), contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            self.assertEqual(str(paths.data_dir()), tmp)
            p = ep.Piece("uniques", "Dream Fragments", ["(10-15)% increased maximum Mana"], "raises it")
            q = ep.Piece("bases", "Mnemonic Ring", ["(4-6)% increased maximum Mana"], "raises it")
            r = ep.Result(MANA, self.b.plan, self.b.base, [], [p, q], [], [], "", self.b.base, (self.b.plan, self.b.base), [(p, "trades"), (q, "unmeasured")])
            self.assertEqual(len(ep.keep(self.b, MANA, r)), 2)
            self.assertIn("Dream Fragments", ep.undecided(self.b.skill))
            self.assertEqual(ep.decide([self.b.skill, "--in", "Mnemonic Ring", "--out", "Dream Fragments"]), 1)      # out wants a reason
            self.assertIn("1 pieces", ep.undecided(self.b.skill))
            self.assertEqual(ep.decide([self.b.skill, "--out", "Dream Fragments = the other ring carries the resistances"]), 0)
            self.assertEqual(ep.undecided(self.b.skill), "")
            with mock.patch.object(self.b, "who", "another class"):                                                # a second class lists the same pieces again
                ep.keep(self.b, MANA, r)
            self.assertIn("2 pieces", ep.undecided(self.b.skill))
            self.assertEqual(ep.decide([self.b.skill, "--in", "Mnemonic Ring", "--out", "Dream Fragments = the other ring carries the resistances"]), 0)
            self.assertEqual(ep.undecided(self.b.skill), "")
        self.assertEqual(os.environ.get("POE2_DATA_DIR"), old)

    def test_a_search_leaves_on_what_the_engine_rests_on(self):
        heart = ["Eldritch Battery", "Mind of the Council in Helmet", "Rune of Reach in Helmet 1", "Wisdom of the Maji (on it already)", "Dream Fragments in Ring 1", "Scrap Collector"]
        x = {"passives": ["Eldritch Battery"], "items": {"Helmet": "Rarity: UNIQUE\nMind of the Council\nDeath Mask\nRune: Rune of Reach", "Ring 1": "Rarity: RARE\nAnother\nRuby Ring"}}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"POE2_DATA_DIR": tmp}):
            ep.keep(self.b, MANA, ep.Result(MANA, self.b.plan, self.b.base, heart, [], [], [], "", self.b.base, (self.b.plan, self.b.base), []))
            self.assertEqual(ep.undecided(self.b.skill), "")
            self.assertEqual(ep.kept_by_search(x, self.b.skill),
                             {"Eldritch Battery": "passive: Eldritch Battery", "Mind of the Council": "item: Helmet", "Rune of Reach": "rune: Helmet"})      # the ring isn't worn any more
            self.assertEqual(ep.kept_by_search(x, "Another skill"), {})


if __name__ == "__main__":
    unittest.main()
