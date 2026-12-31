#!/usr/bin/env python3
"""Tests for the private log (tools/runlog.py), with a pretend PoB. Run: python tools/tests/test_runlog.py"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import records  # noqa: E402
import runlog  # noqa: E402
import task  # noqa: E402
import toolkit  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

BASE = {"dps": 1000.0, "ehp": 500.0, "life": 9}


def pretend_pob() -> Pob:
    """A Pob whose process is a function: removing node 7 fails, any other change gives its id as DPS."""
    pob = object.__new__(Pob)
    pob.told = {}
    pob.evals, pob.file, pob.log, pob.rule = 0, "", runlog.Measured(), None

    def answer(cmd: dict) -> dict:
        if cmd["cmd"] in ("load", "loadout"):
            return {"context": {"main_skill": "Ice Strike", "class": "Monk", "ascendancy": "Invoker"}, "base": BASE}
        if 7 in cmd["remove"]:
            raise PobError("no such node")
        return {"m": {"dps": float(cmd["remove"][0]), "ehp": 1.0}}

    pob._answer = answer
    return pob


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(records.forget)  # Windows can't delete an open database
        self.dir = Path(tmp.name)
        for patch in (mock.patch.object(runlog, "LOCAL", self.dir / "logs"), mock.patch.object(runlog, "CURRENT", self.dir / "job.json"),
                      mock.patch.object(sys, "argv", [str(self.dir / "mine.py")]),
                      mock.patch.object(runlog, "main_file", lambda: self.dir / "mine.py"),
                      mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir / "private"), "POE2_LOG": "1", "POE2_VERSION_CHECK": "0",
                                                   "POE2_UPDATED": "1"})):
            patch.start()
            self.addCleanup(patch.stop)
        os.environ.pop("POE2_RUN", None)   # tests/run.py is a command itself; mock.patch.dict puts it back

    def job(self, job_id: str = "20260101-000000-0001") -> str:
        runlog.CURRENT.write_text(json.dumps({"id": job_id}), encoding="utf-8")
        return job_id

    def measure(self, changes) -> None:
        pob = pretend_pob()
        pob.load("made up.xml")
        for n in changes:
            with contextlib.suppress(PobError):
                pob.eval(remove=[n])
        pob.log.close()


class Log(Case):
    def test_test_runs_and_toolkit_commands_are_no_own_scripts(self):
        """T-task-counts-the-test-runs-of-a-tool-being-changed: the finish asked for an own-method after a run of the tests."""
        own, tool = str(self.dir / "mine.py"), str(toolkit.ROOT / "tools" / "tree_weights.py")
        for argv, main, parent, ours in ((own, own, "", False), ("-c", None, "", False), (tool, tool, "", True), ("tree_weights.py", str(Path(unittest.__file__).with_name("__main__.py")), "", True),
                                         (own, str(toolkit.ROOT / "tools/tests/test_pob.py"), "", True), ("tree_weights.py", None, "", True), ("-c", None, "7-1", True)):
            with self.subTest(argv=argv, main=main, parent=parent), mock.patch.object(sys, "argv", [argv]), mock.patch.dict(os.environ, {"POE2_RUN": parent}), \
                    mock.patch.object(runlog, "main_file", lambda: Path(main) if main else None):
                self.assertEqual(runlog.script()[1], ours)

    def test_an_own_scripts_measurements_are_kept_without_being_asked(self):
        job = self.job()
        self.measure([3, 7, 5])
        got = runlog.latest(runlog.rows(job))[0]
        self.assertEqual((got["script"], got["toolkit"], got["skill"], got["file"]), ("mine.py", False, "Ice Strike", "made up.xml"))
        self.assertEqual((got["evals"], [x["dps"] for x in got["first"]], got["base"]), (2, [3.0, 5.0], {"dps": 1000.0, "ehp": 500.0}))
        self.assertTrue((self.dir / "private" / "logs" / f"{job}.sqlite").exists(), "the shared copy must be there when PoB closes")

    def test_a_script_that_ends_or_crashes_without_closing_pob_is_kept(self):
        for end in ("", "raise SystemExit(3)", "raise ValueError"):
            job = self.job(f"20260101-000000-{len(end):04}")
            code = ("import sys; from pathlib import Path\n"
                    f"sys.path[:0] = {[str(Path(__file__).parent), str(toolkit.ROOT / 'tools')]}\n"
                    f"import runlog, test_runlog as t\nrunlog.LOCAL, runlog.CURRENT = Path({str(runlog.LOCAL)!r}), Path({str(runlog.CURRENT)!r})\n"
                    f"p = t.pretend_pob(); p.load('made up.xml'); [p.eval(remove=[n]) for n in (3, 4, 5)]\n{end}\n")
            subprocess.run([sys.executable, "-c", code], capture_output=True, check=False)
            with self.subTest(end):
                self.assertEqual(runlog.summary(job, 0, time.time())["pob_evals"], 3)

    def test_a_long_search_keeps_the_first_and_the_best_and_counts_all(self):
        job = self.job()
        self.measure(range(1000, 2000))
        got = runlog.latest(runlog.rows(job))[0]
        self.assertEqual((got["evals"], len(got["first"]), [x["dps"] for x in got["best"]][:2]), (1000, runlog.FIRST, [1999.0, 1998.0]))

    def test_a_measurement_saved_again_replaces_the_last_one(self):
        job = self.job()
        with mock.patch.object(runlog, "FLUSH_AFTER", -1):
            self.measure([1, 2, 3, 4])
        self.assertEqual(len(runlog.rows(job)), 1)
        self.assertEqual(runlog.summary(job, 0, time.time())["pob_evals"], 4)

    def test_a_log_from_before_the_databases_still_counts_each_measurement_once(self):
        job = self.job()
        self.measure([1])
        old = {"kind": "pob", "id": "7-1", "at": time.time(), "s": 1, "script": "mine.py", "toolkit": False, "file": "old.xml", "skill": "Ice Strike",
               "ascendancy": "Invoker", "base": BASE, "first": [], "best": []}
        text = "".join(json.dumps({**old, "evals": n}) + "\n" for n in (1, 5)) + '{"kind": "pob", "id"'
        (self.dir / "private" / "logs" / f"{job}.jsonl").write_text(text, encoding="utf-8")
        self.assertEqual(runlog.summary(job, 0, time.time())["pob_evals"], 1 + 5)
        self.assertEqual(len(runlog.measured_before(task.words("a simple ice strike build"), task.words)), 1)

    def test_work_without_a_started_job_is_logged_too(self):
        self.measure([1])
        self.assertEqual(len(list((self.dir / "private" / "logs").glob("*-no-job-*.sqlite"))), 1)

    def test_it_can_be_turned_off_and_a_full_disk_costs_nothing(self):
        with mock.patch.dict(os.environ, {"POE2_LOG": "0"}):
            self.measure([1])
        self.assertFalse(runlog.LOCAL.exists())
        runlog.LOCAL.parent.joinpath("logs").write_text("in the way", encoding="utf-8")
        self.measure([1])

    def test_a_command_is_logged_with_its_exit_code_also_when_it_fails(self):
        job = self.job()
        for end, code in ((lambda: None, 0), (lambda: sys.exit(3), 3), (lambda: sys.exit("no such item"), 1), (lambda: 1 / 0, 1)):
            with self.subTest(code=code), contextlib.suppress(SystemExit, ZeroDivisionError), toolkit.command():
                end()
            self.assertEqual(runlog.rows(job)[-1]["exit"], code)

    def test_a_real_command_logs_itself(self):
        env = {**os.environ, "POE2_LOG": "1"}
        before = {p: p.stat().st_size for p in (self.dir / "private").rglob("*.sqlite")}
        subprocess.run([sys.executable, str(toolkit.ROOT / "tools" / "task.py"), "--help"], env=env, capture_output=True, check=True)
        self.assertNotEqual(before, {p: p.stat().st_size for p in (self.dir / "private").rglob("*.sqlite")})


class Use(Case):
    def test_commands_side_by_side_count_once_in_the_time(self):
        job = self.job()
        for tool in ("a.py", "b.py"):
            runlog.write({"kind": "run", "at": 100, "s": 60, "tool": tool, "exit": 0})
        got = runlog.summary(job, 100, 220)
        self.assertEqual((got["minutes"], got["commands"], got["tools"]), (2.0, 1.0, {"a.py": 60, "b.py": 60}))

    def test_a_new_job_sees_what_was_measured_and_that_a_few_tries_prove_nothing(self):
        self.job()
        self.measure([1500])
        got = runlog.measured_before(task.words("a simple ice strike build"), task.words)
        self.assertEqual(len(got), 1)
        self.assertIn("best 1,500 DPS from 1 tried changes. Not optimised, so this says nothing about how good it can be", got[0])
        self.assertEqual(runlog.measured_before(task.words("a spark build"), task.words), [])

    def test_a_stopped_build_says_who_read_it_and_which_version_was_best(self):
        job = {"id": self.job(), "kind": "build", "started": "2026-01-01T00:00:00+00:00", "own_methods": [], "told": ["idea", "stop"]}
        task.save_job(job)
        file = self.dir / "best.xml"
        file.write_text("<PathOfBuilding2/>", encoding="utf-8")
        with mock.patch.object(runlog, "copy", lambda *_, **__: None), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(task.main(["stop", "too", "slow", "--best", str(file), "--told", "nothing"]), 0)
        self.assertIn("nobody else read this stop", out.getvalue())
        self.assertNotIn("no best version", out.getvalue())
        self.assertIn(f"Best version tried: {file}. Read by: nobody else.", json.loads(task.job_file(job["id"]).read_text(encoding="utf-8"))["why"])

    def test_a_build_the_owner_heard_about_cannot_stop_unchecked(self):
        job = {"id": self.job(), "kind": "build", "started": "2026-01-01T00:00:00+00:00", "own_methods": [], "told": ["idea", "stop"]}
        task.save_job(job)
        file = self.dir / "told.xml"
        file.write_text("<PathOfBuilding2/>", encoding="utf-8")
        found = {"loadouts": [], "findings": [{"id": "resistances@Level 1", "loadout": "Level 1", "level": "fail", "what": "fire 20%"}]}

        def run(*args: str) -> tuple[int, str]:
            out = io.StringIO()
            with mock.patch.object(runlog, "copy", lambda *_, **__: None), mock.patch.object(task, "check_build", lambda _: found), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                return task.main(["stop", "advice only", *args]), out.getvalue()
        self.assertEqual(run()[0], 2)
        code, said = run("--told", "gear and levels 1 to 30")
        self.assertEqual(code, 2)
        self.assertIn("rests on no build file", said)
        code, said = run("--told", "gear and levels 1 to 30", "--best", str(file))
        self.assertEqual(code, 2)
        self.assertIn("fresh reader who looks at its tree", said)
        with mock.patch.object(task.last_read, "interim", lambda files: ([], [])):
            code, said = run("--told", "gear and levels 1 to 30", "--best", str(file))
        self.assertEqual(code, 0)
        self.assertIn("resistances [Level 1]: fire 20%", said)
        self.assertIn("Its checks: 1 failed: resistances.", json.loads(task.job_file(job["id"]).read_text(encoding="utf-8"))["why"])

    def test_a_search_of_ones_own_needs_a_reason_before_finishing(self):
        def run(*args: str) -> tuple[int, str]:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                    mock.patch.object(task, "past_verdicts", lambda _: []), mock.patch.object(task, "library", lambda _: []), \
                    mock.patch.object(task, "earlier", lambda *_: []), \
                    mock.patch.object(task.toolkit, "version", lambda **_: {"commit": "abc1234", "behind": 0, "tools": [], "rules": [], "other": 0, "checked": True}), \
                    mock.patch.object(task, "check_build", lambda _: {"loadouts": [], "findings": []}):
                code = task.main(list(args))
            return code, out.getvalue()

        file = self.dir / "made up.xml"
        file.write_text("<PathOfBuilding2>\n</PathOfBuilding2>\n", encoding="utf-8")
        run("start", "build", "ice strike monk")
        self.measure(range(1000, 1000 + runlog.SEARCH))
        code, out = run("finish", "build", str(file), "--skip", "saved=a test", "--skip", "last-read=a test", "--gaps", "none", "--web", "none")
        self.assertEqual(code, 2)
        self.assertIn("500 changes in PoB", out)
        run("own-method", "tree_weights.py", "--limit", "one branch at a time")
        code, out = run("finish", "build", str(file), "--script", "*=once: a test", "--skip", "saved=a test", "--skip", "last-read=a test", "--gaps", "none", "--web", "none")
        self.assertEqual(code, 0, out)
        self.assertIn("500 PoB evaluations, 500 from own scripts", out)

    def test_rows_written_while_the_clock_stands_still_are_all_kept(self):
        job = self.job()
        with mock.patch.object(runlog.time, "time_ns", return_value=1):   # as on Windows, where it ticks every 16 ms
            for n in range(3):
                runlog.write({"kind": "run", "at": n, "s": 1, "tool": "x.py", "args": "", "exit": 0})
        self.assertEqual(len(runlog.rows(job)), 3)

    def test_the_last_rows_of_a_job_reach_the_private_folder_once_the_next_job_goes_on(self):
        row = {"kind": "run", "at": 1, "s": 1, "tool": "x.py", "args": "", "exit": 0}
        runlog.write(row, "one")
        os.utime(runlog.LOCAL / "one.copied", (1, 1))
        with mock.patch.object(runlog.time, "time", return_value=2):   # too soon after the last copy
            runlog.write(row, "one")
        there = runlog.paths.private("logs", "one.sqlite")
        self.assertEqual(len(runlog.unpacked(there.read_bytes())), 1)
        runlog.write(row, "two")
        self.assertEqual(len(runlog.unpacked(there.read_bytes())), 2)

    def test_a_file_carries_the_searches_of_those_it_was_made_from(self):
        """A pair that went tree, gear, tree and tree, gear, tree, gear was called unfair: only the last search of each file counted."""
        runs = [("tree_weights.py", "optimise /w/a.xml --write /w/b.xml"), ("gear_tune.py", "/w/b.xml -o /w/c d.xml"), ("tree_weights.py", "optimise /w/c d.xml --write /w/e.xml"),
                ("gear_tune.py", "/w/z.xml -o /w/y.xml"),
                ("quick_build.py", "draft Comet --out /w/n.xml")]
        self.assertEqual([runlog.searched_for(runs, f) for f in ("e.xml", "c d.xml", "y.xml", "n.xml", "q.xml")], [{"tree", "gear"}, {"tree", "gear"}, {"gear"}, set(), set()])

    def test_a_tool_that_crashed_or_was_never_run_needs_a_gap_or_a_reason(self):
        job = self.job()
        for tool, args, crash in (("mana_fix.py", "x.xml", "KeyError: 'y'"), ("tree_weights.py", "optimise --help", ""),
                                  ("prices.py", "--help", ""), ("shopping_list.py", "--help", ""), ("prices.py", "show x", "")):
            runlog.write({"kind": "run", "at": 1, "s": 1, "tool": tool, "args": args, "exit": 0, **({"crash": crash} if crash else {})})
        got = runlog.fell_short(job)
        self.assertEqual(sorted(got), ["mana_fix.py", "tree_weights.py"])
        self.assertIn("KeyError", got["mana_fix.py"])


if __name__ == "__main__":
    unittest.main()
