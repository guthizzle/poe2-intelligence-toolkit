#!/usr/bin/env python3
"""Tests for tools/roll_reader.py and tools/rolls.py: tooltips to items, items to rolls, rolls to counts.

  python tools/tests/test_rolls.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import browsed
import mods
import records
import roll_reader
import rolls

ARMOUR, STRENGTH = "LocalIncreasedPhysicalDamageReductionRatingPercent", "Strength"


def tooltip(*lines: str, middle: float = 560.0) -> list[list]:
    """Lines as the text reader of Windows gives them, centred. It passes over the small tiers and sides at the two ends."""
    out = []
    for n, line in enumerate(lines):
        x = middle - (8 * len(line)) / 2
        for w in line.split():
            out.append([w, x + 4 * len(w), 100.0 + 24 * n, 14.0, x])
            x += 8 * len(w) + 7
    return out


def orb(name: str) -> list[list]:
    return tooltip(name, "Stack Size: 27/30", "Adds something to an item", "Right click this item then left click another")


# Read off a video of patch 1.0: an Orb of Augmentation on Stocky Mitts, before and after.
BEFORE = tooltip("Stocky Mitts of the Brute", "Gloves: Item Level 2", "Armour: 15", "+8(5-8) to Strength", "35 18")
PLAIN = tooltip("Stocky Mitts of the Brute", "Gloves", "Armour: 15", "+8 to Strength", "18")
AFTER = tooltip("Reinforced Stocky Mitts of the Brute", "Gloves: Item Level 2", "Armour: 18", "22(15-26)% increased Armour",
                "+8(5-8) to Strength")


class Private(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"POE2_DATA_DIR": self.tmp.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(records.forget)
        self.now = 1798500000.0
        self.watcher = roll_reader.Watcher()
        self.watcher.bench = roll_reader.Bench("1.0.1", lambda: self.now)

    def see(self, *tips: list[list], place: tuple[int, int] = (1500, 700)) -> list[str]:
        out = []
        for tip in tips:
            self.now += 2
            out.append(self.watcher.take(tip, place))
        return out


class Reading(unittest.TestCase):
    def test_a_tooltip_with_and_without_details(self) -> None:
        for tip, level, ids in ((BEFORE, 2, ["Strength1"]), (PLAIN, None, ["Strength1"]), (AFTER, 2, [f"{ARMOUR}1", "Strength1"])):
            item = roll_reader.item_of(tip)
            self.assertEqual((item.base, item.rarity, item.level, item.mods, item.unread), ("Stocky Mitts", "magic", level, ids, []))

    def test_a_reader_s_mistakes_are_forgiven(self) -> None:
        item = roll_reader.item_of(tooltip("GRIM GRASP", "ST0CKY MlTTS", "GLOVES: ITEM LEVEL 81", "REQUIRES: LEVEL 1", "95(92-100)% INCREASED ARM0UR",
                                           "+31(31-33) TO STRENCTH"))
        self.assertEqual((item.base, item.rarity, item.level, item.mods), ("Stocky Mitts", "rare", 81, [f"{ARMOUR}7", "Strength8"]))

    def test_a_modifier_of_two_lines_is_one_with_details_and_fits_the_change_without(self) -> None:
        both = roll_reader.item_of(tooltip("Grim Grasp", "Stocky Mitts", "Gloves: Item Level 81", "Requires: Level 1", "40(39-42)% increased Armour",
                                           "+45(42-49) to maximum Life", "95(92-100)% increased Armour"))
        self.assertEqual(both.mods, ["LocalIncreasedArmourAndLife6", f"{ARMOUR}7"])
        a = roll_reader.item_of(tooltip("Grim Grasp", "Stocky Mitts", "Gloves", "Requires: Level 1", "95% increased Armour"))
        a.mods = [f"{ARMOUR}7"]
        b = roll_reader.item_of(tooltip("Grim Grasp", "Stocky Mitts", "Gloves", "Requires: Level 1", "135% increased Armour", "+45 to maximum Life"))
        self.assertEqual(roll_reader.step_between(a, b), roll_reader.Step("exalt", ("LocalIncreasedArmourAndLife6",), (), True))

    def test_a_rare_bow_from_a_video(self) -> None:
        tip = tooltip("Woe Twine", "Warmonger Bow", "Bow: Item Level 82", "Quality: +30%", "Physical Damage: 442-698", "Critical Hit Chance: 8.30%", "Attacks per Second: 1.43",
                      "Requires: Level 77, 163 Dex", "+1 Suffix Modifier allowed", "Adds 39(26-39) to 66(44-66) Physical Damage",
                      "179(170-179)% increased Physical Damage", "79(75-79)% increased Physical Damage", "+177(175-200) to Accuracy Rating",
                      "+4 to Level of all Projectile Skills", "19(17-19)% increased Attack Speed")
        item = roll_reader.item_of(tip)
        self.assertEqual((item.base, item.rarity, item.level, len(item.mods or ()), item.unread), ("Warmonger Bow", "rare", 82, 5, []))

    def test_a_rare_spear_as_windows_read_it(self) -> None:
        top = ("DOOM EDGE", "SWIFT SPEAR")   # the video, older than 1.0.1, says Sword Spear, a name no current list has
        a = roll_reader.item_of(tooltip(*top, "SPEAR: ITEM LEVEL 64", "PHYSICAL DAMAGE: 49-91", "ELEMEVTAL DAMAGE:", "REQUIRES: LEVEL 52. 29 SIE. 72 DEX", "GRANTS SKILL: SPEAR THROW",
                                        "• P'Rtnx 63(50-64)% INCREASED PHYSICAL DAMAGE", "ADDS 1(1-2) TO 5(3-5) FIRE DAMAGE TIO", "ADDS 1(1-2) TO 4(3-4) COLD DAMAGE", "Svrvr• GRANTS 5 LIFE PER ENEMY HIT",
                                        "LEECHES 6.15(6-6.9)% OF PHYSICAL DAMAGE AS LIFE 74", "2(20-22)% INCREASED ATTACK SPEED"))
        self.assertEqual((a.rarity, a.level, len(a.mods or ()), a.unread), ("rare", 64, 6, []))
        b = roll_reader.item_of(tooltip(*top, "SPEAR", "PHYSICAL DAMAGE: 49-91", "REQUIRES: LEVEL 52. 29 72 DEX", "GRANTS SKILL: SPEAR THROW", "63% INCREASED PHYSICAL DAMAGE",
                                        "ADDS 1 TO 5 FIRE DAMACE", "ADDS 1 TO 4 COLD DAMAGE", "2% INCREASED ATTACK SPEED", "LEECHES 6.15% OF PHYSICAL DAMAGE AS LIFE", "GRANTS 5 LiFE PER ENEMY HIT"))
        self.assertEqual((b.level, b.mods, roll_reader.step_between(a, b).kind), (None, None, "same"))
        self.assertIsNone(roll_reader.item_of(tooltip("DOOM EDGE", "SWORD SPEAR", "SPEAR", "REQUIRES: LEVEL 52", "ADDS 1 TO 5 FIRE DAMACE")))

    def test_what_is_no_item(self) -> None:
        self.assertEqual(roll_reader.material_of(orb("Orb of Augmentation")), "Orb of Augmentation")
        self.assertIsNone(roll_reader.item_of(orb("Orb of Augmentation")))
        self.assertIsNone(roll_reader.material_of(AFTER))
        for tip in (tooltip("Waypoint", "Travel to other areas"), tooltip("Grim Grasp", "Stocky Mitts", "Requires: Level 1", "+8 to Strength", "Corrupted")):
            self.assertIsNone(roll_reader.item_of(tip))


class Following(Private):
    def rolled(self) -> list[tuple]:
        return [(r["currency"], r["currency_how"], r["item_level"], r["side"], r["sure"]) for r in records.rows("rolls")]

    def parts(self) -> list[tuple]:
        return [(r["part"], r["modifier_id"]) for r in records.rows("roll-mods")]

    def test_the_augmentation_from_the_video(self) -> None:
        self.assertEqual(self.see(BEFORE, orb("Orb of Augmentation"), AFTER, AFTER, PLAIN)[2:4], ["augment", "same"])
        self.assertEqual(self.rolled(), [("Orb of Augmentation", "seen", "2", "prefix", "yes")])
        self.assertEqual(self.parts(), [("before", "Strength1"), ("landed", f"{ARMOUR}1")])
        self.assertIn("roll-mods", browsed.MONTHLY)

    def test_the_item_level_may_come_later(self) -> None:
        self.see(PLAIN, orb("Orb of Augmentation"), tooltip("Reinforced Stocky Mitts of the Brute", "Gloves", "Requires: Level 1", "22% increased Armour", "+8 to Strength"))
        self.assertEqual(self.rolled(), [])
        self.see(AFTER)
        self.assertEqual(self.rolled(), [("Orb of Augmentation", "seen", "2", "prefix", "yes")])

    def test_a_chaos_orb_used_again_without_another_look_at_it(self) -> None:
        rare = lambda *m: tooltip("Grim Grasp", "Stocky Mitts", "Gloves: Item Level 81", "Requires: Level 1", *m)
        one, two = "95(92-100)% increased Armour", "+31(31-33) to Strength"
        three, plain = "+20(17-20) to Strength", ("95% increased Armour", "+9 to Strength")
        self.see(rare(one, two), orb("Greater Chaos Orb"), rare(one, three))
        self.see(tooltip("Grim Grasp", "Stocky Mitts", "Gloves", "Requires: Level 1", *plain))
        self.assertEqual(self.rolled()[0], ("Greater Chaos Orb", "seen", "81", "", "yes"))
        self.assertEqual(self.parts(), [("before", f"{ARMOUR}7"), ("before", "Strength8"), ("landed", "Strength4"), ("removed", "Strength8"),
                                        ("before", f"{ARMOUR}7"), ("before", "Strength4"), ("landed", "Strength2"), ("removed", "Strength4")])
        self.assertEqual(self.rolled()[1][1], "worked out")

    def test_not_sure_without_the_orb_or_after_looking_at_another(self) -> None:
        self.see(BEFORE, AFTER)
        self.watcher.bench.items = []
        self.see(BEFORE, orb("Orb of Augmentation"), orb("Divine Orb"), AFTER)
        self.assertEqual([r[4] for r in self.rolled()], ["no", "no"])

    def test_a_rune_that_adds_modifiers_keeps_a_roll_out_of_the_count(self) -> None:
        self.see(BEFORE, orb("Orb of Augmentation"), tooltip("Reinforced Stocky Mitts of the Brute", "Gloves: Item Level 2", "Armour: 18", "Can roll Marksman modifiers",
                                                               "22(15-26)% increased Armour", "+8(5-8) to Strength"))
        self.assertEqual([r[4] for r in self.rolled()], ["no"])

    def test_another_item_of_the_same_base_is_no_roll(self) -> None:
        white = tooltip("Stocky Mitts", "Gloves: Item Level 2", "Requires: Level 1")
        self.see(white, orb("Orb of Transmutation"))
        self.assertEqual(self.see(BEFORE, place=(1700, 700)), ["new"])
        self.assertEqual(self.see(BEFORE, place=(1500, 700)), ["same"])
        self.assertEqual(self.rolled(), [])


class Watching(Private):
    def test_it_reads_only_when_the_mouse_rests_on_something_new(self) -> None:
        plate, tip, spot = [roll_reader.INVENTORY.shape], [bytes(range(224)) * 10], [(1500, 700)]
        look = mock.Mock(pointer=lambda: spot[0])
        look.grey.side_effect = lambda place, size: plate[0] if size == (48, 7) else tip[0]
        look.words.return_value = BEFORE
        with mock.patch.object(roll_reader.time, "monotonic", lambda: self.now):
            def run(times: int) -> int:
                for _ in range(times):
                    self.now += 0.5
                    self.watcher.step(look)
                return look.words.call_count
            self.assertEqual(run(1), 0)                       # the mouse has only just arrived
            self.assertEqual(run(9), 1)
            plate[0], tip[0] = bytes(range(168)) * 2, bytes(reversed(tip[0]))   # a tall tooltip now hides the inventory's plate
            self.assertEqual(run(5), 2)
            self.assertEqual(run(20), 2)
            tip[0] = bytes(range(224)) * 10                 # the inventory has been closed since
            self.assertEqual(self.watcher.step(look), roll_reader.IDLE)
            self.assertEqual(run(5), 2)


class Counting(Private):
    def test_expected_adds_up_to_what_was_seen(self) -> None:
        r = {"currency": "Orb of Augmentation", "item_level": 2, "before": ["Strength1"], "landed": [f"{ARMOUR}1"], "removed": []}
        got = rolls.counts("gloves-str", rolls=[r] * 10)
        every = {m["id"]: m for m in mods.load("gloves-str")}
        self.assertEqual(got[f"{ARMOUR}1"]["seen"], 10)
        self.assertAlmostEqual(sum(c["expected"] for c in got.values()), 10)
        self.assertTrue(all(every[i]["generation_type"] == "prefix" and every[i]["ilvl"] <= 2 for i, c in got.items() if c["expected"]))

    def test_the_orb_s_floor_and_what_it_had_leave_modifiers_out(self) -> None:
        r = {"currency": "Perfect Exalted Orb", "item_level": 82, "before": [f"{ARMOUR}7"], "landed": ["Strength8"], "removed": []}
        got = rolls.counts("gloves-str", rolls=[r])
        self.assertEqual(got["Strength1"]["expected"], 0)
        self.assertGreater(got["Strength8"]["expected"], 0)
        more = rolls.counts("gloves-str", {i: 1.0 if i == "Strength8" else 0.0 for i in got}, [r])
        self.assertEqual(more["Strength8"], {"seen": 1, "expected": 1.0})

    def test_few_sightings_move_little(self) -> None:
        self.assertEqual(rolls.factor(0, 0)[0], 1)
        at, low, high = rolls.factor(3, 1)
        self.assertTrue(low < 1 < at < 1.5 < high)
        self.assertGreater(rolls.factor(300, 100)[1], 2)

    def test_from_the_tables(self) -> None:
        self.see(BEFORE, orb("Orb of Augmentation"), AFTER)
        self.assertEqual(rolls.counts("gloves-str")[f"{ARMOUR}1"]["seen"], 1)


if __name__ == "__main__":
    unittest.main()
