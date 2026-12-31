#!/usr/bin/env python3
"""Tests for tool gaps (tools/gaps.py) and how finish asks for them. Run: python tools/tests/test_gaps.py"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gaps  # noqa: E402
import records  # noqa: E402
import runlog  # noqa: E402
import task  # noqa: E402

CURRENT = {"commit": "abc1234", "behind": 0, "tools": [], "rules": [], "other": 0, "checked": True}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(records.forget)  # Windows can't delete an open database
        self.dir = Path(tmp.name)
        for patch in (mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir / "private"), "POE2_LOG": "1", "POE2_UPDATED": "1"}),
                      mock.patch.object(runlog, "LOCAL", self.dir / "logs"), mock.patch.object(runlog, "CURRENT", self.dir / "job.json"),
                      mock.patch.object(task.toolkit, "version", lambda **_: CURRENT),
                      mock.patch.object(task, "check_build", lambda _: {"loadouts": [], "findings": []}),
                      mock.patch.object(task, "past_verdicts", lambda _: []), mock.patch.object(task, "library", lambda _: []),
                      mock.patch.object(task, "earlier", lambda _: []), mock.patch.object(task.outcomes, "at_start", lambda kind: [])):      # the last reads every sale
            patch.start()
            self.addCleanup(patch.stop)
        self.file = self.dir / "made up.xml"
        self.file.write_text("<PathOfBuilding2>\n</PathOfBuilding2>\n", encoding="utf-8")

    def call(self, main, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), mock.patch.object(sys, "argv", ["x", *args]):
            code = main(list(args)) if main is task.main else main()
        return code, out.getvalue()

    def finish(self, *more: str) -> tuple[int, str]:
        return self.call(task.main, "finish", "build", str(self.file), "--skip", "saved=a test", "--skip", "last-read=a test", "--web", "none", *more)


class ToolGaps(Case):
    def test_the_same_gap_is_counted_once_and_costs_add_up(self):
        a = gaps.report_tool("tools/tree_weights.py", "search the whole tree from a point budget", "own search", 9)
        b = gaps.report_tool("tree_weights", "a whole tree search from nothing but a point budget", "own search again", 13)
        self.assertEqual((b["id"], b["tool"], b["minutes"], len(b["reports"])), (a["id"], "tree_weights.py", 22, 2))

    def test_another_fault_or_another_tool_is_another_gap(self):
        gaps.report_tool("tree_weights.py", "search the whole tree", "own search", 1)
        gaps.report_tool("tree_weights.py", "leave out charge passives the build can't use", "read them by hand", 5)
        gaps.report_tool("mana_fix.py", "search the whole tree", "by hand")
        self.assertEqual([(g["tool"], g["minutes"]) for g in gaps.open_tool_gaps()], [("tree_weights.py", 5), ("tree_weights.py", 1), ("mana_fix.py", 0)])

    def test_closing_needs_what_fixed_it_or_a_reason_and_a_new_report_reopens(self):
        gap = gaps.report_tool("mana_fix.py", "count crossbow mana", "by hand", 3)["id"]
        for args in ((), ("--fixed", "x", "--why", "no")):
            with self.assertRaises(SystemExit):
                self.call(gaps.main, "close", gap, *args)
        self.call(gaps.main, "close", gap, "--fixed", "mana_fix.py shots")
        self.assertEqual((gaps.open_tool_gaps(), gaps.tool_gaps()[gap]["closed"]), ([], "fixed: mana_fix.py shots"))
        self.assertEqual(gaps.report_tool("mana_fix.py", "count crossbow mana", "by hand")["id"], gap)
        self.assertEqual(len(gaps.open_tool_gaps()), 1)

    def test_one_list_shows_both_kinds(self):
        gaps.report_tool("a new tool", "make a build file from a list of gems", "own script")
        out = self.call(gaps.main, "list")[1]
        self.assertIn("a new tool: make a build file", out)
        self.assertIn("## Data looked up on the web", out)

    def test_a_web_lookup_is_filed_outside_git_counted_closed_and_reopened(self):
        look = ("log", "G-made-up", "--what", "x", "--source", "https://example.com", "--had", "missing")
        with self.assertRaises(SystemExit):
            self.call(gaps.main, *look)  # a new gap needs to say where its data belongs
        self.assertIn("1  G-made-up (open) -> data/x: y", self.call(gaps.main, *look, "--target", "data/x", "--summary", "y")[1])
        self.assertIn("2  G-made-up (FILL OR CLOSE)", self.call(gaps.main, *look)[1])
        self.assertEqual(len(list((self.dir / "private" / "web-gaps").iterdir())), 2)
        self.call(gaps.main, "close", "G-made-up", "--fixed", "data/x")
        self.assertNotIn("G-made-up", self.call(gaps.main, "list")[1])
        self.assertIn("closed, fixed: data/x", self.call(gaps.main, "list", "--closed")[1])
        self.assertIn("3  G-made-up (FILL OR CLOSE)", self.call(gaps.main, *look)[1])

    def test_many_pages_of_one_lookup_go_in_one_call(self):
        _, out = self.call(gaps.main, "log", "G-many", "--what", "x", "--source", "https://a.example", "https://b.example", "--had", "missing", "--target", "private", "--summary", "y")
        self.assertIn("1  G-many", out)
        self.assertEqual(gaps.web_gaps()["G-many"]["lookups"][0]["source"], "https://a.example https://b.example")

    def test_a_lookup_no_job_depends_on_never_turns_into_work(self):
        look = ("log", "G-trivia", "--what", "x", "--source", "https://example.com", "--had", "missing")
        self.call(gaps.main, *look, "--target", "private", "--summary", "y")
        self.assertIn("2  G-trivia (open) -> private: y", self.call(gaps.main, *look)[1])


class Finish(Case):
    def test_finish_asks_and_takes_none_when_nothing_points_the_other_way(self):
        self.call(task.main, "start", "build", "mudball witch")
        code, out = self.finish()
        self.assertEqual((code, "where the toolkit fell short" in out), (2, True))
        self.assertEqual(self.finish("--gaps", "none")[0], 0)

    def test_none_is_refused_when_the_log_shows_a_tool_failing(self):
        self.call(task.main, "start", "build", "mudball witch")
        for tool, args, crash in (("mana_fix.py", "x.xml", "KeyError: 'y'"), ("tree_weights.py", "optimise --help", "")):
            runlog.write({"kind": "run", "at": 1, "s": 1, "tool": tool, "args": args, "exit": 0, **({"crash": crash} if crash else {})})
        code, out = self.finish("--gaps", "none")
        self.assertEqual((code, "it crashed (KeyError: 'y')" in out, "never run" in out), (2, True, True))
        self.call(gaps.main, "tool", "mana_fix.py", "--needed", "read a build without flasks", "--instead", "by hand", "--minutes", "2")
        code, out = self.finish()
        self.assertEqual((code, "mana_fix.py" in out), (2, False))
        code, out = self.finish("--no-gap", "tree_weights.py=no tree work in this job")
        self.assertEqual(code, 0, out)
        body = json.loads(next(self.dir.glob("*.receipt.json")).read_text(encoding="utf-8"))
        self.assertEqual((len(body["gaps"]), body["no_gap"]), (1, {"tree_weights.py": "no tree work in this job"}))

    def test_own_method_files_the_gap_and_the_next_job_sees_it(self):
        self.call(task.main, "start", "build", "mudball witch")
        self.call(task.main, "own-method", "tree_weights.py", "--limit", "one branch at a time", "--minutes", "9")
        self.assertEqual(self.finish()[0], 0)
        self.assertIn("(9 min lost, 1 report) tree_weights.py: one branch at a time", self.call(task.main, "start", "build", "other job")[1])


if __name__ == "__main__":
    unittest.main()
