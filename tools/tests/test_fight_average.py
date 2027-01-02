#!/usr/bin/env python3
"""Tests tools/fight_average.py: the round it plays, and that a rule reaches every number PoB gives. Needs PoB set up."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fight_average as fa  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

BUILD, NAME = HERE / "made-up-build.xml", "Endgame (lvl 90)"
RULE = 'NUMBERS = ("mana", "Spark.duration")\nHITS_ONE_ENEMY = {}\ndef constants(pob):\n    return {"half": 0.5}\ndef share(n, k):\n    return k["half"] if n["Spark.duration"] > 0 else 0\n'


class Round(unittest.TestCase):
    def test_what_stays_up_counts_from_its_delay_to_its_end(self):
        up = lambda u, spent: u["A"]
        self.assertAlmostEqual(fa.play({"A": {"use": 1, "lasts": 100, "delay": 2}}, up, 10, 0, seconds=10), 0.7)
        self.assertAlmostEqual(fa.play({"A": {"use": 1, "lasts": 2, "cooldown": 100}}, up, 10, 0, seconds=10), 0.2)

    def test_it_waits_for_mana(self):
        up = lambda u, spent: u["A"] / 2
        area = {"A": {"use": 1, "lasts": 1000, "most": 2, "mana": 10}}
        self.assertAlmostEqual(fa.play(area, up, 20, 0, seconds=10), (0.5 + 8) / 10)

        self.assertLess(fa.play(area, up, 10, 1, seconds=20), fa.play(area, up, 10, 5, seconds=20))
        self.assertEqual(fa.play(area, up, 5, 5, seconds=20), 0, "it costs more than the whole pool")

    def test_mana_spent_builds_stages_and_an_overlap_keeps_them(self):
        press = {"S": {"use": 1, "lasts": 10, "early": 4}, "B": {"use": 1, "lasts": 1, "mana": 1}}
        full = lambda u, spent: spent["S"] >= 3
        alone = fa.play(press, full, 1000, 100, seconds=60)
        both = fa.play({**press, "S": {**press["S"], "overlap": True}}, full, 1000, 100, seconds=60)
        self.assertGreater(both, alone)


class Rules(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.rule = Path(folder.name) / "rule.py"
        self.rule.write_text(RULE, encoding="utf-8")

    def test_a_build_job_searches_by_the_fight_unless_told_otherwise(self):
        def asks(kind, *words):
            ap = fa.argparse.ArgumentParser()
            with mock.patch("jobs.current", return_value=kind and {"kind": kind}):
                fa.option(ap)
            return ap.parse_args(words).average
        self.assertEqual(asks("build"), Path("sim"))
        self.assertIsNone(asks("build", "--average", "peak"))
        self.assertIsNone(asks("craft"))
        self.assertIsNone(asks(None))
        with mock.patch.dict(os.environ, {fa.RULE: "sim"}):
            self.assertIsNone(asks("build"), "already under it: once is enough")

    def test_several_hits_on_one_enemy_need_an_answer_with_a_source(self):
        def asks(line):
            self.rule.write_text(RULE.replace("HITS_ONE_ENEMY = {}", line), encoding="utf-8")
            try:
                fa.Rule(self.rule)
            except fa.BadRule as e:
                return str(e)
        self.assertIn("doesn't say", asks(""))
        self.assertIn("no measured or game text row", asks('HITS_ONE_ENEMY = {"BallLightningPlayer": 3}'))
        self.assertIn("allows 2", asks('HITS_ONE_ENEMY = {"SparkPlayer": 5}'))
        for fine in ("HITS_ONE_ENEMY = {}", 'HITS_ONE_ENEMY = {"SparkPlayer": 2, "BallLightningPlayer": 1}'):
            self.assertIsNone(asks(fine))

    def test_every_number_is_the_average_inside_and_pobs_own_outside(self):
        def numbers():
            with Pob() as pob:
                pob.load(BUILD)
                base = pob.loadout(NAME)["base"]
                return base, pob.eval(), pob.swap(items=[{"slot": "Belt", "raw": ""}]), pob.with_settings()
        plain = numbers()
        with fa.under(self.rule, BUILD, NAME):
            ruled = numbers()
        for was, now in zip(plain, ruled):
            self.assertAlmostEqual(now["dps"], was["dps"] / 2)
            self.assertAlmostEqual(now["peak_dps"], was["dps"])
            self.assertNotIn("peak_dps", was)
        self.assertNotIn(fa.RULE, os.environ)

    def test_a_rule_that_cannot_work_says_so(self):
        for text, said in (("NUMBERS = (", "SyntaxError"), (RULE.replace("Spark.", "Fireball."), "Fireball.duration"), (RULE.replace('k["half"]', "1 / 0"), "ZeroDivisionError")):
            self.rule.write_text(text, encoding="utf-8")
            with self.subTest(said), self.assertRaisesRegex((fa.BadRule, PobError), said), fa.under(self.rule, BUILD, NAME), Pob() as pob:
                pob.load(BUILD)
                pob.loadout(NAME)

    def test_a_try_the_rule_cannot_judge_is_worth_nothing(self):
        self.rule.write_text('NUMBERS = ("mana",)\nHITS_ONE_ENEMY = {}\ndef share(n, k):\n    return 10 / n["mana"]\n', encoding="utf-8")
        r = fa.Rule(self.rule)
        with self.assertRaises(fa.BadRule):
            r.of({"mana": 0})
        self.assertEqual([r.of({"mana": 20}), r.of({"mana": 0})], [0.5, 0.0])

    def test_a_try_that_loses_a_skill_of_the_rule_is_worth_nothing(self):
        self.rule.write_text('NUMBERS = ("Engage.speed",)\nHITS_ONE_ENEMY = {}\ndef share(n, k):\n    return n["Engage.speed"] / 2\n', encoding="utf-8")
        r = fa.Rule(self.rule)
        with self.assertRaises(fa.BadRule):
            r.of({"skills": {}})
        self.assertEqual([r.of({"skills": {"Engage": {"speed": 1.0}}}), r.of({"skills": {}})], [0.5, 0.0])

    def test_a_tool_starts_again_under_its_rule(self):
        seen = []
        with mock.patch.object(sys, "argv", ["x.py", "a.xml", "--average", str(self.rule), "--keep", "Belt"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(fa.again(lambda: seen.append((sys.argv[1:], os.environ[fa.RULE])) or 0, SimpleNamespace(average=self.rule, build=BUILD, loadout=NAME)), 0)
        self.assertEqual(seen, [(["a.xml", "--keep", "Belt"], str(self.rule.resolve()))])


if __name__ == "__main__":
    unittest.main()
