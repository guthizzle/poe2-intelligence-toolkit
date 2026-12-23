#!/usr/bin/env python3
"""Tests for tools/uniques_build.py: made-up items for the comparison and corrections, then the built data itself.

  python tools/tests/test_uniques.py
"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
from own_data import needs  # noqa: E402
import uniques_build as ub  # noqa: E402

LUA = """return {
[[
Made Up Ring
Version: Pre 0.4.0
Version: Current
{version:1}Old Ring
{version:2}New Ring
Implicits: 0
{version:1}+(1-2) to maximum Life
{version:2}+(3-4) to maximum Life
Left ring slot: Projectiles Fork
Corrupted
]],[[
Made Up Jewel
Ruby
Variant: Life (Pre 0.4.0)
Variant: Fire
Variant: Cold
{variant:1}+5 to maximum Life
{variant:2}+1 to Level of Fire Skills
{variant:3}+1 to Level of Cold Skills
+(5-10) to Strength
]],
}
"""


def pob(*mods, options=()):
    return {"name": "", "base": "", "mods": [*mods, *options], "options": list(options)}


class Reading(unittest.TestCase):
    def test_pob_items_as_they_drop_now(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ub, "pob_base_classes", lambda: {"Old Ring": "Rings", "New Ring": "Rings", "Ruby": "Jewels"}):
            (Path(tmp) / "ring.lua").write_text(LUA, encoding="utf-8")
            got = ub.pob_uniques(Path(tmp))
        ring, jewel = got[ub.norm_name("Made Up Ring")], got[ub.norm_name("Made Up Jewel")]
        self.assertEqual((ring["base"], ring["options"]), ("New Ring", []))
        self.assertEqual(ring["mods"], ["+(3-4) to maximum Life", "Left ring slot: Projectiles Fork", "Corrupted"])
        self.assertEqual(jewel["options"], ["+1 to Level of Fire Skills", "+1 to Level of Cold Skills"])
        self.assertNotIn("+5 to maximum Life", jewel["mods"])


class MadeInCode(unittest.TestCase):
    def build(self, folder, exclusive, veiled):
        (Path(folder) / "ModItemExclusive.lua").write_text(exclusive, encoding="utf-8")
        (Path(folder) / "ModVeiled.lua").write_text(veiled, encoding="utf-8")
        return ub.made_in_code(Path(folder) / "Uniques")

    def test_modifiers_come_from_the_lists_pob_uses(self):
        ring = ('return { ["PassageUniqueB"] = { affix = "", "Second line first", "and its other half", level = 1 },'
                '["PassageUniqueAmanamuReducedMovementPenalty"] = { affix = "", "Skipped by PoB" }, ["OtherUnique"] = { affix = "", "Another item" } }')
        heart = 'return { ["UniqueHeartA"] = { affix = "", "Of the heart" }, ["UniqueWatcherA"] = { affix = "", "Of the staff" } }'
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.build(d, ring, heart), {"Grip of Kulemak": ["Second line first / and its other half"], "Heart of the Well": ["Of the heart"]})
            with self.assertRaisesRegex(SystemExit, "no longer has modifiers called UniqueHeart"):
                self.build(d, ring, "return { }")


class Comparing(unittest.TestCase):
    def same(self, ours, theirs):
        self.assertIsNone(ub.mod_diff([ours], pob(theirs), "1_0"), f"{ours} / {theirs}")

    def test_the_same_modifier_written_two_ways(self):
        self.same("(50—35)% reduced Critical Hit Chance", "(35-50)% reduced Critical Hit Chance")
        self.same("(-40—-20)% to Lightning Resistance", "-(40-20)% to Lightning Resistance")
        self.same("(-30—30)% to Fire Resistance", "+(-30-30)% to Fire Resistance")
        self.same("Rain Skills fire 1 additional Projectiles", "Rain Skills fire an additional Projectile")
        self.same("Has 4 Augment Sockets (Hidden)", "Corrupted")

    def test_a_changed_number_is_a_difference(self):
        self.assertEqual(ub.mod_diff(["(10—15)% increased Damage"], pob("(10-20)% increased Damage"), "0_5"),
                         {"only_in_1_0": ["(10—15)% increased Damage"], "only_in_pob_0_5": ["(10-20)% increased Damage"]})
        self.assertIsNotNone(ub.mod_diff(["-10% to Fire Resistance"], pob("+10% to Fire Resistance"), "1_0"))

    def test_lines_only_some_copies_have(self):
        choice = ("+4 to Level of Despair Skills", "+4 to Level of Enfeeble Skills")
        self.assertIsNone(ub.mod_diff(["+4 to Level of [Random Curse] Skills"], pob(options=choice), "1_0"))
        self.assertIsNotNone(ub.mod_diff(["+9 to maximum Life"], pob(options=choice), "1_0"), "a real difference still shows")


class Correcting(unittest.TestCase):
    def test_replace_remove_and_add(self):
        fixes = [{"old": "a", "new": "A"}, {"old": "b"}, {"new": "c"}]
        self.assertEqual(ub.corrected(["a", "b"], fixes, "Made Up"), ["A", "c"])

    def test_a_correction_the_source_has_caught_up_with_stops_the_build(self):
        for lines, fix in ((["A"], {"old": "a", "new": "A"}), (["c"], {"new": "c"})):
            with self.assertRaises(SystemExit) as stop:
                ub.corrected(lines, [fix], "Made Up")
            self.assertIn("Made Up", str(stop.exception.code))


class BuiltData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {u["name"]: u for u in map(json.loads, (ub.OUT / "uniques.jsonl").read_text(encoding="utf-8").splitlines())}

    @needs("client items")
    def test_every_difference_is_explained_and_every_blank_says_why(self):
        self.assertEqual([n for n, u in self.rows.items() if u["pob_1_0_diff"] and not u["difference_reason"]], [])
        blank = {n: u["note"] for n, u in self.rows.items() if not u["implicit"] + u["explicit"]}
        self.assertEqual(set(blank), {n for n, u in self.rows.items() if u["stats"] == "not-published"})
        self.assertEqual([n for n, why in blank.items() if not why], [])
        self.assertEqual({u["stats"] for u in self.rows.values()} - {"ranges", "fixed", "not-published"}, set())

    def test_no_range_counts_down(self):
        text = "\n".join(line for u in self.rows.values() for line in u["implicit"] + u["explicit"] + sum(u["cultivated_mods"], []))
        self.assertEqual([m[0] for m in ub.RANGE.finditer(text) if float(m[1]) > float(m[3])], [])

    @needs("client items")
    def test_a_second_name_is_not_a_second_item(self):
        for name, v in json.loads(ub.KNOWN.read_text(encoding="utf-8"))["second_names"].items():
            self.assertNotIn(name, self.rows)
            self.assertIn(name, self.rows[v["is"]]["second_names"])
        self.assertIn("Dancing Mirages Skill", " ".join(self.rows["Vow of Naoma"]["patch_notes_1_0"]))

    @needs("client items")
    def test_the_official_notes_win(self):
        bleed = sum(self.rows["Atziri's Acuity"]["cultivated_mods"], [])
        self.assertIn("(30—50)% increased Magnitude of Bleeding you inflict", bleed)
        self.assertFalse([line for line in bleed if "chance to inflict Bleeding" in line])
        self.assertFalse([n for n, u in self.rows.items() if any(re.search(r"3\) Charm Slot", line) for line in u["implicit"])])

    def test_the_comparison_with_0_5_is_still_there(self):
        self.assertEqual(self.rows["Cracklecreep"]["change_0_5_to_1_0"], "changed-no-note")
        self.assertIn("for 1 second", " ".join(self.rows["Cracklecreep"]["pob_0_5_diff"]["only_in_pob_0_5"]))
        self.assertEqual([n for n, u in self.rows.items() if u["change_0_5_to_1_0"] == "changed-no-note" and not u["pob_0_5_diff"]], [])


if __name__ == "__main__":
    unittest.main()
