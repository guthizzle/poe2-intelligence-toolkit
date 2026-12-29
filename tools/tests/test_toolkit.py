#!/usr/bin/env python3
"""Tests for the shared start of every tool (tools/toolkit.py), on throwaway git repositories. Run: python tools/tests/test_toolkit.py"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import toolkit  # noqa: E402

# Run by hooks before every command or subagent, so they must not wait for the network; ask.py and mcp_server.py
# warn inside each answer (harness/core.py).
EXEMPT = {"trade_paths.py", "job_watch.py", "agent_brief.py", "ask.py", "mcp_server.py"}


def sh(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


class Repos(unittest.TestCase):
    """main: where others push. copy: a clone, as an agent has it."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.main, self.copy = Path(tmp.name) / "main", Path(tmp.name) / "copy"
        self.main.mkdir()
        sh(self.main, "init", "-q", "-b", "main")
        self.push("README.md")
        sh(self.main.parent, "clone", "-q", str(self.main), str(self.copy))

    def push(self, *names: str) -> None:
        for name in names:
            path = self.main / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{time.time_ns()}", encoding="utf-8")
        sh(self.main, "add", "-A")
        sh(self.main, "commit", "-q", "-m", "change")

    def test_current_copy_says_nothing(self):
        v = toolkit.version(self.copy)
        self.assertEqual((v["behind"], v["checked"], toolkit.notice(v)), (0, True, ""))

    def test_names_changed_tools_and_rules_and_counts_the_rest(self):
        self.push("CLAUDE.md", "tools/x.py", "tools/tests/test_x.py", "research/page.md")
        v = toolkit.version(self.copy)
        self.assertEqual((v["behind"], v["rules"], v["tools"], v["other"]), (1, ["CLAUDE.md"], ["tools/x.py"], 2))
        for part in ("1 commit(s) behind", "tools/x.py", "CLAUDE.md", "2 other", "git merge origin/main"):
            self.assertIn(part, toolkit.notice(v))

    def test_library_changes_alone_dont_make_a_result_unsafe(self):
        self.push("research/page.md")
        v = toolkit.version(self.copy)
        self.assertEqual((v["behind"], toolkit.outdated(v)), (1, []))

    def test_own_commits_are_not_reported_as_changes_on_main(self):
        (self.copy / "tools").mkdir()
        (self.copy / "tools/mine.py").write_text("1", encoding="utf-8")
        sh(self.copy, "add", "-A")
        sh(self.copy, "commit", "-q", "-m", "mine")
        self.push("research/page.md")
        self.assertEqual(toolkit.version(self.copy)["tools"], [])

    def test_fetches_at_most_every_ten_minutes_unless_forced(self):
        now = time.time()
        toolkit.version(self.copy, now=now)
        self.push("tools/x.py")
        self.assertEqual(toolkit.version(self.copy, now=now + 500)["behind"], 0)
        self.assertEqual(toolkit.version(self.copy, now=now + 700)["behind"], 1)
        self.push("tools/y.py")
        self.assertEqual(toolkit.version(self.copy, now=now + 710, force=True)["behind"], 2)

    def test_changes_nothing_but_the_view_of_main(self):
        sh(self.copy, "fetch", "-q", "origin", "main")
        before = (self.copy / ".git/FETCH_HEAD").read_bytes(), sh(self.copy, "rev-parse", "HEAD")
        self.push("tools/x.py")
        toolkit.version(self.copy)
        self.assertEqual(((self.copy / ".git/FETCH_HEAD").read_bytes(), sh(self.copy, "rev-parse", "HEAD")), before)

    def test_offline_says_not_checked(self):
        sh(self.copy, "remote", "set-url", "origin", str(self.main) + "-gone")
        v = toolkit.version(self.copy)
        self.assertFalse(v["checked"])
        self.assertIn("not checked", toolkit.notice(v))
        self.assertIn(v["why"], toolkit.notice(v))
        self.assertRegex(v["why"], r"(?i)repository|remote")   # git's own words

    def test_a_forced_check_waits_longer_and_says_when_nobody_answered(self):
        waited = []

        def hang(cmd, timeout, **_):
            waited.append(timeout)
            raise subprocess.TimeoutExpired(cmd, timeout)
        with mock.patch.object(toolkit.subprocess, "run", hang):
            for force in (False, True):
                why = []
                self.assertIsNone(toolkit.fetch(self.copy, force, time.time() + 9999 * (1 + force), why))
        self.assertEqual(waited, [toolkit.FETCH_TIMEOUT, toolkit.FORCED_TIMEOUT])
        self.assertEqual(why, ["no answer in 30 seconds"])

    def test_no_clone(self):
        with tempfile.TemporaryDirectory() as plain:
            self.assertIn("isn't a git clone", toolkit.notice(toolkit.version(Path(plain))))
        (self.copy / "inside").mkdir()   # a download unpacked inside some other repository
        self.assertIsNone(toolkit.version(self.copy / "inside")["commit"])

    def tool(self, body: str) -> subprocess.CompletedProcess:
        """Run a made-up tool in the copy, with the real toolkit.py and what it imports beside it."""
        folder = self.copy / "tools"
        folder.mkdir(exist_ok=True)
        for name in ("toolkit.py", "runlog.py", "metrics.py", "paths.py", "job_watch.py"):
            (folder / name).write_bytes(Path(toolkit.__file__).with_name(name).read_bytes())
        (folder / "x.py").write_text(f"import sys\nimport toolkit\nwith toolkit.command():\n    {body}\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k not in ("CI", "POE2_VERSION_CHECK")} | {"POE2_LOG": "0"}
        return subprocess.run([sys.executable, str(folder / "x.py")], capture_output=True, text=True, env=env)

    def test_a_command_keeps_its_output_and_exit_code(self):
        self.push("tools/other.py")
        done = self.tool("print('answer'); sys.exit(3)")
        self.assertEqual((done.returncode, done.stdout), (3, "answer\n"))
        self.assertIn("tools/other.py", done.stderr)


class EveryTool(unittest.TestCase):
    def test_every_script_checks_its_version(self):
        for path in sorted((toolkit.ROOT / "tools").glob("*.py")):
            text = path.read_text(encoding="utf-8")
            if path.name in EXEMPT or not re.search(r'^if __name__ == "__main__":', text, re.M):
                continue
            with self.subTest(path.name):
                self.assertRegex(text, r'(?m)^if __name__ == "__main__":\n    import toolkit\n    with toolkit\.command\(\):\n')

    def test_switched_off_for_ci_and_tests(self):
        for env in ({"CI": "true"}, {"POE2_VERSION_CHECK": "0"}):
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertTrue(toolkit.switched_off())
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(toolkit.switched_off())


class MissingFile(unittest.TestCase):
    def test_a_file_the_command_names_is_said_to_be_missing_and_any_other_still_crashes(self):
        gone = str(Path(tempfile.gettempdir()) / "no-such-build.xml")
        with mock.patch.object(sys, "argv", ["tool", gone]), self.assertRaisesRegex(SystemExit, "there is no .*no-such-build.xml$"):
            with toolkit.missing_file():
                open(gone, encoding="utf-8")
        with mock.patch.object(sys, "argv", ["tool"]), self.assertRaises(FileNotFoundError):
            with toolkit.missing_file():
                open(gone, encoding="utf-8")


class Reading(unittest.TestCase):
    def test_files_are_read_together_in_their_order_and_a_missing_one_is_left_out(self):
        import paths
        with tempfile.TemporaryDirectory() as tmp:
            files = [Path(tmp) / n for n in ("b", "gone", "a")]
            files[0].write_text("1"), files[2].write_text("2")
            self.assertEqual(list(paths.texts(files).values()), ["1", "2"])


class Turns(unittest.TestCase):
    def test_a_second_long_search_waits_and_what_a_search_starts_does_not(self):
        if toolkit.fcntl is None:
            return  # Windows: searches don't wait there
        code = "import sys, time; sys.path.insert(0, sys.argv[1]); import toolkit; toolkit.turn(sys.argv[2]); print('mine', flush=True); time.sleep(float(sys.argv[3]))"
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items() if k != "POE2_TURN"} | {"TMPDIR": tmp}

            def start(name, seconds, **more):
                return subprocess.Popen([sys.executable, "-c", code, str(Path(toolkit.__file__).parent), name, str(seconds)], env={**env, **more},
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            first = start("gear one", 1.5)
            self.assertEqual(first.stdout.readline(), "mine\n")
            began = time.time()
            inner, second = start("part of it", 0, POE2_TURN="held"), start("gear two", 0)
            inner.communicate()
            self.assertIsNone(first.poll(), "a step of the search that holds the turn goes straight on")
            _, said = second.communicate()
            self.assertGreater(time.time() - began, 1)
            self.assertIn("gear one", said)
            first.communicate()


if __name__ == "__main__":
    unittest.main()
