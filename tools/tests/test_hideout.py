#!/usr/bin/env python3
"""Tests hideout.py and its agent tools on made-up decorations: files, places, changes, the check of shapes, and that check_only saves nothing.

  python tools/tests/test_hideout.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(TOOLS), str(TOOLS.parent)]
import decorations  # noqa: E402
import hideout  # noqa: E402
import hideout_models  # noqa: E402
import records  # noqa: E402
from harness.components import hideouts  # noqa: E402

DEVICE = "Throne of the Ruler Map Device"
ROWS = [dict(zip(decorations.COLUMNS, r)) for r in (
    ("1", "Waypoint", "Utility", 0, 2, "", "", "w.ao;w.ao"), ("2", "Stash", "Utility", 0, 0, "", "", ""), ("3", "Ange", "NPCs", 0, 0, "", "", ""), ("4", "Arch", "Garden", 0, 2, "", "", "a.ao;b.ao"),
    ("5", DEVICE, "Utility", 1, 1, "", "", "d.ao"), ("6", "Rug", "Garden", 0, 1, "", "", "r.ao"), ("7", "Oak", "Garden", 0, 1, "", "", "o.ao"))]


def box(wide: float, deep: float, high: float, outline=()) -> dict:
    return {"box": [-wide / 2, wide / 2, -deep / 2, deep / 2, -high, 0], "outline": list(outline)}


class Hideout(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir)}))
        self.enterContext(mock.patch.object(decorations, "table", lambda: [dict(r) for r in ROWS]))
        self.enterContext(mock.patch.object(hideouts, "game_list", decorations.table))
        self.addCleanup(records.forget)
        decorations.sizes({"1": [box(20, 20, 1)] * 2, "2": [box(12, 7, 8)], "4": [box(20, 4, 50), box(20, 4, 50, [[-10, 0, 2], [10, 0, 2]])], "5": [box(100, 50, 40)], "6": [box(30, 30, 0.4)],
                           "7": [box(80, 80, 90)]})
        decorations.own([{"name": n} for n in ("Waypoint", "Stash", "Ange", "Arch", DEVICE, "Rug", "Oak")])

    def layout(self, *pieces: tuple) -> hideout.Layout:
        it = hideout.Layout("Test", "Alps", 7, [{"decoration_id": "1", "name": "Waypoint", "x": 400, "y": 300, "turn": hideout.turned(0), "variation": 0}])
        for name, right, up, *rest in pieces:
            hideout.change(it, "put", name, 0, right, up, *rest)
        return it

    def wrong(self, *pieces: tuple) -> list[str]:
        return hideout.check(self.layout(*pieces))[0]

    def files(self) -> int:
        return len(list((self.dir / "hideout" / "layouts").glob("*")))

    def test_places_are_as_the_player_sees_them(self):
        it = self.layout(("Stash", 100, 0, 90))
        self.assertEqual((it.pieces[1]["x"], it.pieces[1]["y"]), (471, 229))
        self.assertEqual(it.view()[1], {"number": 2, "name": "Stash", "right": 100.4, "up": 0, "facing": 90, "look": 0})
        self.assertEqual((it.pieces[0]["turn"], [hideout.facing(hideout.turned(a)) for a in range(360)]), (57344, [*range(360)]))

    def test_a_file_comes_back_the_same_with_every_twin(self):
        it = self.layout(("Arch", 30, 40), ("Arch", -30, 40, 10, 1), ("Rug", 0, -40))
        file = hideout.write(it, self.dir / "x.hideout")
        self.assertEqual(hideout.read(str(file)).pieces, it.pieces)
        self.assertTrue(file.read_bytes().startswith(b"\xef\xbb\xbf{\n"))

    def test_the_newest_save_counts_and_the_older_stays(self):
        it = self.layout(("Arch", 30, 40), ("Stash", 60, 0))
        hideout.save(it)
        hideout.change(it, "remove", number=2)
        hideout.save(it)
        self.assertEqual([p["name"] for p in hideout.read("TEST").pieces], ["Waypoint", "Stash"])
        self.assertEqual(records.connect("hideout-layouts").execute("select count(*) from hideout_piece").fetchone(), (5,))

    def test_changes(self):
        it = self.layout(("Arch", 30, 40))
        self.assertEqual({k: v for k, v in hideout.change(it, "move", number=2, up=60, look=1).items() if k in ("up", "look", "facing")}, {"up": 59.4, "look": 1, "facing": 0})
        for bad in (("move", "", 3, 1), ("move", "", 1, 5), ("remove", "", 1), ("put", "Arhc", 0, 1, 1), ("put", "Arch"), ("remove", "Stash", 2)):
            with self.assertRaises(SystemExit):
                hideout.change(it, *bad)

    def test_what_touches(self):
        self.assertEqual(self.wrong(("Arch", 60, 0), ("Stash", 60, 1)), ["2 Arch and 3 Stash stand 4.8 into each other"])
        self.assertEqual(self.wrong(("Arch", 60, 0, 0, 1), ("Stash", 60, 1)), [])      # through the opening
        self.assertEqual(self.wrong(("Rug", 60, 0), ("Stash", 60, 0)), [])             # stands on it
        self.assertEqual(self.wrong(("Oak", 60, 0), ("Stash", 60, 25)), [])            # under the crown
        self.assertTrue(self.wrong(("Oak", 60, 0), ("Stash", 60, 5)))

    def test_people_portals_and_the_edge(self):
        self.assertIn("is 0 from where visitors appear in front of Ange", self.wrong(("Ange", 60, 0), ("Stash", 60, -10))[0])
        self.assertIn("stands in front of 2 Stash", self.wrong(("Stash", 60, 0), ("Arch", 60, -10))[0])
        self.assertIn("from a map portal, which needs 12", self.wrong((DEVICE, 0, 75), ("Arch", 21, 38))[0])
        it = self.layout(("Rug", -130, -150))
        it.hideout = "Alpine Plateau Hideout"
        it.pieces[0].update(x=416, y=384)
        hideout.change(it, "move", number=2, right=-130, up=-150)
        self.assertRegex(hideout.check(it)[0][0], r"Rug is -\d+ from the edge")

    def test_names_looks_and_what_is_owned(self):
        it = self.layout(("Arch", 60, 0, 0, 2), ("Stash", -60, 0))
        it.pieces.append({**it.pieces[1], "decoration_id": "99"})
        decorations.own([{"name": "Stash", "status": "gone"}])
        self.assertEqual(hideout.check(it)[0], ["2 Arch: look 2, but it has 2, counted from 0", "3 Stash: not in what the owner has", "4 Arch: hash 99 is no decoration of PoE2"])

    def test_the_agent_tools_save_only_when_told_to(self):
        file = str(hideout.write(self.layout(("Stash", 60, 0)), self.dir / "x.hideout"))
        self.assertFalse(hideouts.save_hideout("Mine", file, check_only=True).data["saved"])
        self.assertEqual(self.files(), 0)
        self.assertEqual(hideouts.save_hideout("Mine", file).data["wrong"], [])
        got = hideouts.set_hideout_piece("mine", "move", number=2, right=70, save_as="Other").data
        self.assertEqual((got["layout"], got["piece"]["right"]), ("Other", 69.3))
        self.assertEqual([r["layout"] for r in hideouts.get_hideout().data["layouts"]], ["Mine", "Other"])
        self.assertEqual(hideouts.get_hideout("Mine").data["pieces"][1]["right"], 59.4)
        self.assertEqual(hideouts.make_hideout_file("Other").data["file"], "Other.hideout")
        hideouts.save_decorations(["Rug"], "gone", check_only=True)
        self.assertIn("6", decorations.owned())
        hideouts.save_decorations(["Rug"], "gone")
        self.assertEqual([r["name"] for r in hideouts.get_decorations(have="missing").data["decorations"]], ["Rug"])

    def test_what_the_agent_tools_refuse(self):
        for work, args, status in ((hideouts.get_hideout, ("nothing",), "not_found"), (hideouts.save_hideout, ("a", "../../etc/passwd"), "invalid"), (hideouts.save_decorations, (["Rgu"],), "invalid"),
                                   (hideouts.save_hideout, ("a", "none.hideout"), "not_found")):
            with self.assertRaises(hideouts.Problem) as e:
                work(*args)
            self.assertEqual(e.exception.status, status)


class Models(unittest.TestCase):
    def test_a_look_is_measured_with_the_parts_it_is_made_of(self):
        kept = {"a.ao": 'x "1 0 0 Metadata/b.ao" walk_circle = "0 1 7.5" walk_tri = "0 0 1 0 0 1"', "Metadata/b.ao": '"Art/c.sm"', "Art/c.sm": "BoundingBox -10 -20 -300 10 20 5"}
        with mock.patch.object(hideout_models, "data", lambda path: kept[path].encode("utf-16-le") if path in kept else None):
            self.assertEqual(hideout_models.size("a.ao"), {"box": [-1, 1, -2, 2, -30, 0.5], "outline": [[0, 1, 7.5], [0, 0, 1, 0, 0, 1]]})
            self.assertIsNone(hideout_models.size("none.ao"))


if __name__ == "__main__":
    unittest.main()
