#!/usr/bin/env python3
"""The file behind the tests on the Questions tab, written by owner_tests.py, in an empty private folder.

    python tools/tests/test_owner_tests.py

Stdlib only, no network. Nothing is written to the real private folder.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import owner_tests as ot  # noqa: E402
import records  # noqa: E402


class Tab(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        p = mock.patch.object(ot.paths, "data_dir", lambda: self.dir)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(records.forget)

    def run_it(self, *args):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["owner_tests.py", *args]), contextlib.redirect_stdout(out):
            ot.main()
        return out.getvalue()

    def put(self, *flags, **change):
        f = self.dir / "one.json"
        f.write_text(json.dumps({**ot.EXAMPLE, **change}), encoding="utf-8")
        return self.run_it("add", str(f), *flags)

    def ids(self):
        return [t["id"] for t in ot.read()["tests"]]

    def test_the_example_is_a_test_that_can_be_added(self):
        self.assertEqual(ot.faults(ot.EXAMPLE), [])

    def test_order_top_and_a_change_keeps_its_place(self):
        self.put(id="a")
        self.put(id="b")
        self.put("--top", id="c")
        self.assertIn("Changed", self.put(id="a", minutes=9))
        self.assertEqual(self.ids(), ["c", "a", "b"])
        self.assertEqual(ot.find(ot.read(), "a")["minutes"], 9)

    def test_refused_with_every_fault_named(self):
        with self.assertRaises(SystemExit) as e:
            self.put(id="Not An Id", steps=[], picked="", runs=[{"name": "x", "count": 0}], extra=1)
        for word in ("id:", "steps:", "picked:", "runs:", "'extra'"):
            self.assertIn(word, str(e.exception))
        self.assertEqual(self.ids(), [])

    def test_a_result_stays_and_the_test_cannot_be_rewritten(self):
        self.put(id="a")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.run_it("result", "a", "pass", "9 drops", "--changes", "The loop works.", "--no-rule", "only this build has it")
        self.assertIn("Not saved with a build", err.getvalue())   # no build is called that here
        self.assertEqual(ot.find(ot.read(), "a")["result"]["verdict"], "pass")
        with self.assertRaises(SystemExit):
            self.put(id="a")

    def test_a_result_names_the_rule_it_became_and_reaches_its_build(self):
        import builds
        self.put(id="a", build="Slammer")
        (self.dir / "builds").mkdir()
        (self.dir / "builds" / "s.xml").write_text("<x/>", encoding="utf-8")
        builds.save_entry({"id": "slammer", "name": "Slammer", "files": [{"path": "builds/s.xml"}]})
        for flags in ((), ("--rule", "SP-999999999999999999")):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                self.run_it("result", "a", "pass", "9 drops", "--changes", "It works.", *flags)
        self.assertNotIn("result", ot.find(ot.read(), "a"))
        self.run_it("result", "a", "pass", "9 drops", "--changes", "It works.", "--no-rule", "only here")
        self.assertEqual([(r["build"], r["result"], r["value"]) for r in builds.asked("select * from build_game")], [("slammer", "works", "9 drops")])

    def test_a_dropped_test_is_kept_aside(self):
        self.put(id="a")
        self.run_it("drop", "a", "--why", "the build was dropped")
        self.assertEqual((self.ids(), ot.read()["dropped"][0]["why_dropped"]), ([], "the build was dropped"))
        self.put(id="a")
        self.assertEqual((self.ids(), ot.read()["dropped"], json.loads(ot.file().read_text(encoding="utf-8"))["dropped"]), (["a"], [], []))
        self.assertEqual(records.connect("owner-tests").execute("select count(*) from owner_test where why_dropped is not null").fetchone(), (1,))


if __name__ == "__main__":
    unittest.main()
