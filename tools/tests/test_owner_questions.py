#!/usr/bin/env python3
"""The Questions tab's file, written by owner_questions.py, in an empty private folder.

    python tools/tests/test_owner_questions.py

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
import owner_questions as oq  # noqa: E402
import records  # noqa: E402


class Questions(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        p = mock.patch.object(oq.paths, "data_dir", lambda: self.dir)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(records.forget)

    def run_it(self, *args):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["owner_questions.py", *args]), contextlib.redirect_stdout(out):
            oq.main()
        return out.getvalue()

    def put(self, *flags, **change):
        f = self.dir / "one.json"
        f.write_text(json.dumps({**oq.EXAMPLE, **change}), encoding="utf-8")
        return self.run_it("add", str(f), *flags)

    def said(self, **docs):
        f = self.dir / "store.txt"
        f.write_text('{"count":1}\n<tag>\n' + "\n".join(json.dumps({"id": k.replace("_", "-"), "data": v}) for k, v in docs.items()) + "\n</tag>\n",
                     encoding="utf-8")
        return self.run_it("answers", str(f))

    def test_the_example_can_be_added(self):
        self.assertEqual(oq.faults(oq.EXAMPLE), [])

    def test_places(self):
        self.put(id="a")
        self.put(id="b")
        self.put("--top", id="c")
        self.put("--after", "c", id="d")
        self.put(id="a", worth="More")
        self.assertEqual([q["id"] for q in oq.read()["questions"]], ["c", "d", "a", "b"])

    def test_refused_with_every_fault_named(self):
        with self.assertRaises(SystemExit) as e:
            self.put(id="Not An Id", why="", answers=[{"label": "Yes", "then": "x"}], extra=1)
        for word in ("id:", "why:", "answers:", "'extra'"):
            self.assertIn(word, str(e.exception))
        self.assertEqual(oq.read()["questions"], [])

    def test_an_answer_comes_in_once_and_is_acted_on(self):
        self.put(id="a")
        out = self.said(q_a={"pick": "Yes", "note": "seen twice", "at": "1"}, flask={"state": "skip"})
        self.assertIn("promised: What we do then.", out)
        self.assertIn("seen twice", self.run_it("now"))
        self.assertIn("0 new", self.said(q_a={"pick": "Yes", "note": "seen twice", "at": "1"}))
        self.run_it("done", "a", "--did", "Kept the boots.")
        self.assertIn("1 done", self.run_it("now"))
        with self.assertRaises(SystemExit):
            self.put(id="a")

    def test_changed_and_taken_back(self):
        self.put(id="a")
        self.said(q_a={"pick": "Yes", "at": "1"})
        self.run_it("done", "a", "--did", "Kept the boots.")
        self.assertIn("figure it out", self.said(q_a={"pick": "figure", "at": "2"}))
        self.assertNotIn("done", oq.read()["questions"][0])
        self.assertIn("open again", self.said(q_a={"pick": "", "note": "", "at": "3"}))
        self.assertIn("1 open", self.run_it("now"))

    def test_done_needs_an_answer_and_a_dropped_id_stays_gone(self):
        self.put(id="a")
        with self.assertRaises(SystemExit):
            self.run_it("done", "a", "--did", "x")
        self.run_it("drop", "a", "--why", "settled by data")
        with self.assertRaises(SystemExit):
            self.put(id="a")

    def test_a_cut_off_file_changes_nothing(self):
        self.put(id="a")
        f = self.dir / "cut.txt"
        f.write_text('{"id":"q-a","data":{"pick":"Ye\n', encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.run_it("answers", str(f))
        self.assertNotIn("answer", oq.read()["questions"][0])


if __name__ == "__main__":
    unittest.main()
