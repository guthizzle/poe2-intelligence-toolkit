#!/usr/bin/env python3
"""Tests for spirit_setups.py on a made-up build. Needs PoB: tools/pob_headless.py setup."""
import contextlib
import copy
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import make_build  # noqa: E402
import spirit_setups as ss  # noqa: E402
from pob_headless import Pob  # noqa: E402

NAME = "Endgame (lvl 92)"
AMULET = "Rarity: RARE\nMade Up\nGold Amulet\nItem Level: 82\nImplicits: 1\n15% increased Rarity of Items found\n+10 to maximum Mana\n+20% to Cold Resistance"


class Words(unittest.TestCase):
    def test_what_is_wanted_becomes_a_variant(self):
        self.assertEqual(ss.wanted("Herald of Ash, Magnified Area II"), "skill: +Herald of Ash, Magnified Area II")
        self.assertEqual(ss.wanted("Despair in Blasphemy"), "socket: Despair in Blasphemy")
        self.assertEqual(ss.wanted("item: Ring 1 = Kalandra's Touch"), "item: Ring 1 = Kalandra's Touch")
        self.assertIn("socket: Despair in Blasphemy", ss.curses())
        self.assertFalse([c for c in ss.curses() if "Mark" in c])

    def test_the_cheapest_mix_that_frees_enough_and_nothing_to_spare(self):
        def source(name, spirit, cost, clash=""):
            step = SimpleNamespace(name=name, clashes=lambda other: other.name == clash)
            return SimpleNamespace(step=step, spirit=spirit, cost=cost)
        a, b, c, d = source("a", 30, 0.01), source("b", 30, 0.02, "a"), source("c", 20, 0.03), source("d", 60, 0.2)
        names = [[x.step.name for x in mix] for mix in ss.ways_to_pay([b, a, c, d], 50)]
        self.assertEqual(names[0], ["a", "c"])
        self.assertIn(["d"], names)
        self.assertNotIn(["b", "a"], names, "two sources in one place")
        self.assertFalse([n for n in names if "d" in n and len(n) > 1], "nothing beside what is enough alone")

    def test_a_gem_is_lowered_to_the_attributes_the_build_has(self):
        was = {"str": 50, "dex": 50, "int": 50, "req_str": 10, "req_dex": 20, "req_int": 30}
        def try_it(texts):
            n = int(texts[0].rsplit("= ", 1)[1])
            return texts, {}, {**was, "req_dex": 5 * n}
        got = ss.lowered("skill: +Herald of Ice, Clarity", try_it, was)
        self.assertEqual(got[0], ["skill: +Herald of Ice, Clarity; level: Herald of Ice = 10"])
        self.assertEqual(ss.plainly(got[0][0]), "Herald of Ice, Clarity at level 10, the most its attributes allow")
        self.assertIsNone(ss.lowered("skill: +Herald of Ice", lambda t: (t, {}, {**was, "req_dex": 99}), was))
        self.assertIsNone(ss.lowered("rune: Ring 1 = x", try_it, was))
        turn = lambda *to: mock.Mock(level_out=lambda m: mock.Mock(attributes=[(1, b) for b in to]) if to else None)  # noqa: E731
        short = {**was, "req_dex": 60}
        self.assertEqual([ss.turns_mend(turn(*to), short) for to in ((), ("Dexterity",), ("Dexterity", "Dexterity"))], [False, False, True])


class Whole(unittest.TestCase):
    def test_a_skill_is_paid_for_and_written(self):
        p = copy.deepcopy(make_build.EXAMPLE)
        p["loadouts"][0] |= {"name": NAME}
        p["loadouts"][0]["items"]["Amulet"] = AMULET
        p["loadouts"][0]["custom"] = {"what the gem asks for": "+200 to Dexterity"}
        with tempfile.TemporaryDirectory() as folder:
            build, new = Path(folder) / "build.xml", Path(folder) / "new.xml"
            make_build.make(p, build)
            out = io.StringIO()
            with mock.patch.object(sys, "argv", ["x", str(build), "--want", "Herald of Thunder", "--want", "Nonsense", "-o", str(new)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                self.assertEqual(ss.main(), 0, out.getvalue())
            said = out.getvalue()
            self.assertIn("can't: Nonsense", said)
            self.assertIn("1. Herald of Thunder: ", said)
            self.assertIn("paid with Amulet", said)
            with Pob() as pob:
                pob.load(new)
                self.assertGreaterEqual(pob.loadout(NAME)["base"]["spirit_unreserved"], 0)
                self.assertIn("Herald of Thunder", [g["gems"][0]["name"] for g in pob.view()["groups"] if g["gems"]])


if __name__ == "__main__":
    unittest.main()
