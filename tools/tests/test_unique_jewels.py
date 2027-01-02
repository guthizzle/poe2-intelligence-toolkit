#!/usr/bin/env python3
"""The unique jewels (unique_jewels.py): which lines, where, and whether such a copy is for sale, with made-up numbers in place of Path of Building.

    python tools/tests/test_unique_jewels.py

Stdlib only, no network, no PoB.
"""
from __future__ import annotations

import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import affix_check  # noqa: E402
import listings  # noqa: E402
import unique_copies as uc  # noqa: E402
import unique_jewels as uj  # noqa: E402

WAS = {"dps": 100.0, "ehp": 1000.0, "mana": 500.0, "life": 400.0, "area": 1.0, "move": 1.0}
RAW = "Rarity: UNIQUE\nMudstone\nDiamond\nVariant: A\nVariant: B\nSelected Variant: 1\nSelected Alt Variant: 1\nImplicits: 0\n{variant:1}Allocates Loud Mud\n{variant:2}Allocates Deep Mud"


def copy(**more) -> uj.Copy:
    made = {"name": "Megalomaniac", "goal": "damage", "lines": ["{enchant}Allocates Loud Mud"], "raw": "", "odds": 300.0, "place": "in place of It"} | more
    return uj.Copy(**{**made, "m": {**WAS, **made.get("m", {})}})


class Lines(unittest.TestCase):
    def test_only_the_lines_of_this_version_count(self):
        raw = "Version: Old\nVersion: Current\nSelected Version: 2\n{version:1}old line\n{version:2}{variant:1}{group:1,2}new line\n{version:1,2}both"
        self.assertEqual(uc.of_today(raw), "{variant:1}{group:1,2}new line\nboth")
        self.assertEqual(uc.choices(uc.of_today(raw)), [["new line"], ["new line"]], "a line of two groups can stand in both places")

    def test_the_best_copy_for_each_goal_line_by_line(self):
        worth = {"Loud Mud": ("dps", 120.0), "Deep Mud": ("ehp", 1300.0), "Wet Mud": ("mana", 900.0), "Dry Mud": ("dps", 50.0)}

        def run(changes):
            out = []
            for c in changes:
                m = dict(WAS)
                for name, (key, value) in worth.items():
                    if f"Allocates {name}" in c["items"][0]["raw"]:
                        m[key] = value
                out.append(m)
            return out
        place = [f"Allocates {n}" for n in worth]
        got = uj.best_copies("Megalomaniac", RAW, [place, place], "Jewel 1", WAS, run)
        said = {(c.goal, len(c.lines)): list(map(uj.told, c.lines)) for c in got}
        self.assertEqual(said["damage", 1], ["Loud Mud"])
        self.assertEqual(said["damage", 2], ["Loud Mud", "Deep Mud"])
        self.assertEqual(said["life", 1], ["Deep Mud"])
        self.assertEqual(said["mana", 1], ["Wet Mud"], "a build with more mana than life is judged on mana too")
        self.assertIn("Allocates Loud Mud\nAllocates Deep Mud", next(c.raw for c in got if (c.goal, len(c.lines)) == ("damage", 2)))

    def test_how_rare_a_copy_is(self):
        same, other = ["a", "b", "c", "d"], ["x", "y"]
        self.assertAlmostEqual(uj.rarity([same, same], [(0, "a")]), 2)
        self.assertAlmostEqual(uj.rarity([same, same], [(0, "a"), (1, "b")]), 6)
        self.assertAlmostEqual(uj.rarity([same, other], [(0, "a"), (1, "x")]), 8)

    def test_a_drawback_comes_with_its_keystone(self):
        seen = []

        def run(changes):
            seen.extend(c["items"][0]["raw"] for c in changes)
            return [{**WAS, "dps": 110.0} for _ in changes]
        got = uj.best_copies("Flesh Crucible", RAW, [["less Armour", "less Damage"], ["Loud", "Deep"]], "Jewel 1", WAS, run, 2)
        self.assertEqual(len(seen), 4)
        self.assertTrue(all("less" in x for x in seen) and all(len(c.lines) == 2 for c in got))


