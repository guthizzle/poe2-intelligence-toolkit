#!/usr/bin/env python3
"""Tests of charge_budget.py on made-up lines, worked out by hand, and of what PoB says the example gems do.

  python tools/pob_headless.py setup && python tools/tests/test_charge_budget.py
"""
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build_check  # noqa: E402
import charge_budget as cb  # noqa: E402
from pob_headless import Pob  # noqa: E402

TRAITS = {"Engage": ["Attack", "Melee"], "Volley": ["Attack", "Bow", "SkillConsumesFrenzyChargesOnUse"]}


def gem(name, line, skill=None, support=False, inside=()):
    return {"from": name, "line": line, "skill": skill or name, "inside": list(inside) or [skill or name], "support": support, "gem": True, "set": 0}


def other(name, line, which=0, **more):
    return {"from": name, "line": line, "gem": False, "set": which, **more}


ENGAGE = gem("Engage", "Consumes Parried on Hit to grant 2 Frenzy Charges")
STEPS = [{"skill": "Engage", "seconds": 0.5, "set": 1}, {"skill": "Volley", "seconds": 1.0, "set": 2}]


def played(rows, steps=STEPS, most=6, every=False, count=()):
    found = cb.read_charges(rows, "Frenzy", [s["skill"] for s in steps], list(count), TRAITS)
    return found, cb.play(found, steps, most, every)


