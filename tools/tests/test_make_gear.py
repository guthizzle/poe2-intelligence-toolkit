#!/usr/bin/env python3
"""Gear made for an idea (make_gear.py): every set legal and the same each time, targets met or said, what can't exist refused by name, and a made-up build in
Path of Building wears what was made. The last part needs PoB: tools/pob_headless.py setup."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gear_fit as gf  # noqa: E402
import make_build  # noqa: E402
import make_gear as mg  # noqa: E402
from pob_headless import Pob  # noqa: E402

CROSSBOW = {"class": "Mercenary", "level": 90, "weapon": "Crossbow", "want": ["to Level of all Projectile Skills", "increased Attack Speed"]}


def line(key, side, tier=1, adds=(0.0,), worth=0.0, group=None):
    return gf.Line(key, side, frozenset({group or key}), tier, adds, worth)


class Solver(unittest.TestCase):
    def fit(self, lines, tiers, have=(0.0,), want=(0.0,)):
        base = gf.Base("b", (0.0,), 0.0, tuple(lines), {"prefix": 3, "suffix": 3})
        f = gf.Fit({"A": gf.Item([base], tiers)}, list(have), list(want))
        f.solve()
        return {x.key for x in f.items["A"].lines}

    def test_a_target_comes_before_a_wish_and_a_wish_before_more_than_the_target(self):
        res = [line(f"res{n}", "suffix", adds=(40.0,)) for n in range(3)]
        wish = line("wish", "suffix", worth=10.0)
        self.assertEqual(len(self.fit([*res, wish], (1,) * 6, want=(80.0,)) & {"res0", "res1", "res2"}), 2)
        self.assertIn("wish", self.fit([*res, wish], (1,) * 6, want=(80.0,)))
        self.assertNotIn("wish", self.fit([*res, wish], (1,) * 6, want=(120.0,)))

    def test_an_item_is_no_better_than_its_grade(self):
        lines = [line(f"{s}{n}t{t}", s, tier=t, worth=10.0 / t, group=f"{s}{n}") for s in ("prefix", "suffix") for n in range(3) for t in (1, 2, 3)]
        got = self.fit(lines, (1, 2, 2, 3))
        self.assertEqual(sorted(x[-1] for x in got), ["1", "2", "2", "3"])


class Made(unittest.TestCase):
    def test_every_class_gets_a_legal_set_that_meets_its_targets(self):
        for name, weapon in (("Warrior", "Two Hand Mace"), ("Ranger", "Bow"), ("Witch", "Wand"), ("Monk", "Warstaff"), ("Druid", "Talisman"), ("Mercenary", "Crossbow")):
            with self.subTest(name):
                r = mg.gear_for({"class": name, "level": 90, "weapon": weapon, "want": ["to maximum Life"], "jewels": 1})
                self.assertEqual(r["illegal"], [])
                self.assertEqual([k for k, t in r["targets"].items() if not t["met"]], [])
                self.assertEqual(set(mg.KINDS) | {"Weapon 1"}, set(r["items"]))
                self.assertEqual(set(r["jewels"]), {"Jewel 1"})

    def test_the_same_needs_make_the_same_gear_and_a_better_grade_better_gear(self):
        first = mg.gear_for(CROSSBOW)
        self.assertEqual(json.dumps(first), json.dumps(mg.gear_for(CROSSBOW)))
        self.assertTrue(any("to Level of all Projectile Skills" in x["text"] for x in first["lines"]["Weapon 1"]))
        tiers = {g: [x["tier"] for rows in mg.gear_for({**CROSSBOW, "grade": g})["lines"].values() for x in rows] for g in ("plain", "best")}
        self.assertGreater(sum(tiers["plain"]) / len(tiers["plain"]), 2)
        self.assertEqual(set(tiers["best"]), {1})

    def test_gear_for_a_low_level_can_be_worn_there(self):
        r = mg.gear_for({"class": "Monk", "level": 30, "weapon": "Warstaff"})
        self.assertEqual((r["grade"], r["illegal"]), ("found", []))
        self.assertNotIn("rarity", r["targets"])
        bases = mg._with_extra(82, False, False).bases
        for slot, x in r["items"].items():
            with self.subTest(slot):
                self.assertLessEqual(bases[x["base"]]["drop_level"], 30)
                self.assertLessEqual(x["level"], mg.item_level(30))

    def test_what_cannot_exist_is_refused_by_name(self):
        r = mg.gear_for({**CROSSBOW, "want": ["to Level of all Projectile Skills", {"line": "increased Movement Speed", "slot": "Belt"}, {"line": "increased Movement Speed", "slot": "Boots", "least": 90},
                                              "Wishes never rolled"], "anoint": "No Such Notable"})
        said = "\n".join(r["refused"])
        for words in ("no rare on Belt rolls it", "90 is above the best roll here, 35", "Wishes never rolled: no rare in any slot", "anoint No Such Notable: no recipe"):
            self.assertIn(words, said)
        self.assertEqual(len(r["refused"]), 4)
        for wrong in ({"class": "Mercenary"}, {**CROSSBOW, "class": "Nobody"}, {**CROSSBOW, "grade": "perfect"}, {**CROSSBOW, "keep": {"Belt": "No Such Belt"}}, {**CROSSBOW, "hope": 1},
                      {**CROSSBOW, "need": {"luck": 5}}, {"class": "Monk", "level": 90, "free": ["Weapon 1"]}):
            with self.subTest(wrong), self.assertRaises(mg.Impossible):
                mg.gear_for(wrong)

    def test_a_target_out_of_reach_is_said_and_not_hidden(self):
        r = mg.gear_for({"class": "Monk", "level": 90, "free": ["Belt"]})
        self.assertFalse(r["targets"]["cold_res"]["met"])
        self.assertIn("SHORT", mg.told(r))

    def test_a_bone_or_essence_line_comes_only_when_asked_for(self):
        needs = {**CROSSBOW, "want": ["Grenades have #% chance to activate a second time"]}
        self.assertIn("a bone gives it", mg.gear_for(needs)["refused"][0])
        r = mg.gear_for({**needs, "extra": ["desecrated"]})
        self.assertEqual((r["refused"], r["illegal"]), ([], []))
        self.assertEqual([x["from"] for x in r["lines"]["Weapon 1"] if x.get("from")], ["desecrated"])
        self.assertTrue(all(sum(x.get("from") == "desecrated" for x in rows) <= 1 for rows in r["lines"].values()))

    def test_what_is_kept_counts_and_stays(self):
        r = mg.gear_for({**CROSSBOW, "keep": {"Belt": "Headhunter"}})
        self.assertEqual(r["items"]["Belt"], {"unique": "Headhunter"})
        self.assertNotIn("Belt", r["lines"])


class InABuild(unittest.TestCase):
    def test_a_build_without_gear_gets_a_set_that_does_more_and_the_copy_wears_it(self):
        with tempfile.TemporaryDirectory() as d:
            bare, out = Path(d) / "bare.xml", Path(d) / "out.xml"
            plan = {"class": "Mercenary", "ascendancy": "Witchhunter", "notes": "made up", "loadouts": [{"name": "Endgame (lvl 90)", "passives": [], "config": {"enemyDistance": 20},
                    "skills": [{"gems": "Galvanic Rounds 18/20", "full_dps": True}], "items": {"Belt": {"unique": "Headhunter"}, "Weapon 1": {"base": "Makeshift Crossbow", "mods": []}}}]}
            make_build.make(plan, bare)
            r = mg.gear_for_build(bare, "Endgame (lvl 90)", {"grade": "good", "life": 0})
            self.assertEqual(r["illegal"], [])
            self.assertGreater(r["after"]["dps"], 5 * r["before"]["dps"])
            self.assertGreater(r["after"]["ehp"], 2 * r["before"]["ehp"])
            self.assertEqual([k for k in ("fire_res", "cold_res", "lightning_res") if not r["targets"][k]["met"]], [])
            self.assertNotIn("Belt", r["lines"])
            mg.write(bare, "Endgame (lvl 90)", r, out)
            with Pob() as pob:
                pob.load(out)
                got = pob.loadout("Endgame (lvl 90)")["base"]
            self.assertAlmostEqual(got["dps"] / r["after"]["dps"], 1, delta=0.01)


if __name__ == "__main__":
    unittest.main()
