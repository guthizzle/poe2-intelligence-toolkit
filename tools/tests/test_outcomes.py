#!/usr/bin/env python3
"""Tests tools/outcomes.py and tools/price_told.py on made-up fights, checks and sales in an empty private folder.

  python tools/tests/test_outcomes.py
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gaps  # noqa: E402
import outcomes as oc  # noqa: E402
import paths  # noqa: E402
import price_told  # noqa: E402
import records  # noqa: E402

NOW = datetime(2026, 5, 20, 12, tzinfo=timezone.utc)
BUILD = "builds/Warrior/Slammer/Slammer - dev.xml"


class Folder(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        p = mock.patch.object(paths, "data_dir", lambda: self.dir)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(records.forget)

    def put(self, where: str, *rows: dict) -> None:
        file = self.dir / where
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


class Fights(Folder):
    def setUp(self):
        super().setUp()
        self.put("build-records/builds/1.jsonl", {"id": "slammer", "at": "2026-05-01T00:00:00Z", "name": "Slammer", "files": [{"path": BUILD}]})
        self.status("playing", "2026-05-02T00:00:00Z")
        self.check("aaaa", "2026-05-02 10:00 UTC", (40, 10_000), (60, 40_000))
        self.log("slam", "Warrior", "2026-05-02T09:00:00Z")

    def status(self, status: str, at: str) -> None:
        self.put(f"build-records/status/{at[:10]}.jsonl", {"id": f"BS-{at[:10]}", "at": at, "build": "slammer", "status": status, "why": "x"})

    def check(self, ident: str, made: str, *levels: tuple[int, int]) -> None:
        self.put(f"build-records/receipts/{ident}.json", {"id": ident, "made": made, "path": BUILD, "ok": True, "fingerprint": "x", "pob": "x", "game_version": "1.0.1", "findings": [],
                                                          "loadouts": [{"loadout": f"Level {lv}", "level": lv, "dps": dps, "main_skill": "Slam"} for lv, dps in levels]})

    def log(self, character: str, ascendancy: str, at: str) -> None:
        row = {"id": f"M-{character}", "area": "x", "code": "x", "kind": "map", "level": 40, "character": character, "class": ascendancy, "character_level": 40, "started": at, "ended": at,
               "seconds": 1, "away": 0, "visits": 1, "deaths": 0, "game_version": "1.0.1", "side": ""}
        file = self.dir / "maps" / f"{at[:7]}.tsv"
        file.parent.mkdir(exist_ok=True)
        file.write_text("\t".join(row) + "\n" + "\t".join(map(str, row.values())) + "\n", encoding="utf-8")

    def fight(self, n: int, real: int, level: int = 50, character: str = "slam", at: str = "2026-05-03T00:00", hitting: int = 10) -> None:
        records.add("boss-fights", {"id": f"BF-{n}", "at": f"{at}:{n:02}Z", "boss": "Count Geonor", "area": "x", "area_level": level, "character": character, "seconds": 20, "hitting": hitting, "shielded": 0,
                                    "damage": 1, "dps": 1, "dps_hitting": real, "dps_best": 1, "boss_life": 1000, "life_left": 0, "looks": 9, "reads": 9, "game_version": "1.0.1"})

    def fights(self, sound: bool = True):
        with mock.patch.object(oc.monsters, "trusted", return_value=sound):
            return oc.fights()

    def test_a_fight_stands_beside_what_the_last_check_before_it_promised_at_its_level(self):
        self.check("bbbb", "2026-05-04 10:00 UTC", (40, 90_000), (60, 90_000))   # made after the fight: it promised nothing then
        self.fight(1, 10_000)
        (row,), why = self.fights()
        self.assertEqual((row["build"], row["sure"], row["receipt"], round(row["said"]), row["share"]), ("Slammer", True, "aaaa", 20_000, 0.5))
        self.assertFalse(why)

    def test_what_cant_be_compared_is_left_out_with_its_reason(self):
        self.fight(1, 10_000, hitting=4)
        self.fight(2, 10_000, character="stranger")
        self.fight(3, 10_000, level=80)
        rows, why = self.fights()
        self.assertEqual((rows, sum(why.values()), len(why)), ([], 3, 3))
        self.assertTrue(any("stranger" in w for w in why))
        self.assertEqual(sum(self.fights(sound=False)[1].values()), 3)

    def test_a_build_only_picked_is_a_guess_until_somebody_says_so(self):
        self.status("picked", "2026-05-02T00:00:00Z")
        for n in range(5):
            self.fight(n, 10_000)
        rows, _ = self.fights()
        self.assertEqual(({r["sure"] for r in rows}, oc.by_stage(rows)), ({False}, []))
        with mock.patch.object(sys, "argv", ["outcomes.py", "plays", "slam", "slammer", "--why", "said so"]), contextlib.redirect_stdout(io.StringIO()):
            oc.main()
        (stage,) = oc.by_stage(self.fights()[0])
        self.assertEqual((stage["stage"], stage["n"], stage["share"], stage["off"]), ("levels 41-60", 5, 0.5, True))
        oc._real.cache_clear()
        self.addCleanup(oc._real.cache_clear)
        with mock.patch.object(oc.monsters, "trusted", return_value=True):
            self.assertIn("50% of the damage", oc.at_level(45))
            self.assertEqual(oc.at_level(20), "")
        with mock.patch.object(sys, "argv", ["outcomes.py", "plays", "slam", "none", "--why", "their own"]), contextlib.redirect_stdout(io.StringIO()):
            oc.main()
        rows, why = self.fights()
        self.assertEqual((rows, dict(why)), ([], {"a build of the owner's own, which we promised nothing for": 5}))
        with mock.patch.object(sys, "argv", ["outcomes.py", "plays", "slam", "nothing", "--why", "x"]), self.assertRaises(SystemExit):
            oc.main()


class Misses(Folder):
    def file(self, sales: list[dict]) -> list[str]:
        with mock.patch.object(oc, "fights", return_value=([], None)), mock.patch.object(oc, "sales", return_value=sales), mock.patch.object(oc, "crafts", return_value=[]):
            return oc.file_misses()

    def test_a_part_that_keeps_missing_is_filed_once_and_again_only_for_what_came_after_it_was_closed(self):
        bad = [{"at": "2026-05-01T00:00Z", "kind": "Belts", "share": 0.3, "least": False}] * oc.SALES
        self.assertEqual(self.file(bad[1:]), [])                      # one short of enough
        self.assertEqual(self.file([{**b, "share": 0.8} for b in bad]), [])
        (gap,) = self.file(bad)
        self.assertIn("belts", gaps.tool_gaps()[gap]["reports"][0]["needed"])
        self.assertEqual(self.file(bad), [])
        gaps.close_tool(gap, "learned anew", None)
        self.assertEqual(self.file(bad), [])                          # nothing new since
        self.assertEqual(self.file([{**b, "at": "2999-01-01T00:00Z"} for b in bad]), [gap])


class Told(Folder):
    ITEM = {"id": "i1", "base": "Gold Amulet", "mods": [], "item": {}}

    def test_todays_price_is_saved_once_a_day_while_an_item_is_up(self):
        price = lambda _: (10.0, False, 4.0)  # noqa: E731
        item = {**self.ITEM, "at": NOW}
        self.assertEqual(price_told.freeze([item], price, 5000, NOW, []), 1)
        (row,) = price_told.rows()
        self.assertEqual((row["estimate"], row["sells"], row["how"]), (10.0, 4.0, price_told.ITSELF))
        self.assertEqual(price_told.freeze([item], price, 5000, NOW + timedelta(hours=3)), 0)
        self.assertEqual(price_told.freeze([{**item, "at": NOW + timedelta(hours=25)}], price, 5000, NOW + timedelta(hours=25)), 1)
        self.assertEqual(price_told.freeze([item], price, 5000, NOW + timedelta(hours=60)), 0)   # sold or gone since: today says nothing about then

    def test_the_price_that_counts_is_the_one_from_before_the_sale_and_near_it(self):
        def said(hours, how=price_told.ITSELF):
            return {"how": how, "moment": NOW + timedelta(hours=hours)}
        self.assertEqual(price_told.near([said(-30), said(-3), said(1)], NOW), said(-3))
        self.assertEqual(price_told.near([said(5)], NOW), said(5))
        self.assertEqual(price_told.near([said(-1, price_told.LATER), said(-20)], NOW), said(-20))
        self.assertIsNone(price_told.near([said(-40)], NOW))

    def test_listings_as_they_stood_hold_nothing_from_later(self):
        def look(hours, div, state="up"):
            return {"time": NOW + timedelta(hours=hours), "div": div, "price": f"{div} divine", "search": "s", "state": state}
        found = [{"id": "a", "looks": [look(-5, 9), look(2, 3)], "div": 3, "gone": None}, {"id": "new", "looks": [look(1, 4)], "div": 4, "gone": None}]
        (then,) = price_told.as_it_was(NOW, found)
        self.assertEqual((then["id"], then["div"], len(then["looks"])), ("a", 9, 1))


if __name__ == "__main__":
    unittest.main()