class Owed(unittest.TestCase):
    def test_what_a_build_owes_an_answer(self):
        pays = lambda c: uj.pays(c, WAS)  # noqa: E731
        self.assertEqual(pays(copy(m={"dps": 112.0})), "damage")
        self.assertEqual(pays(copy(m={"dps": 96.0, "ehp": 1150.0})), "life", "15% life for 4% damage: the trade nobody was shown")
        self.assertEqual(pays(copy(m={"dps": 90.0, "ehp": 1150.0})), "")
        self.assertEqual(pays(copy(m={"dps": 103.0})), "")
        self.assertEqual(pays(copy(m={"dps": 112.0, "area": 0.8})), "", "area is damage that PoB counts on one enemy only")
        self.assertEqual(pays(copy(m={"dps": 130.0}, short=["fire resistance 60%"])), "")

    def test_a_copy_nobody_will_find_is_no_reason(self):
        good = {"dps": 140.0}
        self.assertEqual(uj.worth_saying([copy(odds=1.5e8, m=good)], WAS), {})
        self.assertEqual(list(uj.worth_saying([copy(odds=1.5e8, m=good, div=50.0)], WAS)), ["Megalomaniac"], "one is for sale")
        self.assertIn("one drop in 300", uj.line(copy(m=good), WAS))

    def test_the_check_names_each_jewel_with_the_copy_for_sale(self):
        rare, sold = copy(odds=2e4, m={"dps": 130.0}), copy(name="Megalomaniac", m={"dps": 104.0}, div=3.0, sale="1 saved copy for sale")
        with mock.patch.object(uj, "find", lambda *a: ([rare, sold], {})), mock.patch.object(uj, "means", lambda x: "Loud Mud: a longer fuse"):
            said = uj.answer_for(None, {"base": WAS}, {})["Megalomaniac"][0]
        for part in ("+30% damage", "+4% damage", "1 saved copy for sale", "a longer fuse"):
            self.assertIn(part, said)


class OneMore(unittest.TestCase):
    """A fifth socket one point away gave a fire breath build 11% damage, and no search had filled it (2027-01-02)."""
    def asked(self, **gains):
        class Pob:
            def describe(self):
                return {"items": {"Jewel 1": "Rarity: RARE\nMud\nRuby", "Jewel 2": "Rarity: UNIQUE\nMudstone\nDiamond"}}

            def swap_all(self, changes):
                return [{**WAS, **gains} for _ in changes]
        new = uj.Room("Jewel 9", "in a new socket, 1 points away (socket 9)", [9], [4], ["Dull Mud"])
        with mock.patch.object(uj, "rooms", lambda *a: [uj.Room("Jewel 1", "in place of it"), new]), mock.patch.object(uj.upgrades, "worth", lambda m, was: m["dps"] / was["dps"] - 1), \
                mock.patch.object(uj.upgrades, "broken", lambda *a: []):
            return uj.one_more(Pob(), {"base": {**WAS, "chaos_res": 75, "rarity": 100}, "context": {"class": "Mud", "level": 90}}, {"items": []})

    def test_a_jewel_it_already_wears_in_one_more_socket(self):
        self.assertIn("socket 1 in a new socket, 1 points away (socket 9), given back for it: Dull Mud: +11.0% damage", self.asked(dps=111.0)[0])
        self.assertIsNone(self.asked(dps=100.5))


class Sale(unittest.TestCase):
    def test_only_a_copy_with_these_lines_is_this_copy(self):
        day = dt.datetime(2099, 1, 1, tzinfo=dt.timezone.utc)
        row = lambda mods, div, gone=None: {"base": "Mudstone, Diamond", "mods": mods, "div": div, "gone": gone, "time": day}  # noqa: E731
        rows = [row("Grants Loud Affinity | 12% increased Mud {P1}", 30.0), row("Grants Loud Affinity", 2.0), row("Grants Loud Affinity | 20% increased Mud", 9.0, day), row("Grants Loud Affinity | 8% increased Mud", 1.0)]
        raw = "Rarity: UNIQUE\nMudstone\nDiamond\nImplicits: 0\nGrants Loud Affinity\n{range:0.5}(8-14)% increased Mud\nCorrupted"
        with mock.patch.object(listings, "saved", lambda age: rows):
            self.assertEqual(uc.ask_lines(raw)[0], 30.0, "one with a lower roll is another copy, and one that is gone is none")
            self.assertEqual(uc.ask_lines(raw.replace("Loud", "Deep"))[0], None)
            self.assertIn("unknown", uc.ask_lines(raw.replace("Mudstone", "Claystone"))[1])

    def test_gear_gets_the_tags_an_affinity_counts(self):
        """On gear without them Pale Sovereign's Demand gave 90 mana in place of 383 (2027-01-01)."""
        with mock.patch.object(affix_check, "modifier_tags", lambda raw: [(x, i, ["mana"]) for i, x in enumerate(raw.splitlines()) if "Mana" in x]):
            got = affix_check.tagged({"Ring 1": "Ring\n+5 to Mana", "Ring 2": "Ring\nCatalyst: Neural\n+5 to Mana", "Belt": "Belt\n+5 to Life"})
        self.assertEqual(got, {"Ring 1": "Ring\n{tags:mana}+5 to Mana"})


if __name__ == "__main__":
    unittest.main()
