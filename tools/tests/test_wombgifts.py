#!/usr/bin/env python3
"""wombgifts.py with a made-up graph file, exchange and private folder.

    python tools/tests/test_wombgifts.py

Stdlib only, no network. Nothing is written to the real private folder.
"""
from __future__ import annotations

import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import exchange_feed  # noqa: E402
import wombgifts as w  # noqa: E402


class Prices(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = mock.patch.object(w.paths, "private", lambda *x: Path(d.name).joinpath(*x))
        p.start()
        self.addCleanup(p.stop)

    def run_it(self, *args):
        with mock.patch.object(sys, "argv", ["wombgifts.py", *args]), contextlib.redirect_stdout(io.StringIO()):
            w.main()
        return w.saved("prices.json")

    def feed(self, **items):
        with mock.patch.object(exchange_feed, "recent", lambda hours, league: (1798387200, {k.replace("_", " "): (v, 9, hours) for k, v in items.items()})):
            return self.run_it("prices")

    def test_refresh_keeps_what_was_saved_by_hand(self):
        self.feed(Chaos_Orb=.05)
        self.run_it("set", "Absent Amulet", "17", "div", "--from", "4 asks", "--how", "asks")
        self.run_it("set-gift", "Lavish", "2", "chaos", "--from", "asks")
        self.run_it("set-gift", "Lavish", "5", "chaos", "--level", "82", "--from", "asks")
        d = self.feed(Chaos_Orb=.04, Vaal_Orb=.01)
        self.assertEqual((d["items"]["Chaos Orb"], d["gear"]["Absent Amulet"]["div"], d["at"]), (.04, 17, "2026-12-27T16:00:00Z"))
        self.assertEqual([(r["level"], r["chaos"]) for r in d["gifts"]["Currency"]], [(65, 2), (82, 5)])

    def test_chaos_becomes_div(self):
        self.feed(Chaos_Orb=.05)
        self.assertEqual(self.run_it("set", "Breach Ring", "2", "chaos", "--from", "x", "--how", "asks")["gear"]["Breach Ring"]["div"], .1)

    def test_a_feed_without_chaos_changes_nothing(self):
        before = self.feed(Chaos_Orb=.05)
        with self.assertRaises(SystemExit):
            self.feed(Vaal_Orb=1)
        self.assertEqual(w.saved("prices.json"), before)


class Tree(unittest.TestCase):
    def file(self, extra=b""):
        orbits = [1, 12, 24, 24]
        group = struct.pack("<ff9xI", 100, 200, 2) + struct.pack("<IiiI", 7, 0, 0, 1) + struct.pack("<Ii", 8, 0) + struct.pack("<IiiI", 8, 2, 6, 0)
        return struct.pack("<BBB4B", 3, 2, 4, *orbits) + struct.pack("<IQ", 1, 7) + struct.pack("<I", 1) + group + extra

    def test_places_and_links(self):
        place, links = w.graph(self.file())
        self.assertEqual((place["7"], [round(v) for v in place["8"]], links), ((100, 200), [262, 200], {("7", "8")}))

    def test_another_layout_is_refused(self):
        with self.assertRaises(SystemExit):
            w.graph(self.file(b"x"))

    def test_node_text_belongs_to_the_right_node(self):
        lines = ["x", "The Genesis Tree", "More", "Genesis: Belt", "10% more", "More", "Genesis: Belt", "20% more"]
        self.assertEqual(w.texts(lines)["Genesis: Belt", "More"], [["10% more"], ["20% more"]])


if __name__ == "__main__":
    unittest.main()
