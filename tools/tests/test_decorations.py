#!/usr/bin/env python3
"""Tests decorations.py with made-up client tables: what counts as a PoE2 decoration, saving what the owner has, and checking a file.

  python tools/tests/test_decorations.py
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import datasets  # noqa: E402
import db  # noqa: E402
import decorations  # noqa: E402
import records  # noqa: E402


def doodad(kind: int, poe2: str = "1", category: str = "0", paid: str = "", looks: int = 1, homes: str = "[]") -> dict:
    return {"MtxTypeGameSpecific": kind, "Variation_AOFiles": json.dumps(["a.ao"] * looks), "IsNonMasterDoodad": paid, "bool_57": poe2, "Hideout": homes, "Category": category}


def placed(*objects: tuple[str, int, int]) -> str:
    return '{"version": 1, "hideout_name": "Alps", "doodads": {' + ", ".join(f'"{n}": {{"hash": {h}, "x": 1, "y": 1, "r": 0, "fv": {v}}}' for n, h, v in objects) + "}}"


class Decorations(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir / "private")}))
        (self.dir / "private").mkdir()
        self.enterContext(mock.patch.object(datasets, "DATA", self.dir / "data"))
        self.enterContext(mock.patch.object(datasets, "stamp", lambda *a: None))
        self.enterContext(mock.patch.object(db, "rows", db.file_rows))   # the made-up table isn't in this copy's database
        self.addCleanup(records.forget)
        names = ["Arch", "Old Arch", "[DNT] Arch", "Well", "Well", "Anna"]
        self.put("MtxTypes", *({"Name": n} for n in names))
        self.put("MtxTypeGameSpecific", *({"rownum": 100 + i, "Type": i, "HASH32": 9000 + i, "DDSFile": f"{i}.dds"} for i in range(len(names))))
        self.put("HideoutDoodadCategory", {"Name": "Garden"}, {"Name": "Utility"})
        self.put("WorldAreas", {"Name": "Felled"}, {"Name": "Alps"})
        self.put("Hideouts", {"HideoutArea": 1})
        self.put("HideoutDoodads", doodad(100, looks=3, homes="[0]"), doodad(101, poe2=""), doodad(102), doodad(103, category="1"), doodad(104, category="0", paid="1"),
                 doodad(105, category="", looks=0))
        decorations.build(self.dir)

    def put(self, name: str, *rows: dict) -> None:
        with (self.dir / f"{name}.csv").open("w", encoding="utf-8", newline="") as fh:
            out = csv.DictWriter(fh, list(rows[0]))
            out.writeheader()
            out.writerows(rows)

    def quiet(self, work, *args):
        with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(said):
            return work(*args), said.getvalue()

    def test_only_what_exists_in_poe2(self):
        self.assertEqual([tuple(r.values()) for r in decorations.table()],
                         [("9005", "Anna", "", "0", "0", "", "5.dds"), ("9000", "Arch", "Garden", "0", "3", "Alps", "0.dds"), ("9004", "Well", "Garden", "1", "1", "", "4.dds"),
                          ("9003", "Well", "Utility", "0", "1", "", "3.dds")])

    def test_a_changed_client_table_is_not_taken_for_an_empty_list(self):
        self.put("HideoutDoodads", doodad(100, poe2=""))
        with self.assertRaises(SystemExit):
            decorations.build(self.dir)
        self.assertEqual(len(decorations.table()), 4)

    def test_the_newest_row_counts(self):
        decorations.own([{"name": "arch"}, {"name": "Well", "category": "Utility", "status": "in use"}, {"name": "a pet", "status": "unread"}], "2026-01-01T00:00Z")
        self.assertEqual({i: r["status"] for i, r in decorations.owned().items()}, {"9000": "owned", "9003": "in use"})
        decorations.own([{"name": "Arch", "status": "gone"}], "2026-01-02T00:00Z")
        self.assertEqual([*decorations.owned()], ["9003"])
        self.assertEqual(records.connect("decorations-owned").execute("select name, status from decoration_owned where decoration_id is null").fetchall(), [("a pet", "unread")])

    def test_nothing_is_saved_when_one_name_is_wrong(self):
        for wrong in ({"name": "Arc"}, {"name": "Well"}, {"name": "Arch", "status": "maybe"}):
            with self.assertRaises(SystemExit):
                decorations.own([{"name": "Anna"}, wrong])
        self.assertFalse((self.dir / "private" / "hideout").exists())

    def test_sizes(self):
        self.quiet(decorations.sizes, {"Arch": [{"box": [-12.5, 12.5, -3, 3, -56, 1]}, None], "Well": [{"box": [0, 1, 0, 1, 0, 1]}]})
        self.assertEqual(records.connect("decoration-sizes").execute("select decoration_id, variation, width, depth, height from decoration_size").fetchall(), [("9000", 0, 25, 6, 56)])
        self.assertIn("0: 25 x 6, 56 high", self.quiet(decorations.show, "arch", "", False)[1])

    def test_a_file_with_mistakes(self):
        good = ("Arch", 9000, 2), ("Arch", 9000, 0), ("Anna", 9005, 0)
        self.assertEqual(self.quiet(decorations.check, placed(*good)), ([], "Alps: 3 objects, 2 different. Nothing is saved about what the owner has, so that was not checked\n"))
        decorations.own([{"name": "Arch"}])
        self.assertEqual(self.quiet(decorations.check, placed(*good, ("Arch", 9000, 3), ("Old Arch", 9001, 0), ("Arch", 9005, 0)))[0],
                         ["Anna: not in what the owner has", "Arch: variation 3, but it has 3", "Old Arch: hash 9001 is no decoration of PoE2", "Arch: hash 9005 is Anna"])


if __name__ == "__main__":
    unittest.main()
