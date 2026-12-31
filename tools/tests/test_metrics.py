#!/usr/bin/env python3
"""Tests for the step timer (tools/metrics.py) with made-up tools. Run: python tools/tests/test_metrics.py"""
from __future__ import annotations

import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import metrics  # noqa: E402
import metrics_report  # noqa: E402
import records  # noqa: E402
import runlog  # noqa: E402

JOB = "20260101-000000-0001"
CAN_WATCH = hasattr(sys, "monitoring")
HEAD = """import sys, time
from pathlib import Path
sys.path[:0] = {path!r}
import metrics, runlog, toolkit
runlog.LOCAL, runlog.CURRENT = Path({local!r}), Path({current!r})
metrics.OURS = ({folder!r},)
"""


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(records.forget)
        self.dir = Path(tmp.name).resolve()
        (self.dir / "private").mkdir()
        (self.dir / "job.json").write_text(json.dumps({"id": JOB}), encoding="utf-8")
        self.env = {"POE2_DATA_DIR": str(self.dir / "private"), "POE2_LOG": "1", "POE2_VERSION_CHECK": "0"}
        for patch in (mock.patch.object(runlog, "LOCAL", self.dir / "logs"), mock.patch.object(runlog, "CURRENT", self.dir / "job.json"),
                      mock.patch.dict(os.environ, self.env)):
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, code: str) -> Path:
        path = self.dir / "made_up.py"
        head = HEAD.format(path=[str(ROOT / "tools")], local=str(runlog.LOCAL), current=str(runlog.CURRENT), folder=str(self.dir) + os.sep)
        path.write_text(head + code + "\nif __name__ == '__main__':\n    with toolkit.command():\n        main()\n", encoding="utf-8")
        return path

    def run_tool(self, code: str, **env) -> dict:
        self.done = subprocess.run([sys.executable, str(self.write(code))], capture_output=True, text=True, env={**os.environ, **env}, timeout=60)
        return self.last()

    def last(self) -> dict:
        runs = [r for r in runlog.rows(JOB) if r["kind"] == "run"]
        self.assertTrue(runs, self.done.stderr if hasattr(self, "done") else "")
        return runs[-1]

    @staticmethod
    def steps(run: dict) -> dict[str, dict]:
        return {s["name"]: s for s in run["steps"]}


class Functions(Case):
    def test_every_function_is_measured_without_being_asked(self):
        if not CAN_WATCH:
            return
        got = self.steps(self.run_tool("""
def inner():
    time.sleep(0.03)
def outer():
    inner(); inner(); time.sleep(0.02)
def main():
    outer()
"""))
        self.assertEqual((got["made_up.inner"]["calls"], got["made_up.outer"]["calls"], got["made_up.inner"]["called_by"]), (2, 1, "made_up.outer"))
        self.assertGreaterEqual(got["made_up.outer"]["s"], 0.08)
        self.assertLess(got["made_up.outer"]["own_s"], got["made_up.outer"]["s"] - 0.05)

    def test_an_error_counts_where_it_began_and_the_exit_stays(self):
        if not CAN_WATCH:
            return
        run = self.run_tool("""
def broken():
    raise KeyError("no such mod")
def careful():
    try:
        broken()
    except KeyError:
        pass
def main():
    careful(); broken()
""")
        got = self.steps(run)
        self.assertEqual((got["made_up.broken"]["failed"], got["made_up.broken"]["error"]), (2, "KeyError: 'no such mod'"))
        self.assertNotIn("made_up.careful", {n for n, s in got.items() if s["failed"]})
        self.assertEqual((run["exit"], self.done.returncode, "KeyError" in run["crash"]), (1, 1, True))

    def test_why_a_command_said_no_is_kept_also_when_it_ends_with_a_number(self):
        run = self.run_tool("""
def main():
    import runlog
    runlog.refused = "log the web visits first"
    sys.exit(2)
""")
        self.assertEqual((run["exit"], run["said"]), (2, "log the web visits first"))

    def test_a_tiny_function_stops_being_measured_also_when_it_calls_itself(self):
        if not CAN_WATCH:
            return
        got = self.steps(self.run_tool("""
def tiny(x):
    return x + 1
def deep(n):
    return tiny(n) if n == 0 else deep(n - 1)
def after():
    time.sleep(0.01)
def main():
    for _ in range(5000):
        tiny(1)
    deep(900); deep(900); after(); after()
    for _ in range(20000):
        deep(1)
"""))
        self.assertLessEqual(got.get("made_up.tiny", {"calls": 0})["calls"], metrics.HOT_CALLS + 1)
        self.assertLessEqual(got.get("made_up.deep", {"calls": 0})["calls"], metrics.HOT_CALLS + 1)
        self.assertEqual((got["made_up.after"]["calls"], got["made_up.after"]["called_by"]), (2, "made_up.main"))
        main = got["made_up.main"]
        self.assertAlmostEqual(sum(s["own_s"] for s in got.values() if s["name"].startswith("made_up.")), main["s"], delta=0.01)

    def test_threads_and_worker_processes_count(self):
        if not CAN_WATCH:
            return
        got = self.run_tool("""
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
def side(n):
    time.sleep(0.05)
def apart(n):
    time.sleep(0.05)
    metrics.count(done=1)
def main():
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(side, range(4)))
    with ProcessPoolExecutor(2, initializer=metrics.worker) as pool:
        list(pool.map(apart, range(4)))
""")
        self.assertEqual(self.steps(got)["made_up.side"]["calls"], 4, self.done.stderr)
        self.assertGreater(self.steps(got)["made_up.side"]["s"], 0.19)
        away = [s for s in got["steps"] if s["name"] == "made_up.apart"]
        self.assertEqual(sum(s["calls"] for s in away), 4, self.done.stderr)
        self.assertTrue(all(s["worker"] for s in away))
        self.assertEqual(sum(n["value"] for n in got["numbers"] if n["name"] == "done"), 4)

    def test_other_programs_are_steps_by_name(self):
        if not CAN_WATCH:
            return
        got = self.steps(self.run_tool("""
import subprocess
def main():
    subprocess.run(["git", "--version"], capture_output=True)
    subprocess.run([sys.executable, "-c", "import time; time.sleep(0.05)"], check=True)
"""))
        self.assertTrue(any(n.startswith("program git") for n in got), list(got))


