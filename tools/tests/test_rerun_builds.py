#!/usr/bin/env python3
"""Tests of the command that reruns builds and lists what moved (rerun_builds.py), with PoB's answers made up.

  python tools/tests/test_rerun_builds.py
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import rerun_builds as rb  # noqa: E402

BASE = {**dict.fromkeys(rb.SHARES, 100.0), **dict.fromkeys(rb.AMOUNTS, 75.0)}


class Rerun(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        self.examples, self.mine = self.home / "examples", self.home / "private" / "builds"
        for f in (self.examples / "a.xml", self.mine / "Witch" / "b.xml", self.mine / "archive" / "old.xml"):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f.name, encoding="utf-8")
        self.now = {}

    def run_it(self, *argv: str) -> tuple[int, str]:
        def measure(path):
            if self.now.get(path.name) == "broken":
                raise rb.PobError("not a Path of Building file")
            return {"Endgame": {"pob": "abc", "numbers": {**BASE, **self.now.get(path.name, {})}}}
        said = io.StringIO()
        with mock.patch.object(rb, "measure", measure), mock.patch.object(rb, "EXAMPLES", self.examples), contextlib.redirect_stdout(said), \
                mock.patch.object(sys, "argv", ["rerun_builds.py", "--mine", str(self.mine), *argv]):
            code = rb.main()
        return code, said.getvalue()

    def test_a_first_run_has_nothing_to_compare_with_and_saves_only_when_asked(self):
        code, out = self.run_it()
        self.assertEqual(code, 0)
        self.assertEqual(out.count("1 without earlier numbers"), 2)
        self.assertNotIn("old.xml", out)
        self.assertEqual(list(self.home.rglob("*.jsonl")), [])

    def test_a_move_over_one_percent_in_an_untouched_file_fails(self):
        self.run_it("--save")
        self.now = {"a.xml": {"dps": 100.9}, "b.xml": {"dps": 97.0, "cold_res": 73.0}}
        code, out = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("Examples: 1 loadouts. 1 within 1%", out)
        self.assertIn("MOVED: Witch/b.xml, Endgame", out)
        self.assertIn("dps 100 to 97 (-3.0%); cold_res 75 to 73", out)

    def test_a_file_saved_again_is_told_apart(self):
        self.run_it("--save")
        (self.mine / "Witch" / "b.xml").write_text("changed", encoding="utf-8")
        self.now = {"b.xml": {"dps": 150.0}}
        code, out = self.run_it()
        self.assertEqual(code, 0)
        self.assertIn("saved again: Witch/b.xml", out)

    def test_your_older_numbers_stay_and_never_go_to_the_examples(self):
        self.run_it("--save")
        self.now = {"b.xml": {"dps": 150.0}}
        self.run_it("--save")
        rows = [json.loads(x) for x in (self.mine.parent / "build-numbers.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["numbers"]["dps"] for r in rows], [100.0, 150.0])
        self.assertEqual([json.loads(x)["file"] for x in (self.examples / "numbers.jsonl").read_text(encoding="utf-8").splitlines()], ["a.xml"])

    def test_a_file_that_cannot_be_opened_is_named_and_fails(self):
        self.now = {"b.xml": "broken"}
        code, out = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("FAILED: Witch/b.xml: not a Path of Building file", out)

    def test_a_loadout_that_is_gone_is_named(self):
        self.run_it("--save")
        store = self.examples / "numbers.jsonl"
        store.write_text(store.read_text(encoding="utf-8").replace("Endgame", "Maps"), encoding="utf-8")
        self.assertIn("gone: a.xml, Maps", self.run_it()[1])


if __name__ == "__main__":
    unittest.main()
