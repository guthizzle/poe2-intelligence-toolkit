#!/usr/bin/env python3
"""Tests that a deep dive opens only with a reason, files a gap and shows on the receipt, and that the build prompt reaches build jobs.
Run: python tools/tests/test_deep_dive.py"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import deep_dive  # noqa: E402
import find  # noqa: E402
import gaps  # noqa: E402
import receipt  # noqa: E402
import task  # noqa: E402
from test_gaps import Case as Private  # noqa: E402

TOPIC = "defensive-layers"
WHY = ("--stuck", "which recovery works while being hit", "--lacked", "no word on what stops recharge")


class DeepDive(Private):
    def opened(self, *args: str) -> str:
        return self.call(deep_dive.main, "open", *args)[1]

    def test_without_a_job_or_a_reason_nothing_opens(self):
        with self.assertRaises(SystemExit):
            self.opened(TOPIC, *WHY)
        self.call(task.main, "start", "build", "mudball witch")
        for args in ((TOPIC,), (TOPIC, "--stuck", "stuck", "--lacked", "no word on what stops recharge"), ("no-such-page", *WHY)):
            with self.assertRaises(SystemExit):
                self.opened(*args)
        self.assertFalse(gaps.tool_gaps())

    def test_an_opening_is_announced_filed_and_on_the_receipt(self):
        self.call(task.main, "start", "build", "mudball witch")
        out = self.opened(TOPIC, *WHY)
        self.assertLess(out.index("ANNOUNCE THIS NOW"), out.index("## What each layer misses"))
        self.assertEqual([g["tool"] for g in gaps.tool_gaps().values()], [deep_dive.PROMPT])
        code, out = self.finish()   # the filed gap answers finish's question about gaps
        self.assertEqual(code, 0, out)
        self.assertIn(f"DEEP DIVE OPENED: {TOPIC} (which recovery works while being hit)", out)
        body = json.loads(next(self.dir.glob("*.receipt.json")).read_text(encoding="utf-8"))
        self.assertIn("DEEP DIVE OPENED", receipt.line(body))

    def test_the_index_lists_every_page_and_search_shows_none(self):
        index = (deep_dive.PAGES / "INDEX.md").read_text(encoding="utf-8")
        for topic, summary in deep_dive.topics().items():
            self.assertIn(f"| [{topic}]({topic}.md) |", index)
            self.assertIn(summary, index)
            self.assertIsNone(find.kind_of(f"research/deep-dives/{topic}.md"))


class Prompt(Private):
    def test_only_a_build_job_prints_it_and_it_stays_short(self):
        said = task.HOW_TO_BUILD.read_text(encoding="utf-8")
        self.assertLess(len(said), 8000)
        self.assertIn("# How to invent and make a build", self.call(task.main, "start", "build", "mudball witch")[1])
        self.assertNotIn("# How to invent and make a build", self.call(task.main, "start", "price", "mudball witch")[1])


del Private   # or its own tests would run here too

if __name__ == "__main__":
    unittest.main()
