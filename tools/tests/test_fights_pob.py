#!/usr/bin/env python3
"""Tests what the fight simulation takes from Path of Building (Pob.parts, Pob.watch) and that a search can judge by it. Needs PoB set up."""
import contextlib
import io
import os
import re
import sys
import tempfile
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

    def test_the_main_skill_beside_others_has_its_own_numbers(self):
        """Its pass is used twice. Full DPS goes on in the same place, so what is taken afterwards would be another skill's (2026-12-31)."""
        main, name = next(r for r in self.pob.parts() if r["main"]), self.info["context"]["main_skill"]
        self.pob.watch([name], [(main["group"], main["nth"])])
        try:
            quick, passive = self.pob.eval(), next(n["id"] for n in self.pob.view()["nodes"] if not n.get("granted"))
            without = self.pob.eval(remove=[passive])
            os.environ["POE2_POB_PLAIN"] = "1"   # PoB's own way, which makes every pass anew
            self.addCleanup(os.environ.pop, "POE2_POB_PLAIN", None)
            with Pob() as plain:
                plain.load(BUILD)
                plain.loadout(NAME)
                plain.watch([name], [(main["group"], main["nth"])])
                for a, b in ((quick, plain.eval()), (without, plain.eval(remove=[passive]))):
                    self.assertEqual((a["skills"], a["parts"]), (b["skills"], b["parts"]))
        finally:
            self.pob.watch()

    def test_a_build_is_simulated_the_same_twice(self):
        a, b = (fights.against(self.pob, self.info, seconds=10) for _ in range(2))
        self.assertEqual(a["cases"], b["cases"])
        self.assertIn("Spark", fights.report(a))

    def test_a_boss_of_the_game_by_name(self):
        weak, strong = (fights.named_boss(self.pob, self.info["base"], "The Rust King", level) for level in (0, 60))
        self.assertEqual((weak["level"], strong["level"]), (5, 60))
        self.assertGreater(strong["takes"], 50 * weak["takes"])
        self.assertIn("The Rust King, level 5", fights.against(self.pob, self.info, monster="the rust king")["against"])
        with self.assertRaises(ValueError):
            fights.named_boss(self.pob, self.info["base"], "Nobody Atall")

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

    def test_a_triggered_support_answers_its_own_skill_only(self):
        """Fan the Flames answers hits of the Wind Skill it supports, not those of the other skill in the build."""
        text = BUILD.read_text(encoding="utf-8")
        gem = '<Gem nameSpec="{}" level="20" quality="0" enabled="true" enableGlobal1="true" enableGlobal2="true" count="1"/>'
        more = '<Skill enabled="true" includeInFullDPS="true" mainActiveSkill="1" slot="">' + gem.format("Twister") + gem.format("Fan The Flames I") + "</Skill>"
        at = [m.end() for m in re.finditer("</Skill>", text)][1]
        with tempfile.TemporaryDirectory() as d, Pob() as pob, contextlib.redirect_stderr(io.StringIO()):
            (Path(d) / "wind.xml").write_text(text[:at] + more + text[at:], encoding="utf-8")
            pob.load(Path(d) / "wind.xml")
            info = pob.loadout(NAME)
            pob.apply(items=[{"slot": "Weapon 1", "raw": "Rarity: RARE\nTry\nHardwood Spear\nImplicits: 0"}, {"slot": "Weapon 2", "raw": ""}])
            rows, told = pob.parts(every=True), fights.facts(pob, info)
            got = fights.simulate(rows, {**told, "main": "Twister"}, info["base"], seconds=20, n=10, cases=("likely",))["cases"]["likely"]["hits_ps"]
        self.assertGreater(got["Spark"], 0)
        self.assertGreater(got["Fan the Flames"], 0)
        self.assertLessEqual(got["Fan the Flames"], got["Twister"])

    def test_a_search_can_judge_by_it(self):
        with fight_average.under("sim", BUILD, NAME), Pob() as pob:
            pob.load(BUILD)
            m = pob.loadout(NAME)["base"]
            again = pob.eval()
        self.assertEqual((m["dps"], m["peak_dps"]), (again["dps"], self.info["base"]["dps"]))
        self.assertEqual(m["dps"], m["sim_likely"])
        self.assertLessEqual(m["sim_low"], m["sim_high"])


class Impales(unittest.TestCase):
    def test_bonestorm_leaves_them_and_the_swarm_takes_them_out(self):
        """The numbers PoB keeps in the gems but shows nowhere: a spike's Impale, the swarm's size, its extra extraction and Armour Break."""
        import make_build
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "impales.xml"
            make_build.make({"class": "Witch", "ascendancy": "Lich", "loadouts": [{"name": "Endgame (lvl 90)", "passives": [], "skills": [
                {"gems": [{"name": "Bonestorm", "level": 20}], "full_dps": True}, {"gems": [{"name": "Ravenous Swarm", "level": 20}, "Excision"]}]}]}, file)
            with Pob() as pob:
                info = pob.load(file)
                spikes, swarm = (next(r for r in pob.parts() if r["name"] == n) for n in ("Bonestorm", "Ravenous Swarm"))
                self.assertEqual((spikes["impales"], spikes["impale_magnitude"], spikes["mult"]), (1, 3.0, 20))
                pob.apply(items=[{"slot": "Ring 1", "raw": "Rarity: RARE\nTry\nIron Ring\nImplicits: 0\n10% increased Impale Magnitude\n20% increased Magnitude of Impales inflicted with Spells"}])
                more = next(r for r in pob.parts() if r["name"] == "Bonestorm")["impale_magnitude"]
                self.assertAlmostEqual(more, 3.9)   # PoB by itself reads only the second line
                self.assertEqual((swarm["extracts"], swarm["bodies"], swarm.get("impales", 0)), (2, 5, 0))
                self.assertGreater(swarm["breaks"], 50)
                self.assertLess(swarm["breaks"], 200)
                played = fights.against(pob, info, seconds=20)
                self.assertGreater(played["cases"]["likely"]["dps_by"]["Impales taken out"], 0)
                self.assertIn("Impales", played["pob_leaves_out"])


if __name__ == "__main__":
    unittest.main()
