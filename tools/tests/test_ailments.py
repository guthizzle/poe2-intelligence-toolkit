#!/usr/bin/env python3
"""Tests of ailments.py on made-up numbers worked out by hand, of what build_check.py and charge_budget.py make of them, and of PoB's part.

  python tools/pob_headless.py setup && python tools/tests/test_ailments.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import ailments as a  # noqa: E402
import build_check as bc  # noqa: E402
import charge_budget  # noqa: E402
from pob_headless import Pob  # noqa: E402

EXAMPLE = HERE.parent.parent / "examples" / "spark-sorceress.xml"
SKILL = {"name": "Bolt", "group": 1, "hits": True, "count": 1, "rate": 1.0, "crit": 20.0, "shock": 0, "shock_s": 8, "shock_mult": 1.5, "ignite": 0, "ignite_s": 4, "ignite_dps": 100,
         "bleed": 0, "bleed_s": 8, "bleed_dps": 0, "poison": 0, "poison_s": 4, "poison_dps": 0, "freeze": 0, "freeze_mult": 1, "electrocute": 0, "cold": 0, "cold_crit": 0,
         "chill_mult": 1, "chill_s": 8, "chill_max": 50, "threshold": 1000, "energy_ps": 0, "energy_max": 0, "triggers_ps": 0, "trigger": ""}
YOU = {"threshold": 1000, "corrupted_blood_immune": False, "slow": 1, "avoid": {}, "lasts": dict.fromkeys(a.KINDS, 100), "effect": dict.fromkeys(a.KINDS, 100),
       "dot": {"physical": 1, "fire": 0.25, "chaos": 1}, "max_hit": {"physical": 2000, "fire": 8000}, "life": 2000, "es": 0}
BASE = {"life_regen": 0, "life_leech": 0, "fire_res": 75, "chaos_res": 0}
WAIT = "Gain a Frenzy Charge when you Freeze or Shock an enemy, no more than once every 3 seconds"


def skill(**more):
    return {**SKILL, **more}


def row(who, line, **more):
    return {"from": who, "line": line, **more}


def result(skills, rows=(), fight=20.0, **more):
    enemy = a.on_enemy(skills, fight)
    for kind, e in enemy.items():
        e["text"] = a.gives(list(rows), kind)
    return {"fight_s": fight, "boss": "full-juice-city", "enemy": enemy, "feeds": a.feeds(list(rows), enemy), "triggers": [], "you": a.on_you(YOU, BASE, list(rows)), **more}


class OnTheEnemy(unittest.TestCase):
    def test_share_of_a_fight(self):
        self.assertAlmostEqual(a.share_up(1, 1.0, 8, 20), 1.0)
        self.assertAlmostEqual(a.share_up(0.25, 1.0, 2, 40), 0.5)       # 2 s in every 4
        self.assertAlmostEqual(a.share_up(1, 0.5, 2, 100), 0.7475)      # half after the first hit, 3 in 4 after every later one
        self.assertEqual(a.share_up(1, 0.0, 8, 20), 0.0)
        self.assertAlmostEqual(a.share_up(3.3, 1.0000000000000002, 2.2, 11.7), 1.0)     # rounding must not end in a complex number

    def test_each_freeze_makes_the_next_one_harder(self):
        r = a.freezes(50, 1, 4, 10)                                     # two hits fill the bar; the next needs twelve
        self.assertEqual((r["count"], r["first_s"], r["share"]), (1, 1.0, 0.4))
        self.assertEqual(a.freezes(50, 1, 4, 18)["count"], 2)           # frozen until 5 s, harder until 15 s: 10 hits of 8.3 and one of 50
        self.assertEqual(a.freezes(0, 1, 4, 10)["count"], 0)

    def test_a_chill_under_30_is_ignored(self):
        self.assertEqual(a.chill_of(skill(cold=290, cold_crit=310)), (20.0, 31.0))
        self.assertEqual(a.chill_of(skill(cold=290, cold_crit=295)), (0.0, 0.0))
        self.assertEqual(a.chill_of(skill(cold=900, cold_crit=900)), (100.0, 50))

    def test_skills_add_up_and_uncounted_ones_do_not(self):
        r = a.on_enemy([skill(shock=10, rate=2), skill(name="Orb", shock=50, rate=1), skill(name="Idle", shock=100, count=0)], 20)["shock"]
        self.assertAlmostEqual(r["per_s"], 0.7)
        self.assertEqual((r["by"], r["magnitude"]), (["Orb", "Bolt"], 30))

    def test_which_settings_are_about_an_ailment(self):
        for var, kind in (("conditionEnemyShocked", "shock"), ("ShockStacks", "shock"), ("conditionEnemyFrozen", "freeze"), ("conditionEnemyBurning", "ignite"),
                          ("conditionEnemyOnShockedGround", None), ("conditionShocked", None), ("usePowerCharges", None)):
            self.assertEqual(a.setting_kind(var), kind, var)

    def test_what_a_text_gives(self):
        for line, there in (("20% chance to Shock", True), ("Drops Shocked Ground while moving", True), ("Immune to Shock", False), ("30% increased Magnitude of Shock you inflict", False),
                            ("Creates a Shockwave", False), ("25% chance on Shocking Enemies to created Shocked Ground", False)):
            self.assertEqual(bool(a.gives([row("Boots", line)], "shock")), there, line)

    def test_a_charm_gives_it_only_when_the_build_sets_it_off(self):
        charm = row("Ember", "Creates Ignited Ground for 4 seconds when used, Igniting enemies as though dealing Fire damage", slot="Charm 1", base="Dousing Charm")
        self.assertIsNone(a.gives([charm, row("Ember", "Used when you become Ignited", slot="Charm 1", base="Dousing Charm"), row("Belt", "30% reduced Duration of Ignite on you")], "ignite"))
        self.assertEqual(a.gives([charm, row("Helmet", "You are always Ignited")], "ignite"), "Ember")


class WhatWaits(unittest.TestCase):
    def test_a_gem_that_waits_for_nothing_fails(self):
        out = bc.Findings()
        bc.ailment_checks("Maps", result([skill()], [row("Combat", WAIT, gem=True)]), True, out)
        f = next(x for x in out if x["id"].startswith("ailment-wait"))
        self.assertEqual(f["level"], "fail")
        self.assertIn("nothing in the build can put on an enemy", f["what"])

    def test_one_that_gets_it_is_fine_and_one_for_packs_warns(self):
        self.assertEqual(result([skill(shock=50)], [row("Combat", WAIT, gem=True)])["feeds"][0]["count"], 10)
        out = bc.Findings()
        bc.ailment_checks("Maps", result([skill(freeze=1)], [row("Combat", WAIT, gem=True)]), True, out)   # 20% of the bar in 20 s
        self.assertEqual([x["level"] for x in out if x["id"].startswith("ailment-wait")], ["warn"])

    def test_triggers(self):
        groups = [{"enabled": True, "gems": [{"name": "Cast on Elemental Ailment"}, {"name": "Comet"}]}]
        comet = lambda **more: a.triggers(groups, [skill(name="Comet", **more)], {"Comet": 1.0})
        self.assertTrue(comet()[0]["off"])
        for trig, level in ((comet(), "fail"), (comet(trigger="Cast on Elemental Ailment", triggers_ps=0.01, energy_max=100), "fail"),
                            (comet(trigger="Cast on Elemental Ailment", triggers_ps=0.5, energy_max=100), "warn"),
                            (comet(trigger="Cast on Elemental Ailment", triggers_ps=0.9, energy_max=100), None)):
            out = bc.Findings()
            bc.ailment_checks("Maps", result([skill()], triggers=trig), True, out)
            self.assertEqual(next((x["level"] for x in out if x["id"].startswith("ailment-trigger")), None), level)

    def test_charges_that_wait_for_a_shock(self):
        found = {"waiting": [{"line": WAIT, "every": 3.0}, {"line": "Gain a Frenzy Charge when you Pin an enemy, no more than once every 3 seconds", "every": 3.0}], "timed": []}
        charge_budget.landed(found, a.on_enemy([skill(shock=20)], 20))
        self.assertEqual([x["every"] for x in found["timed"]], [5.0])       # a Shock every 5 s is slower than the line's own 3 s
        self.assertEqual(len(found["waiting"]), 1)


class TickedSettings(unittest.TestCase):
    def level(self, r, dps=-0.2, value=True, var="conditionEnemyShocked"):
        return bc.ailment_setting(var, value, "shock", r, dps)[0]

    def test_how_often_it_is_really_there(self):
        self.assertEqual(self.level(result([skill()])), "fail")
        self.assertEqual(self.level(result([skill(shock=100)])), "info")
        self.assertEqual(self.level(result([skill(shock=2)])), "fail")               # up for about an eighth of the fight
        self.assertEqual(self.level(result([skill(shock=2)]), dps=-0.04), "info")    # and hardly any damage leans on it
        self.assertEqual(self.level(result([skill(shock=15)])), "warn")              # up for more than half of it
        self.assertEqual(self.level(result([skill()], [row("Boots", "Drops Shocked Ground")])), "warn")

    def test_a_magnitude_the_hits_do_not_reach(self):
        self.assertEqual(self.level(result([skill(shock=100)]), value=50, var="conditionEnemyShockedEffect"), "fail")
        self.assertEqual(self.level(result([skill(shock=100)]), value=30, var="conditionEnemyShockedEffect"), "info")


class OnYou(unittest.TestCase):
    def test_nothing_against_anything(self):
        r = a.on_you(YOU, BASE, [])
        self.assertEqual({k for k, e in r.items() if e["safe"] is False}, set(r))
        self.assertIn("one cold hit of 500", r["freeze"]["does"])
        self.assertIn("600 a second, which kills from full in 3.3 s", r["bleed"]["does"])        # 1,000 x 30% x 2 for moving
        self.assertIn("200 a second, 50% of life in 5 s", r["ignite"]["does"])                   # 4,000 x 20% x a quarter
        self.assertIn("200 a second, 40% of life in 4 s", r["poison"]["does"])
        self.assertIn("50% less to live on", r["corrupted blood"]["does"])

    def test_recovery_and_energy_shield(self):
        self.assertTrue(a.on_you(YOU, {**BASE, "life_leech": 600}, [])["bleed"]["safe"])
        big = a.on_you({**YOU, "es": 8000}, BASE, [])
        self.assertTrue(big["ignite"]["safe"])           # 1,000 of 10,000
        self.assertFalse(big["bleed"]["safe"])           # goes past Energy Shield

    def test_immunity_charms_and_other_peoples_lines(self):
        r = a.on_you({**YOU, "corrupted_blood_immune": True, "avoid": {"freeze": 100, "bleed": 100}}, BASE,
                     [row("Staunching Charm", "Grants Immunity to Bleeding", slot="Charm 1", base="Staunching Charm"), row("Tree", "Minions are Immune to Poison")])
        self.assertEqual([r[k]["safe"] for k in ("freeze", "corrupted blood", "bleed", "poison")], [True, True, None, False])    # a charm runs out

    def test_it_only_ever_warns_and_says_the_worst_first(self):
        out = bc.Findings()
        bc.ailment_checks("Maps", result([skill()]), True, out)
        f = next(x for x in out if x["id"].startswith("ailment-on-you"))
        self.assertEqual(f["level"], "warn")
        self.assertLess(f["what"].index("Bleeding"), f["what"].index("Milder: Corrupted Blood"))


class Engine(unittest.TestCase):
    def test_a_harder_boss_and_an_untouched_build(self):
        with Pob() as pob:
            pob.load(EXAMPLE)
            info = pob.loadout("Endgame (lvl 92)")
            soft, hard = (pob.ailments(["Spark", "Orb of Storms"], None, k)["skills"] for k in (1.0, 2.0))
            for x, y in zip(soft, hard, strict=True):
                self.assertAlmostEqual(y["threshold"], 2 * x["threshold"], delta=2)
            self.assertGreater(max(x["shock"] for x in soft), max(y["shock"] for y in hard))
            r = a.on_boss(pob, info, plain=True)
            self.assertIn("## On you", a.report(r))
            self.assertEqual(r["boss"], "full-juice-city")
            self.assertAlmostEqual(pob.with_settings(without=[])["dps"], info["base"]["dps"])


if __name__ == "__main__":
    unittest.main()
