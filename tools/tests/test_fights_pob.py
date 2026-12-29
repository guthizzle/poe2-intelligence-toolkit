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

    def test_what_pobs_number_leaves_out_stands_beside_it(self):
        q = fights.quote(self.pob, self.info)
        self.assertEqual(q["leaves_out"], ["that several hits of one Spark can land on one target"])
        self.assertLess(q["low"], q["high"])
        self.assertIn("leaves out that several hits of one Spark", fights.beside(q))
        self.assertIn("nothing we know of", fights.beside({"leaves_out": []}))

    def test_echoes_of_a_strike(self):
        """Made-up rows: PoB's skills with a Strike, what empowers it and what gives its charges aren't needed for the arithmetic."""
        row = {"name": "Cut", "id": "x", "part": "", "skill_part": None, "picked": True, "counted": True, "main": True, "count": 1, "plain": 100.0, "crit_hit": 0.0, "crit": 0.0, "lo": 1, "hi": 1, "dot_dps": 0,
               "ailments": {}, "supports": [], "limit": 0, "detonation": 0, "projectiles": 0, "crossbow": False, "shotgun": False, "strike": True, "sustained": False, "minion": False, "triggered": False,
               "speed": 1.0, "hits_ps": 1.0, "mult": 1, "held": False, "cooldown": 0, "cast": 1, "stored": 0, "mana": 0, "life": 0, "mana_ps": 0, "life_ps": 0}
        told = {"main": "Cut", "plan": {}, "chances": {}, "runs_itself": 0, "changes": [], "echoes": [{"name": "Copies", "damage": 0.5, "wait": 0, "after": None, "lasts": 0, "needs": None, "needs_s": 0, "finds": 0,
                "charge": None, "why": "w", "source": "s", "basis": "estimate", "low": 1, "likely": 2, "high": 4}]}
        m = {"mana_unreserved": 1, "mana_regen": 0, "mana_leech": 0, "life": 1, "life_regen": 0, "life_leech": 0}
        got = {c: round(r["dps_by"]["Copies"] / r["dps_by"]["Cut"], 6) for c, r in fights.simulate([row], told, m, seconds=20, n=2)["cases"].items()}
        self.assertEqual(got, {"low": 0.5, "likely": 1.0, "high": 2.0})
        held = fights.simulate([{**row, "sustained": True}], told, m, seconds=20, n=2)["cases"]["likely"]
        self.assertEqual(held["dps_by"]["Copies"], 0)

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
