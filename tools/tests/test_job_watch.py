#!/usr/bin/env python3
"""Tests tools/job_watch.py: which calls are web visits, which files a craft job is refused. Run: python tools/tests/test_job_watch.py"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import job_watch  # noqa: E402
import runlog  # noqa: E402

OLD = "/data/archive/crafting-2026-12-29/crafting/steps.json"


class Watch(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        for patch in (mock.patch.object(runlog, "LOCAL", Path(box.name) / "logs"), mock.patch.object(runlog, "CURRENT", Path(box.name) / "job.json")):
            patch.start()
            self.addCleanup(patch.stop)

    def job(self, kind: str) -> None:
        runlog.CURRENT.write_text(json.dumps({"id": "j", "kind": kind}), encoding="utf-8")

    def test_what_counts_as_a_visit(self):
        for tool, given, want in (
                ("WebSearch", {"query": "x"}, ["web search"]), ("WebFetch", {"url": "poe2db.tw/us/Bow"}, ["poe2db.tw"]),
                ("mcp__remote-devices__Claude_Browser__navigate", {"url": "https://www.poe.ninja/poe2"}, ["poe.ninja"]),
                ("mcp__claude-in-chrome__get_page_text", {"tabId": 1}, ["an open page"]), ("mcp__claude-in-chrome__tabs_context_mcp", {}, []),
                ("Bash", {"command": "curl -s https://poe2db.tw/x"}, ["poe2db.tw"]), ("Bash", {"command": "echo https://poe2db.tw/x"}, []),
                ("Bash", {"command": "python tools/top_gear.py items Gloves"}, []), ("Read", {"file_path": "a"}, [])):
            with self.subTest(tool=tool, given=given):
                self.assertEqual(job_watch.visits(tool, given), want)

    def test_what_is_left_to_log(self):
        seen = ["an open page", "poe.ninja", "youtu.be", "github.com", "localhost", "web search"]
        self.assertEqual(job_watch.unlogged(seen, []), ["poe.ninja", "youtu.be", "web search"])
        self.assertEqual(job_watch.unlogged(seen, ["https://poe.ninja/poe2/builds"]), ["youtu.be"])
        self.assertEqual(job_watch.unlogged(seen, ["poe.ninja and a youtube.com short"]), [])
        self.assertEqual(job_watch.unlogged(["an open page"], []), ["an open page"])

    def test_archived_craft_files_are_refused_in_a_craft_job_only(self):
        calls = [{"tool_name": "Read", "tool_input": {"file_path": OLD}}, {"tool_name": "Bash", "tool_input": {"command": f"cat {OLD}"}},
                 {"tool_name": "Bash", "tool_input": {"command": "cd archive; ls crafting-2026-12-29"}}, {"tool_name": "Read", "tool_input": {"file_path": OLD.replace("/", "\\")}}]
        self.job("craft")
        for call in calls:
            self.assertIn("craft.py", job_watch.hook(call), call)
        self.assertEqual(runlog.seen("j")["archive"], ["Read", "Bash"])
        fine = {"tool_name": "Read", "tool_input": {"file_path": "/data/profit-crafting/crafting-alt-route-2026-12-29/sim.py"}}
        self.assertEqual(job_watch.hook(fine), "")
        self.job("research")
        self.assertEqual([job_watch.hook(c) for c in calls], [""] * 4)

    def test_nothing_is_noted_without_a_job_and_each_thing_once(self):
        call = {"tool_name": "WebFetch", "tool_input": {"url": "https://poe.ninja"}}
        job_watch.hook(call)
        self.assertEqual(runlog.seen("j"), {})
        self.job("price")
        job_watch.hook(call), job_watch.hook(call), job_watch.hook({"tool_name": "Bash", "tool_input": {"command": "python tools/task.py finish price x"}})
        self.assertEqual(runlog.seen("j"), {"web": ["poe.ninja"], "watching": ["yes"]})

    def test_the_hook_answers_as_claude_code_expects(self):
        done = subprocess.run([sys.executable, job_watch.__file__], input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": "x"}}), capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr.strip()), (0, ""))


if __name__ == "__main__":
    unittest.main()