class Charges(unittest.TestCase):
    def test_a_plain_cycle(self):
        found, r = played([ENGAGE])
        self.assertEqual(found["spend"], ["Volley"])
        self.assertEqual(r["at_use"]["Volley"], {2: 1.0})
        self.assertAlmostEqual(r["gained"]["Engage"], 2 / 1.5, places=3)
        self.assertAlmostEqual(r["spent"], 2 / 1.5, places=3)

    def test_a_gain_for_breaking_armour_comes_once_a_break(self):
        """T-charge-budget-endurance-charges-gained-when-a-stri, by hand: Break Endurance gives 10% x 20 Power = 2 a break."""
        hit = {"skill": "Breaker", "seconds": 1.0, "set": 1}
        slam, totem = {**hit, "skill": "Slam"}, {**hit, "skill": "Totem"}
        rows = [gem("Break Endurance", "10% Surpassing Chance to gain an Endurance Charge per Power of enemies Fully Armour Broken by Supported Skills", "Breaker", support=True)]
        uses = [gem("Slam", "Consumes Fully Broken Armour on enemies to cause 500% more Stun buildup", inside=["Slam", "Totem"])]
        sunder = [gem("Slam", "Inflicts Sundered Armour on hitting Fully Armour Broken targets", inside=["Slam", "Totem"])]
        stands = [gem("Totem", "Totem duration is 8 seconds", inside=["Slam", "Totem"])]

        def gained(steps, rows):
            names = [s["skill"] for s in steps]
            found = cb.read_charges(rows, "Endurance", names, [], {"Breaker": [], "Slam": [], "Totem": ["SkillConsumesEnduranceChargesOnUse"]})
            found["armour"], found["needs"] = cb.armour(rows, names, 1), {"Totem": 3}
            r = cb.play(found, steps, 3, False)
            self.first = r["first"].get("Totem")
            return r["gained"].get("Break Endurance", 0), r["at_use"].get("Totem")
        self.assertAlmostEqual(gained([hit], rows)[0], 2 / 15, places=2)                       # once in 15 s
        self.assertAlmostEqual(gained([hit, slam], rows + uses)[0], 2 / 2, places=2)           # a slam between any two breaks
        self.assertAlmostEqual(gained([hit, slam], rows + sunder)[0], 0, places=2)             # renewed for ever
        rate, found = gained([hit] * 4 + [totem], rows + uses + stands)                        # one totem at a time, up 8 s: every hit after it pays
        self.assertAlmostEqual(rate, 8 / 5, places=2)
        self.assertEqual(found, {3: 1.0})
        self.assertEqual(self.first, 19)   # nothing uses up the first break, so the second comes after 15 s and the next totem slot is at 19
        self.assertLess(gained([hit] * 4 + [totem], rows + sunder + stands)[0], 0.2)

    def test_the_maximum_and_what_is_lost(self):
        _, r = played([ENGAGE], [STEPS[0]] * 4 + [STEPS[1]])
        self.assertEqual(r["at_use"]["Volley"], {6: 1.0})
        self.assertAlmostEqual(r["wasted"], 2 / 3, places=3)

    def test_eternal_mark_gives_a_marks_charges_twice(self):
        mark = gem("Sniper's Mark", "Normal monsters grant 1 Frenzy Charge, Rare monsters grant 2 Frenzy Charges, and Unique monsters grant 2 Frenzy Charges")
        steps = [{"skill": "Sniper's Mark", "seconds": 0.5, "set": 1}, STEPS[1]]
        eternal = gem("Eternal Mark", "Marks from Supported Skills are not Consumed the first time they Activate", "Sniper's Mark", True)
        got = []
        for rows in ([mark], [mark, eternal]):
            found = cb.read_charges(rows, "Frenzy", ["Sniper's Mark", "Volley"], [], {**TRAITS, "Sniper's Mark": ["Mark"]})
            got.append([x["n"] for x in found["per_use"]])
        self.assertEqual(got, [[2.0], [4.0]])
        self.assertEqual(cb.play(found, steps, 6, False)["at_use"]["Volley"], {4: 1.0})

    def test_extra_charges(self):
        half = "50% chance when you gain a Frenzy Charge to gain an additional Frenzy Charge"
        both = [ENGAGE, other("Sword", half, 1), other("Avidity", half)]
        self.assertEqual(played(both)[1]["at_use"]["Volley"], {3: 1.0})              # 100% together, once a gain
        self.assertEqual(played(both, every=True)[1]["at_use"]["Volley"], {4: 1.0})  # once a charge
        self.assertEqual(played([ENGAGE, other("Bow", half, 2)])[1]["at_use"]["Volley"], {2: 1.0})  # the other weapon set
        support = [gem("Profusion", "Supported Skills have 30% chance to grant an additional Charge", "Engage", True),
                   gem("Profusion", "Supported Skills have 15% chance to grant an additional random Charge", "Engage", True)]
        share = played([ENGAGE, *support])[1]["at_use"]["Volley"]
        self.assertAlmostEqual(share[3], 0.35, delta=0.03)
        self.assertEqual(played([ENGAGE, *(dict(s, skill="Mark") for s in support)])[1]["at_use"]["Volley"], {2: 1.0})

    def test_what_waits_is_listed_and_not_counted(self):
        slow = gem("Combat Frenzy", "Gain a Frenzy Charge when you Freeze, Electrocute or Pin an enemy, no more than once every 3 seconds")
        found, r = played([ENGAGE, slow])
        self.assertEqual([x["from"] for x in found["waiting"]], ["Combat Frenzy"])
        self.assertNotIn("Combat Frenzy", r["gained"])
        self.assertAlmostEqual(played([ENGAGE, slow], count=["combat frenzy"])[1]["gained"]["Combat Frenzy"], 1 / 3, places=2)

    def test_marks_and_kills(self):
        line = "Normal and Magic monsters grant 1 Frenzy Charge Rare monsters grant 2 Frenzy Charges Unique monsters grant 3 Frenzy Charges"
        shots = gem("Called Shots", "Applies a socketed Mark to 1 Enemy every five seconds", inside=["Called Shots", "Sniper's Mark"])
        found, r = played([gem("Sniper's Mark", line, inside=["Called Shots", "Sniper's Mark"]), shots])
        self.assertAlmostEqual(r["gained"]["Sniper's Mark"], 0.6, places=2)
        self.assertEqual(played([gem("Sniper's Mark", line)])[0]["waiting"][0]["why"], "Sniper's Mark isn't in the cycle")
        self.assertEqual(played([gem("Rending Dash", line)])[0]["waiting"][0]["why"], "only for the kill")

    def test_a_drain_and_a_line_nobody_can_count(self):
        found, r = played([ENGAGE, gem("Charge Regulation", "Consumes one of each Charge every 2.75 seconds"),
                           other("Mystery", "Gain a Frenzy Charge when the moon is full")], [STEPS[0], *STEPS])
        self.assertAlmostEqual(r["drained"], 1 / 2.75 / 4, places=2)   # charges are held for a quarter of the round, between the two Engages
        self.assertEqual([x["from"] for x in found["uncounted"]], ["Mystery"])

    def test_nothing_gained(self):
        self.assertEqual(played([])[1]["at_use"]["Volley"], {0: 1.0})