class Named(Case):
    def test_a_part_of_a_function_work_retries_and_quality(self):
        got = self.run_tool("""
def main():
    for n in (1, 2):
        with metrics.step("score trees"):
            time.sleep(0.01)
            metrics.count(trees=5000)
        metrics.quality(dps_gain_pct=n)
    metrics.retry("the site did not answer")
""")
        name = next(n for n in self.steps(got) if n.endswith("score trees"))
        self.assertEqual(self.steps(got)[name]["calls"], 2)
        said = {(n["kind"], n["name"]): n["value"] for n in got["numbers"]}
        self.assertEqual(said, {("work", "trees"): 10000, ("quality", "dps_gain_pct"): 2, ("retry", "the site did not answer"): 1})

    def test_outside_a_command_and_switched_off_nothing_happens(self):
        with metrics.step("nothing"):
            metrics.count(x=1)
            metrics.quality(x=1)
        subprocess.run([sys.executable, str(self.write("def main():\n    with metrics.step('a'): print('fine')"))], env={**os.environ, "POE2_LOG": "0"}, check=True)
        self.assertEqual(runlog.rows(JOB), [])

    def test_a_command_that_is_cut_off_says_where_it_stood(self):
        path = self.write("metrics.FIRST_SAVE = 0.2\ndef quick():\n    pass\ndef main():\n    time.sleep(0.3)\n    with metrics.step('first'): pass\n    with metrics.step('stuck'):\n"
                          "        with metrics.step('inside'): pass\n        print('here', flush=True)\n        time.sleep(30)\n")
        with subprocess.Popen([sys.executable, str(path)], stdout=subprocess.PIPE, env=os.environ, text=True) as p:
            p.stdout.readline()
            p.kill()
        run = self.last()
        self.assertIsNone(run["exit"])
        self.assertGreater(run["s"], 0.2)

    def test_a_log_that_cant_be_written_costs_the_answer_nothing(self):
        (self.dir / "logs").write_text("in the way", encoding="utf-8")
        done = subprocess.run([sys.executable, str(self.write("def main():\n    print('answer'); sys.exit(3)"))], capture_output=True, text=True, env=os.environ)
        self.assertEqual((done.returncode, done.stdout), (3, "answer\n"), done.stderr)


