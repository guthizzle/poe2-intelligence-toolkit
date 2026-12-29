#!/usr/bin/env python3
"""Tests of build_numbers.py on the example builds: sources add up to PoB's totals, what a slot adds, and what differs between builds.

  python tools/pob_headless.py setup && python tools/tests/test_build_numbers.py
"""
import contextlib
import io
import math
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build_numbers as bn  # noqa: E402
from pob_headless import Pob  # noqa: E402

EXAMPLES = sorted((HERE.parent.parent / "examples").glob("*.xml"))
BOW = next(p for p in EXAMPLES if "arrow" in p.name)
MADE_UP = HERE / "made-up-build.xml"


def run(*args) -> str:
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["build_numbers.py", *map(str, args)]), contextlib.redirect_stdout(out):
        bn.main()
    return out.getvalue()


class Why(unittest.TestCase):
    def test_every_number_of_every_example_adds_up(self):
        for build in EXAMPLES:
            with self.subTest(build.name), Pob() as pob:
                before = pob.load(build)["base"]
                every = pob.explain("*")["found"]
                self.assertGreater(sum(bool(bn.adds_up(f)) for f in every), 40)
                self.assertEqual([(f["name"], bn.wrong(bn.adds_up(f))) for f in every if bn.wrong(bn.adds_up(f))], [])
                self.assertEqual(pob.eval(), before)  # asking changes nothing
                # life as PoB makes it: base x increased x more, from the sources themselves
                part = {f["name"]: bn.adds_up(f) for f in every}
                base, inc, more = (part[f"Life: Total {x}"] for x in ("Base", "Increased", "More"))
                made = base[0][1] * (1 + (inc[0][1] if inc else 0) / 100) * (more[0][1] if more else 1)
                # what is left is what PoB's own lines say was turned into something else
                turned = [float(x[1]) for f in every if f["name"] == "Life: Total" for part in f["parts"] for line in part.get("lines", [])
                          if (x := re.match(r"x ([\d.]+) \(converted", line))]
                self.assertAlmostEqual(made * math.prod(turned), before["life"], delta=made / 100 if turned else 1)

    def test_a_source_left_out_is_seen(self):
        with Pob() as pob:
            pob.load(BOW)
            found = pob.explain("Life: Total Base")["found"][0]
        found["parts"][0]["rows"].pop()
        self.assertEqual(len(bn.wrong(bn.adds_up(found))), 1)

    def test_the_command(self):
        said = run("why", BOW, "life")
        for part in ("Life: Total Base = ", "Life: Total = ", "12 per Level", "(Helmet)", "the sources add up"):
            self.assertIn(part, said)
        self.assertNotIn("DOESN'T", said)
        self.assertIn("the skills add up to PoB's total", run("why", BOW, "full dps"))
        for asked, why in (("a stat nobody has", "explains no number"), ("maximum", "fits")):
            with self.assertRaisesRegex(SystemExit, why):
                run("why", BOW, asked)

    def test_a_named_number_wins_over_the_words_in_it(self):
        names = ["Life: Total", "Life: Total Base", "Life: Recoup", "Damage Taken: Life Loss"]
        self.assertEqual(bn.choose(names, "life total"), ["Life: Total"])
        self.assertEqual(bn.choose(names, "life"), ["Life: Total", "Life: Total Base"])
        self.assertEqual(bn.choose(names, "loss"), ["Damage Taken: Life Loss"])


class Slots(unittest.TestCase):
    def test_each_worn_item_is_measured_alone(self):
        with Pob() as pob:
            base = pob.load(BOW)["base"]
            rows = {r["slot"]: r for r in bn.slots(pob, base)}
            self.assertEqual(pob.eval(), base)
        self.assertEqual(rows["Weapon 1"]["m"]["dps"], 0)
        self.assertEqual(bn.adds(base["dps"], 0), "all of it")
        self.assertLess(rows["Belt"]["m"]["life"], base["life"])
        self.assertEqual((bn.adds(175, 100), bn.adds(0, 0), bn.adds(100, 100)), ("+75%", "0%", "+0%"))