class Flasks(unittest.TestCase):
    OWN = [other("Life", "Consumes 10 of 75 Charges on use", slot="Flask 1", base="Ultimate Life Flask")]

    def flask(self, *rows, chalices=()):
        return cb.flasks([*self.OWN, *rows], STEPS, TRAITS, list(chalices))[0]

    def test_income_grows_with_charges_gained(self):
        f = self.flask(other("Tree", "Life Flasks gain 0.5 charges per Second"), other("Boon", "Grants you 0.5 Flask charges per second"),
                       other("Tree", "40% increased Life Flask Charges gained"), other("Tree", "10% increased Flask Charges gained"),
                       other("Tree", "90% increased Mana Flask Charges gained"), other("Tree", "Mana Flasks gain 9 charges per Second"))
        self.assertAlmostEqual(f["gain"], 1.5)

    def test_the_quiver_that_eats_charges(self):
        f = self.flask(other("Quiver", "Bow Attacks consume 12% of your maximum Life Flask Charges if possible to deal added Physical damage", 2))
        self.assertEqual((f["takes"][0]["each"], round(f["takes"][0]["a_second"], 3)), (9, 0.667))

    def test_overflowing_chalice(self):
        """V-0040: an estimate that left this out was wrong."""
        rows = [gem("Uhtred's Rite", "Supported Skills grant Overflowing Chalice for 1 second per 1 second of their cooldown", "Mark", True, ["Called Shots", "Mark"]),
                gem("Called Shots", "Applies a socketed Mark to 1 Enemy every five seconds", inside=["Called Shots", "Mark"])]
        c = cb.chalice(rows, STEPS, {"Mark": 6.0})
        self.assertEqual(c[0]["share"], 1.0)
        self.assertEqual(self.flask(chalices=c)["gain"], 2.0)
        self.assertEqual(cb.chalice(rows[:1], STEPS, {"Mark": 6.0})[0]["share"], 0.0)   # never used


class Engine(unittest.TestCase):
    def test_gems_at_their_level_and_the_page(self):
        with Pob() as pob:
            info = pob.load(HERE.parent.parent / "examples" / "spark-sorceress.xml")
            said = pob.gem_text()
            spark = next(x for g in said["groups"] for x in g["gems"] if x["name"] == "Spark")
            self.assertTrue(any(re.search("Projectiles", s) for s in spark["lines"]), spark)
            self.assertEqual(said["maximum"], {"Power": 3, "Frenzy": 3, "Endurance": 3})
            text, fine = cb.report(cb.budget(pob, info, "Spark", []))
            self.assertTrue(fine)
            with self.assertRaises(ValueError):
                cb.budget(pob, info, "Spark", ["Nothing"])
        self.assertIn("a boss gives no charges for kills", text)

    def test_a_line_about_spending_is_no_source(self):
        want = next(b for a, b, _ in build_check.SUPPLY if a.search("usePowerCharges"))
        self.assertFalse(want.search("Recover 3% of maximum Mana when you consume a Power Charge"))
        self.assertFalse(want.search("Gain 5 Rage if you've consumed a Power Charge in the past 8 seconds"))
        for line in ("Consumes Shock on Hit to grant a Power Charge", "Gain Power Charges instead of Frenzy Charges"):
            self.assertTrue(want.search(line), line)


if __name__ == "__main__":
    unittest.main()
