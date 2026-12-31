#!/usr/bin/env python3
"""A blind job keeps back what players and earlier jobs did, and nothing of what the game says. Run: python tools/tests/test_blind.py"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import blind  # noqa: E402
import find  # noqa: E402

WHO = ("Ice Shot",)


class Blind(unittest.TestCase):
    def test_what_is_kept_back(self):
        hides = lambda kind, ref, text, who=WHO: blind.hides(kind, ref, text, who)  # noqa: E731
        self.assertTrue(hides("ladder", "D-ladder/x", "Deadeyes"))
        self.assertTrue(hides("library", "mechanics/x", "23M poe.ninja DPS with Ice Shot"))
        self.assertTrue(hides("library", "meta/ladder-1-0#x", "Anything"))
        self.assertTrue(hides("library", "skills/x", "Most ladder Deadeyes link Ice Shot with this"))
        self.assertFalse(hides("library", "skills/x", "Ice Shot's shards hit once each"), "how the skill works stays")
        self.assertFalse(hides("library", "skills/x", "Most ladder Titans use Sunder"), "another skill's players say nothing about this one")
        self.assertFalse(hides("gem", "gems/ice-shot", "Ice Shot, used by players"))
        self.assertFalse(hides("ladder", "D-ladder/x", "Deadeyes", ()), "no blind job, nothing kept back")

    def test_only_a_blind_job_is_blind(self):
        for job, want in ((None, ()), ({"job": "x"}, ()), ({"job": "x", "blind": ["Ice Shot"]}, WHO)):
            with mock.patch("open_job.current", return_value=job):
                self.assertEqual(blind.subject(), want)

    def test_a_search_leaves_them_out_and_says_so(self):
        index = find.Index()
        with mock.patch.object(blind, "subject", return_value=WHO):
            rows = index.search("Ice Shot Deadeye ladder", 8)
        self.assertFalse([r[1] for r in rows if r[0] in blind.HIDDEN or r[1].startswith("meta/")])
        self.assertIn("kept back", blind.said(2))
        self.assertEqual(blind.said(0), "")

    def test_no_gear_is_lent_from_a_build_of_that_skill(self):
        import tempfile

        import skill_test
        from harness.components import builds
        with tempfile.TemporaryDirectory() as d:
            files = []
            for name, gem in (("one", "Ice Shot"), ("two", "Sunder")):
                f = Path(d) / f"{name}.xml"
                f.write_text(f'<PathOfBuilding2><Tree><Spec title="Endgame (lvl 95)"/></Tree><Skills><Skill><Gem nameSpec="{gem}"/></Skill></Skills></PathOfBuilding2>', encoding="utf-8")
                files.append(mock.Mock(path=f))
            with mock.patch.object(builds, "all_files", return_value=files), mock.patch.object(builds, "places", return_value=[None]):
                for who, want in (((), ["one", "two"]), (WHO, ["two"])):
                    with mock.patch.object(blind, "subject", return_value=who):
                        self.assertEqual([f.stem for f, _ in skill_test.donors()], want)


if __name__ == "__main__":
    unittest.main()