class Compare(unittest.TestCase):
    def test_every_difference_is_named(self):
        a = {"title": "A", "m": dict.fromkeys(dict(bn.ROWS), 1), "facts": {"level": 90}, "settings": {"Is the enemy a Boss?": "None"},
             "skills": {"Spark": "Pierce"}, "items": {"Belt": ("Belt", "x"), "Ring 1": ("Ring", "+10 life")}, "passives": {"1": "Heart", "2": "Lung"}}
        b = {**a, "title": "B", "facts": {"level": 95}, "settings": {"Tailwind Stacks": 5, "custom modifier: 10% more": "on"},
             "skills": {"Spark": "Fork"}, "items": {"Ring 1": ("Ring", "+20 life")}, "passives": {"1": "Heart", "3": "Liver"}}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bn.show_compare([a, b])
        for line in ("[1] 90", "[2] 95", "Is the enemy a Boss?", "[2] not set", "Tailwind Stacks", "custom modifier: 10% more", "[2] Fork",
                     "[2] none", "[1] Ring (version 1: other modifiers)", "[1] 1: Lung", "[2] 1: Liver"):
            self.assertIn(line, out.getvalue())

    def test_real_builds(self):
        said = run("compare", *EXAMPLES[:2])
        self.assertIn("Setup: ", said)
        self.assertIn("main skill", said)
        said = run("compare", MADE_UP, "--all")
        self.assertIn("level", said)
        said = run("compare", BOW, BOW)
        self.assertEqual(said.count("the same"), 5)


class Trees(unittest.TestCase):
    def test_what_each_cluster_only_one_tree_has_is_worth(self):
        spark = next(p for p in EXAMPLES if "spark" in p.name)
        r = bn.compare_trees((spark, "Maps (lvl 80)"), (spark, "Endgame (lvl 92)"))
        early, late = r["trees"]
        ids = [i for c in late["only"] for i in c["passives"]]
        self.assertEqual(len(ids), len(set(ids)))
        with Pob() as pob:
            pob.load(spark)
            base, first = pob.loadout("Endgame (lvl 92)")["base"], late["only"][0]
            self.assertAlmostEqual(first["dps"], 1 - pob.eval(remove=first["passives"])["dps"] / base["dps"])
            mine = {n["id"] for n in pob.view()["nodes"] if not n.get("granted")}
            pob.loadout("Maps (lvl 80)")
            theirs = {n["id"] for n in pob.view()["nodes"] if not n.get("granted")}
        self.assertEqual(set(ids), mine - theirs)
        self.assertEqual({i for c in early["only"] for i in c["passives"]}, theirs - mine)
        said = run("trees", f"{spark}::Maps (lvl 80)", f"{spark}::Endgame (lvl 92)")
        self.assertIn(f"{first['cluster']}: {len(first['passives'])} points", said)
        self.assertIn("Settings: ", said)


class Table(unittest.TestCase):
    def test_every_loadout_skill_and_setting_in_one_go(self):
        said = run("table", BOW, MADE_UP, "--skills", "Lightning Arrow,Fireball", "--with", "enemyIsBoss=None", "--with", "enemyIsBoss=Pinnacle", "--show", "a press = hit_dps * 2", "dps", "ehp")
        self.assertIn("a press", said)
        self.assertRegex(said, r"Fireball isn't an enabled skill of ")
        self.assertEqual(len(re.findall(r"(?m)^.*Lightning Arrow +(?:as saved|enemyIsBoss=\w+) +[\d,]+ .*$", said)), 3)
        with Pob() as pob:
            pob.load(BOW)
            self.assertIn(f"{pob.eval()['ehp']:,.0f}", run("table", BOW, "--show", "ehp"))

    def test_a_wrong_number_is_named(self):
        with self.assertRaisesRegex(SystemExit, "no number is called 'dsp'"):
            run("table", BOW, "--show", "dsp")


if __name__ == "__main__":
    unittest.main()
