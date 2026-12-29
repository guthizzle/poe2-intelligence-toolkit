#!/usr/bin/env python3
"""Tests decorations.py with made-up client tables: what counts as a PoE2 decoration, saving what the owner has, and measured sizes.

  python tools/tests/test_decorations.py
"""
from __future__ import annotations

import csv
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

    def test_only_what_exists_in_poe2(self):
        self.assertEqual([tuple(r.values()) for r in decorations.table()],
                         [("9005", "Anna", "", "0", "0", "", "5.dds", ""), ("9000", "Arch", "Garden", "0", "3", "Alps", "0.dds", "a.ao;a.ao;a.ao"), ("9004", "Well", "Garden", "1", "1", "", "4.dds", "a.ao"),
                          ("9003", "Well", "Utility", "0", "1", "", "3.dds", "a.ao")])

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

    def test_a_clock_that_stands_still(self):
        still = decorations.datetime(2026, 1, 1, tzinfo=decorations.timezone.utc)
        with mock.patch.object(decorations, "datetime", mock.Mock(now=lambda zone: still)), mock.patch.object(decorations, "_last", ""):
            self.assertEqual([decorations.now()[-8:] for _ in range(3)], [".000000Z", ".000001Z", ".000002Z"])

    def test_nothing_is_saved_when_one_name_is_wrong(self):
        for wrong in ({"name": "Arc"}, {"name": "Well"}, {"name": "Arch", "status": "maybe"}):
            with self.assertRaises(SystemExit):
                decorations.own([{"name": "Anna"}, wrong])
        self.assertFalse((self.dir / "private" / "hideout").exists())

    def test_sizes(self):
        decorations.sizes({"9000": [{"box": [-12.5, 12.5, -3, 3, -56, 1], "outline": [[0, 0, 4]]}, None]})
        self.assertEqual(decorations.size(), {("9000", 0): {"left": -12.5, "right": 12.5, "front": -3, "back": 3, "lowest": -1, "height": 56, "outline": [[0, 0, 4]]}})
        self.assertEqual(decorations.pick("arch")[0]["sizes"], [{"look": 0, "wide": 25, "deep": 6, "high": 56}])

    def test_picking(self):
        decorations.own([{"name": "Arch", "status": "in use"}])
        self.assertEqual([(r["name"], r["status"]) for r in decorations.pick(have="owned")], [("Arch", "in use")])
        self.assertEqual([r["id"] for r in decorations.pick("well", have="missing")], ["9004", "9003"])
        self.assertEqual([r["id"] for r in decorations.pick(category="util")], ["9003"])

    def test_two_saves_of_one_process_are_both_kept(self):
        self.assertNotEqual(decorations.own([{"name": "Arch"}]), decorations.own([{"name": "Anna"}]))
        self.assertEqual(sorted(decorations.owned()), ["9000", "9005"])


if __name__ == "__main__":
    unittest.main()
