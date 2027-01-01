#!/usr/bin/env python3
"""Tests where a build's files belong, which of ours are moved, and that a file the player changed or made never is."""
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_place as bp  # noqa: E402

A, B, C, D = ("a" * 32, "b" * 32, "c" * 32, "d" * 32)
PILE, OLD = f"Builds/{bp.VERSION}", f"Builds/{bp.VERSION}/{bp.ARCHIVE}"
WAIT = f"{PILE}/{bp.WAITING}"


def known(name, cls, status, folder="Some Build"):
    return {name: {"path": f"builds/{cls}/{folder}/{name}", "status": status}}


class Place(unittest.TestCase):
    def moved(self, lines, sums, names):
        moves, leave = bp.misplaced(lines, sums, names)
        return [(x, y) for x, y, _ in moves], leave

    def test_each_status_has_its_folder(self):
        for status, top in (("playing", "Witch"), ("picked", "Witch"), ("paused", "Witch"), ("waiting", f"{bp.WAITING}/Witch"), ("rejected", bp.ARCHIVE), ("withdrawn", bp.ARCHIVE)):
            self.assertEqual(bp.on_pc("Toad", "Witch", status)[0], f"{PILE}/{top}/Toad - dev.xml")
        self.assertIn(bp.OFF, bp.on_pc("Toad", "Witch", "rejected")[1])

    def test_ours_moves_by_its_status(self):
        x = "Toad - dev.xml"
        for status, at, to in (("rejected", f"{PILE}/Witch/{x}", f"{OLD}/{x}"), ("waiting", f"{PILE}/Witch/{x}", f"{WAIT}/Witch/{x}"), ("waiting", f"{WAIT}/Odd/{x}", f"{WAIT}/Witch/{x}")):
            self.assertEqual(self.moved([f"{A}  {at}"], {A: f"builds/Witch/Some Build/{x}"}, known(x, "Witch", status))[0], [(at, to)])
        for status in ("playing", "waiting"):       # a picked build may still lie with the waiting ones
            self.assertEqual(self.moved([f"{A}  {WAIT}/Witch/{x}"], {A: f"builds/Witch/Some Build/{x}"}, known(x, "Witch", status)), ([], []))

    def test_the_players_files_never_move(self):
        x = "Toad - dev.xml"
        moves, leave = self.moved([f"{B}  {PILE}/Witch/{x}", f"{C}  {PILE}/Witch/Toad - Live.xml", f"{PILE}/Witch/my own.xml"], {A: f"builds/Witch/Some Build/{x}"}, known(x, "Witch", "rejected"))
        self.assertEqual(moves, [])
        self.assertEqual(len(leave), 2)             # one they changed, and an import that no build has. Their other files: not even named
        self.assertIn("changed it", leave[0])

    def test_nothing_is_overwritten(self):
        x = "Toad - dev.xml"
        moves, leave = self.moved([f"{A}  {PILE}/Witch/{x}", f"{B}  {OLD}/{x}"], {A: f"builds/Witch/Some Build/{x}"}, known(x, "Witch", "rejected"))
        self.assertEqual(moves, [])
        self.assertIn("there already", leave[0])

    def test_in_game_files(self):
        x = "Toad.build"
        names = known(x, "Witch", "rejected")
        self.assertEqual(self.moved([f"{A}  Game/{bp.PLANNER}/{x}"], {A: names[x]["path"]}, names)[0], [(f"Game/{bp.PLANNER}/{x}", f"Game/{bp.OFF}/{x}")])
        self.assertEqual(self.moved([f"{A}  Game/{bp.PLANNER}/{x}"], {A: names[x]["path"]}, known(x, "Witch", None))[0], [])      # status unknown

    def test_a_second_file_of_a_build_is_named(self):
        dev, part = "Toad - dev.xml", "Toad, levels 20 to 40.xml"
        names = {**known(dev, "Witch", "playing", "Toad"), **known(part, "Witch", "playing", "Toad")}
        moves, leave = self.moved([f"{A}  {PILE}/Witch/{dev}", f"{B}  {PILE}/Witch/{part}"], {A: names[dev]["path"], B: names[part]["path"]}, names)
        self.assertEqual(moves, [])
        self.assertIn("loadout", leave[0])

    def test_two_builds_in_one_folder(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(bp.paths, "data_dir", lambda: Path(tmp)), mock.patch.object(bp.paths, "private", lambda *x: Path(tmp, *x)):
            home = Path(tmp, "builds", "Duelist", "Both")
            home.mkdir(parents=True)
            Path(tmp, "archive").mkdir()
            for n in ("One - dev.xml", "Two - dev.xml", "One.build", "Third.build"):
                (home / n).write_text(n)
            states = {"builds/Duelist/Both/One - dev.xml": {"status": "playing"}, "builds/Duelist/Both/Two - dev.xml": {"status": "withdrawn"}}
            with mock.patch.object(bp.builds, "standing", lambda: states):
                _, names = bp.ours()
                self.assertEqual(names["One.build"]["status"], "playing")
                self.assertIsNone(names["Third.build"]["status"])
                self.assertEqual(bp.strays(), [])
                (Path(tmp) / "builds" / "trial-blind").mkdir()
                self.assertEqual(len(bp.strays()), 1)
            self.assertEqual(bp.wrong(home / "One - dev.xml"), "")
            self.assertIn("builds/<Class>/<Build>/", bp.wrong(Path(tmp, "builds", "One - dev.xml")))
        self.assertEqual(bp.wrong(Path("/elsewhere/One - dev.xml")), "")      # a copy outside the private folder

    def test_ours_stands_beside_their_import(self):
        live, dev, part = "Toads - Live.xml", "Big Toad - dev.xml", "Big Toad, levels 20 to 40.xml"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(bp.paths, "data_dir", lambda: Path(tmp)), mock.patch.object(bp.paths, "private", lambda *x: Path(tmp, *x)):
            home = Path(tmp, "builds", "Witch", "Big Toad")
            home.mkdir(parents=True)
            Path(tmp, "archive").mkdir()
            for n in (dev, part, live, "Big Toad.build"):
                (home / n).write_text(n)
            sum_of = {n: bp.hashlib.md5((home / n).read_bytes()).hexdigest() for n in (dev, part, live, "Big Toad.build")}
            at = [f"{PILE}/Witch/Toads - Live.xml", f"{PILE}/Witch/{dev}", f"Game/{bp.PLANNER}/Big Toad.build"]
            lines = [f"{sum_of[PurePosixPath(a).name]}  {a}" for a in at]
            states = {f"builds/Witch/Big Toad/{dev}": {"id": "big-toad", "status": "waiting"}}
            with mock.patch.object(bp.builds, "standing", lambda: states):
                moves, leave = self.moved(lines, *bp.ours())
                self.assertEqual((moves, leave), ([(at[1], f"{PILE}/Witch/Toads - dev.xml")], []))     # also while it waits for a verdict
                done = [lines[0], f"{sum_of[dev]}  {PILE}/Witch/Toads - dev.xml", lines[2]]
                self.assertEqual(self.moved(done, *bp.ours()), ([], []))
                moves, leave = self.moved([f"{D}  {at[0]}", f"{D}  {PILE}/Witch/Other - Live.xml"], *bp.ours())
                self.assertEqual(moves, [])
                self.assertIn("newer than our copy", leave[0])
                self.assertIn("joined to no build", leave[1])
            states["builds/Witch/Toads/Toads - dev.xml"] = {"id": "toads", "status": "playing"}      # another build has that name: theirs goes first
            self.assertEqual(bp.outnamed("builds/Witch/Toads/Toads - dev.xml", states), "big-toad")
            self.assertEqual(bp.outnamed(f"builds/Witch/Big Toad/{dev}", states), "")


if __name__ == "__main__":
    unittest.main()
