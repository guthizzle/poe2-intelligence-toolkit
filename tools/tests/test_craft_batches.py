#!/usr/bin/env python3
"""Finished craft batches beside their predictions, with made-up results in an empty private folder.

    python tools/tests/test_craft_batches.py

Stdlib only, no network. Nothing is written to the real private folder.
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_batches as cb  # noqa: E402
import own_data  # noqa: E402

SAID = {"cost": 2.0, "results": {"hit": {"p": 0.25, "ask": 20.0}, "miss": {"p": 0.75, "ask": 1.0}}, "share": 0.675, "prices": "made-up prices"}


class FakeBook:
    def __init__(self, as_of=None):
        self.as_of = as_of

    def rate(self, unit):
        return {"d": 1.0, "c": 0.05}[unit]


class Batches(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.asked = []

        def predict(craft, book):
            self.asked.append(book.as_of)
            return SAID
        for name, new in (("predict", predict), ("Book", FakeBook)):
            p = mock.patch.object(cb, name, new)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(cb.paths, "data_dir", lambda: Path(self.folder.name))
        p.start()
        self.addCleanup(p.stop)

    def run_it(self, *args) -> str:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["craft_batches.py", *args]), contextlib.redirect_stdout(out):
            cb.main()
        return out.getvalue()

    def planned(self) -> str:
        return self.run_it("plan", "made-up", "--tries", "8").split()[0]

    def test_a_batch_is_saved_beside_its_prediction(self):
        bid = self.planned()
        self.assertIn("planned, no result yet", self.run_it("show"))
        said = self.run_it("done", bid, "--got", "hit=1", "--got", "miss=7", "--spent", "18d", "--sold", "hit=15d")
        for part in ("saved before the batch", "predicted 2, real 2.25 div", "sold 1 of 8 for 15 div: 75.0% of the predicted ask", "not reported sold: 7"):
            self.assertIn(part, said)
        said = self.run_it("sold", bid, "miss=10c")
        self.assertIn("sold 2 of 8 for 15.5 div", said)
        self.assertIn("profit so far -2.5 div; predicted +15.05", said)
        self.assertIn("2 sales at 73.8% of the predicted ask", self.run_it("show"))
        self.assertIn("Too few to change it", self.run_it("show"))

    def test_without_a_plan_the_prediction_is_labelled(self):
        with self.assertRaisesRegex(SystemExit, "needs --tries and --at"):
            self.run_it("done", "made-up", "--got", "hit=1")
        said = self.run_it("done", "made-up", "--tries", "1", "--at", "2026-12-22T04:00", "--got", "hit=1")
        self.assertIn("worked out AFTERWARDS", said)
        self.assertEqual(f"{self.asked[-1]:%d %H:%M}", "22 04:00")  # prices as they were known then, not today's

    def test_refused(self):
        bid = self.planned()
        for args, why in ((("--got", "hit=1"), "adds up to 1, and the batch has 8"), (("--got", "jackpot=8"), "isn't a result"),
                          (("--got", "miss=8", "--sold", "hit=5d"), "1 sales of 'hit', and the batch made 0"),
                          (("--got", "miss=8", "--spent", "lots"), "isn't a price")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                self.run_it("done", bid, *args)
        self.run_it("done", bid, "--got", "miss=8")
        with self.assertRaisesRegex(SystemExit, "finished already"):
            self.run_it("done", bid, "--got", "miss=8")

    def test_luck(self):
        self.assertAlmostEqual(cb.luck(0, 8, 0.25), 0.1001 + sum(p for p in (0.0865, 0.0231, 0.0038, 0.0004)), places=3)
        self.assertEqual(cb.luck(2, 8, 0.25), 1.0)
        bid = self.planned()
        self.assertIn("UNLIKELY if the odds were right", self.run_it("done", bid, "--got", "hit=7", "--got", "miss=1"))

    def test_nothing_saved(self):
        self.assertIn("No batch saved yet", self.run_it("show"))


@own_data.needs("prices")
class RealCrafts(unittest.TestCase):
    def test_both_kinds_of_craft_are_predicted(self):
        for craft in ("focus-forge", "quarterstaff-haste"):
            said = cb.predict(craft, cb.Book())
            self.assertAlmostEqual(sum(r["p"] for r in said["results"].values()), 1, places=3)
            self.assertGreater(said["cost"], 0)
        with self.assertRaisesRegex(SystemExit, "no craft"):
            cb.predict("made-up", cb.Book())


if __name__ == "__main__":
    unittest.main()
