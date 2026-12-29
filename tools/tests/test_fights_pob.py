#!/usr/bin/env python3
"""Tests what the fight simulation takes from Path of Building (Pob.parts, Pob.watch) and that a search can judge by it. Needs PoB set up."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fight_average  # noqa: E402
import fights  # noqa: E402
from pob_headless import Pob  # noqa: E402

BUILD, NAME = HERE / "made-up-build.xml", "Endgame (lvl 90)"


class Parts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pob = Pob()
        cls.pob.load(BUILD)
        cls.info = cls.pob.loadout(NAME)

    @classmethod
    def tearDownClass(cls):
        cls.pob.close()

    def test_hits_and_crits_add_up_to_pobs_hit_damage(self):
        before = self.pob.eval()
        parts = [r for r in self.pob.parts(every=True) if r["picked"] and r["counted"]]
        self.assertAlmostEqual(sum((r["plain"] * (1 - r["crit"] / 100) + r["crit_hit"] * r["crit"] / 100) * r["hits_ps"] * r["count"] for r in parts), before["hit_dps"], delta=before["hit_dps"] * 1e-6)
        self.assertEqual({k: v for k, v in self.pob.eval().items() if k != "parts"}, before, "taking the skills apart changed the build")

    def test_a_watched_skill_comes_with_every_answer(self):
        r = next(r for r in self.pob.parts() if r["main"])
        self.pob.watch(fighters=[(r["group"], r["nth"])])
        got = self.pob.eval()["parts"]
        self.pob.watch()
        self.assertEqual([(x["name"], round(x["plain"], 6)) for x in got], [(r["name"], round(r["plain"], 6))])
        self.assertNotIn("parts", self.pob.eval())

    def test_a_build_is_simulated_the_same_twice(self):
        a, b = (fights.against(self.pob, self.info, seconds=10) for _ in range(2))
        self.assertEqual(a["cases"], b["cases"])
        self.assertIn("Spark", fights.report(a))

    def test_a_search_can_judge_by_it(self):
        with fight_average.under("sim", BUILD, NAME), Pob() as pob:
            pob.load(BUILD)
            m = pob.loadout(NAME)["base"]
            again = pob.eval()
        self.assertEqual((m["dps"], m["peak_dps"]), (again["dps"], self.info["base"]["dps"]))
        self.assertEqual(m["dps"], m["sim_likely"])
        self.assertLessEqual(m["sim_low"], m["sim_high"])


if __name__ == "__main__":
    unittest.main()