class Report(Case):
    def fill(self) -> None:
        now = time.time()
        for n, (code, seconds) in enumerate([("old", 4.0), ("old", 4.2), ("new", 1.0), ("new", 1.1)]):
            with mock.patch.object(sys, "argv", ["x"]):
                runlog.write({"kind": "run", "id": f"r{n}", "at": now - 600 + n * 60, "s": seconds, "tool": "digger.py", "args": "dig", "exit": 0, "cpu": 1, "child_cpu": 0}, JOB)
            runlog.measured(f"r{n}", JOB, 0, [("digger.dig", "", 1, seconds, seconds, seconds, 0, None, 0, 0, code)], [("digger.dig", "quality", "depth", 7.0)])
        runlog.write({"kind": "run", "id": "cut", "at": now - 10, "s": 9.0, "tool": "digger.py", "args": "dig deep", "exit": None}, JOB)
        runlog.measured("cut", JOB, 0, [("digger.stuck", "", 0, 9.0, 9.0, 0, 0, None, 1, 0, "x")], [])

    def test_slowest_steps_changes_and_where_a_run_stood(self):
        self.fill()
        con = metrics_report._con()
        self.addCleanup(con.close)
        whole = metrics_report.overview(con, 0, 10)
        self.assertIn("5 commands", whole)
        self.assertIn("1 cut off", whole)
        self.assertIn("digger.stuck", whole.split("Where cut-off runs stood")[1])
        self.assertIn("| digger.py | digger.dig |", metrics_report.changes(con, None, 0, 10))
        self.assertIn("4.100 | 1.050 | -74%", metrics_report.changes(con, "digger.py", 0, 10))
        self.assertIn("| quality | digger.dig | depth | 4 |", metrics_report.one_tool(con, "digger.py", 0, 10))
        self.assertIn("No measured run of other.py", metrics_report.one_tool(con, "other.py", 0, 10))
        self.assertIn("between them", metrics_report.one_job(con, JOB, 10))

    @staticmethod
    def steps() -> int:
        with contextlib.closing(metrics_report._con()) as con:
            return con.execute("select count(*) from run_step").fetchone()[0]

    def test_the_database_reads_a_grown_log_again_without_doubling(self):
        self.fill()
        self.assertEqual(self.steps(), 5)
        time.sleep(0.01)
        runlog.measured("cut", JOB, 0, [("digger.more", "", 1, 1, 1, 1, 0, None, 0, 0, "x")], [])
        self.assertEqual(self.steps(), 6)
        self.assertEqual(records.lost(), [])


class Default(unittest.TestCase):
    """Nobody has to remember to measure a new tool: these fail when one isn't."""
    # The hooks and the server answer another program and hold no work of their own; the other is asked by git and by check.py.
    WITHOUT = {"agent_brief.py", "job_watch.py", "mcp_server.py", "trade_paths.py"}

    def test_every_command_is_measured(self):
        scripts = [*(ROOT / "tools").glob("*.py"), *(ROOT / "harness").rglob("*.py"), *(ROOT / "projects").rglob("*.py")]
        for path in scripts:
            text = path.read_text(encoding="utf-8")
            if "tests" in path.parts or path.name in self.WITHOUT or not re.search(r'^if __name__ == "__main__":', text, re.M):
                continue
            with self.subTest(path.name):
                self.assertRegex(text, r"(?m)^    with toolkit\.(command|logged)\(\):$", "end it as tools/toolkit.py shows")

    def test_every_worker_process_is_measured(self):
        for path in (ROOT / "tools").glob("*.py"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if re.match(r"\s*with ProcessPoolExecutor\(", line):
                    with self.subTest(path.name):
                        self.assertIn("initializer=metrics.worker", line)


class Cost(unittest.TestCase):
    def test_measuring_costs_next_to_nothing(self):
        """A million calls of a tiny function, and steps of a tenth of a millisecond, with and without. A machine that slows down halfway looks
        the same as a slow timer, so a bad round is measured again: a timer that is really slow fails all of them."""
        code = f"""
import sys, time
sys.path.insert(0, {str(ROOT / 'tools')!r})
import metrics
metrics.OURS = ('<',)
def tiny(x): return x + 1
def some(): return sum(range(8000))
def work():
    n = 0
    for _ in range(1000000): n = tiny(n)
    for _ in range(3000): some()
def took():
    began = time.process_time(); work(); return time.process_time() - began
plain = min(took() for _ in range(4))
run = metrics.begin('x', 'x'); run.next_save = 1e18
print(plain, min(took() for _ in range(4)))
"""
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "cost.py"
            file.write_text(code.replace("('<',)", repr((str(Path(tmp)) + os.sep,))), encoding="utf-8")
            rounds = []
            for _ in range(5):
                rounds.append(tuple(map(float, subprocess.run([sys.executable, str(file)], capture_output=True, text=True, check=True).stdout.split())))
                if rounds[-1][1] < rounds[-1][0] * 1.15 + 0.01:
                    return
        self.fail(f"slower with measuring in every round (without, with): {rounds}")


if __name__ == "__main__":
    unittest.main()
