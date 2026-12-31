#!/usr/bin/env python3
"""Tests tools/crafts.py and tools/item_lines.py: made-up steps, a look at a listing, a saved craft and a sale become one craft, and what keeps it from counting is said.

  python tools/tests/test_whole_crafts.py
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import crafts  # noqa: E402
import outcomes  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402

NOW = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=30)
BASE, START, END = "Dreaming Quarterstaff", ["+3 to Level of all Melee Skills", "Adds 60 to 90 Fire Damage"], ["+3 to Level of all Melee Skills", "Adds 60 to 90 Fire Damage", "+20% to Fire Resistance"]


def at(minutes: float) -> str:
    return f"{NOW + timedelta(minutes=minutes):%Y-%m-%dT%H:%M:%SZ}"


class Whole(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        for p in (mock.patch.object(paths, "data_dir", lambda: Path(d.name)), mock.patch.object(crafts, "material_prices", lambda names, when: {n: 0.5 for n in names if n != "Odd Orb"})):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(records.forget)
        self.sites = {"listing_seen": {BASE: [{"at": at(-5), "level": 80, "div": 2.0, "said": "2 divine", "lines": crafts.lines_in(START)}]},
                      "own_sale": {BASE: [{"at": at(90), "level": None, "div": 9.0, "said": "9 divine", "lines": crafts.lines_in(END)}]}}
        self.runs = [{"id": "run", "craft": "the-craft", "at": at(-600), "base": BASE, "start": "Adds 71 to 80 Fire Damage; +3 to Level of all Melee Skills", "spent": 2.4, "brings": 12.0, "fractures": 0}]

    def step(self, n: int, currency: str = "Exalted Orb", before: list[str] = START, after: list[str] = END, attempt: str = "one", **more) -> None:
        records.add("rolls", {"id": f"{attempt}{n}", "at": at(n), "base": BASE, "item_level": 80, "rarity_before": "rare", "currency": currency, "currency_how": "seen", "uses": 1, "uses_how": "counted", "side": "",
                              "rarity_after": "rare", "sure": "no", "source": "screen", "unread": "", "attempt_id": attempt, "game_version": "1.0.1", "step": "exalt", "item_name": "Doom Pole",
                              "before": " / ".join(before), "after": " / ".join(after), **more})

    def made(self) -> list[dict]:
        with mock.patch.object(crafts, "_others", lambda con, table, *_: crafts.defaultdict(list, self.sites[table])), mock.patch.object(crafts, "planned", lambda runs, *a: PLANNED(self.runs, *a)):
            return crafts.crafts(7)

    def test_from_the_listing_to_the_sale_beside_what_was_said(self):
        self.step(1)
        c, = self.made()
        self.assertEqual((c["cost"], c["profit"], c["plan"]["id"], c["lacks"]), (2.5, 6.5, "run", []))
        self.assertIn("we had said: costs 2.40, brings 12.00", crafts.said(c))
        with mock.patch.object(crafts, "crafts", lambda days: [c]), mock.patch("money.sales", lambda book: []), mock.patch("prices.Book"):
            told, = outcomes.crafts()
        self.assertEqual((told["craft"], told["share"], told["cases"][0]["spent"], told["cases"][0]["said_spent"]), ("the-craft", 0.75, 2.5, 2.4))

    def test_what_is_missing_keeps_it_from_counting(self):
        self.step(1, currency="")
        self.step(2, currency="Odd Orb")
        self.step(3, uses=1, uses_how="at least")
        self.step(4, uses=1, uses_how="at least")      # the same orb again: some in between may have gone unseen
        self.sites["listing_seen"] = {}
        c, = self.made()
        self.assertEqual(c["lacks"], ["base price unknown", "1 materials not seen", "no price for Odd Orb", "1 steps that may have used more orbs than were seen"])
        self.sites["own_sale"], self.runs[0]["fractures"] = {}, 1
        self.sites["listing_seen"] = {BASE: [{"at": at(-5), "level": 80, "div": 2.0, "said": "", "lines": crafts.lines_in(START)}]}
        self.assertEqual(self.made()[0]["lacks"][-2:], ["its plan fractures, which the screen doesn't show", "no sale seen yet"])

    def test_a_reforge_is_free_but_its_mark_is_not(self):
        marked = [*START, "Greater Forgemark"]
        self.step(1, "Sanguine Iron", START, marked, step="mark")
        self.step(2, "", marked, END, step="reforge", uses="", uses_how="")
        c, = self.made()
        self.assertEqual((c["cost"], c["lacks"]), (2.5, []))
        c["steps"] = c["steps"][1:]
        c["steps"][0]["before"] = " / ".join(START)
        self.assertEqual(crafts.lacking(c), ["1 materials not seen"])

    def test_one_sale_belongs_to_one_craft_and_rows_without_an_item_to_none(self):
        self.step(1)
        self.step(2, attempt="two")
        self.step(3, attempt="")
        self.assertEqual([bool(c["sold"]) for c in self.made()], [True, False])

    def test_the_plan_is_the_newest_before_with_the_same_start(self):
        had, begin = crafts.lines_in(START), NOW
        more = [self.runs[0] | {"id": "later", "at": at(5)}, self.runs[0] | {"id": "newer", "at": at(-60)}, self.runs[0] | {"id": "level", "at": at(-1), "start": "Adds 71 to 80 Fire Damage; +4 to Level of all Melee Skills"}]
        self.assertEqual(PLANNED(self.runs + more, BASE, had, begin)["id"], "newer")
        self.assertIsNone(PLANNED(self.runs, "Sacred Maul", had, begin))
        ring = [{"id": "life", "at": at(-9), "base": "Topaz Ring", "start": "+90 to maximum Life"}, {"id": "both", "at": at(-8), "base": "Topaz Ring", "start": "+90 to maximum Life; +20% to Lightning Resistance"}]
        self.assertEqual(PLANNED(ring, "Topaz Ring", crafts.lines_in(["+25% to Lightning Resistance", "+95 to maximum Life"]), begin)["id"], "life")     # what the base itself gives
        self.assertEqual(PLANNED(ring, "Topaz Ring", crafts.lines_in(["+25% to Lightning Resistance", "+30% to Lightning Resistance", "+95 to maximum Life"]), begin)["id"], "both")

    def test_lines_are_the_same_item_with_one_missing_never_with_another_number(self):
        whole = crafts.lines_in([*END, "+10 to Strength"])
        self.assertTrue(crafts.same_item(whole, crafts.lines_in(END)))
        self.assertFalse(crafts.same_item(whole, crafts.lines_in([*END[:2], "+21% to Fire Resistance", "+10 to Strength"])))
        self.assertEqual(crafts.lines_in(["+31(31-33) to Strength", "+9 to [Strength|Strength]"]), {"tostrength": (40.0,)})

    def test_rows_of_the_older_reader_still_load(self):
        records.add("rolls", {"id": "old", "at": at(0), "base": BASE, "item_level": 80, "sure": "no", "attempt_id": ""})
        row, = records.rows("rolls")
        self.assertEqual((row["id"], self.made()), ("old", []))


PLANNED = crafts.planned

if __name__ == "__main__":
    unittest.main()
