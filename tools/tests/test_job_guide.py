#!/usr/bin/env python3
"""Tests that each step of a build says its own rules once, that nothing unfinished reads as finished, and that the owner's rules reach another copy.
Run: python tools/tests/test_job_guide.py"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import job_guide  # noqa: E402
import owner_rules  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402
import shared_records  # noqa: E402
import task  # noqa: E402
import whats_left  # noqa: E402
from test_gaps import Case as Private  # noqa: E402

BAR = {"what": "damage", "gear": "half a mirror", "least": 1_000_000, "goal": 2_000_000, "unit": "DPS", "said": "made up", "said_at": "2026-01-01"}


class Case(Private):
    def setUp(self):
        super().setUp()
        for patch in (mock.patch.object(shared_records, "SETTING", self.dir / "paths.json"),
                      mock.patch.object(shared_records, "beside", lambda: None)):
            patch.start()
            self.addCleanup(patch.stop)
        quiet = mock.patch.dict(os.environ)      # `task.py finish` runs this suite with POE2_PROOF set, which keeps the hints back
        quiet.start()
        self.addCleanup(quiet.stop)
        os.environ.pop("POE2_PROOF", None)

    def start(self, kind: str = "build") -> str:
        return self.call(task.main, "start", kind, "mudball witch")[1]


class Guide(Case):
    def test_each_step_has_its_words_and_they_stay_short(self):
        for kind, steps in job_guide.STEPS.items():
            text = job_guide.PAGES[kind].read_text(encoding="utf-8")
            pages = {step: job_guide.part(kind, step) for step in steps}
            self.assertEqual(sum(text.count(x) for x in pages.values()), len(pages))
            self.assertLess(len(pages.pop("idea")), 5000)
            for step, words in pages.items():
                self.assertTrue(100 < len(words) < 3000, f"{kind} {step}: {len(words)}")
        self.assertLess(len(job_guide.toolkit_prompt()), 5500)

    def test_gear_and_tree_by_turns_names_the_one_command(self):
        said = lambda kind: self.call(lambda: job_guide.by_turns(kind))[1]  # noqa: E731
        with mock.patch.dict(os.environ):
            os.environ.pop("POE2_TURN", None)
            self.by_turns(said)

    def by_turns(self, said):
        self.start("build")
        with mock.patch.object(job_guide, "job_tools", lambda job: set()):
            first = said("gear")
        self.assertTrue("try_out.py" in first and "mana_fight.py" in first, "cheap choices come before a long search")
        ran = mock.patch.object(job_guide, "job_tools", lambda job: {"try_out.py", "mana_fight.py"})
        ran.start()
        self.addCleanup(ran.stop)
        self.assertEqual(said("gear"), "", "all settled: nothing to say")
        again = said("gear")
        self.assertIn("long search 3 of this job", again)
        self.assertNotIn("by turns", again, "one kind alone isn't by turns")
        self.assertIn("quick_build.py search <build.xml> -o <new.xml> --from-worn", said("tree"))
        with mock.patch.dict(os.environ, {"POE2_TURN": "1"}):
            self.assertEqual(said("gear"), "", "another command runs it")
        self.start("tool")
        self.assertEqual([said("gear"), said("tree"), said("gear")], ["", "", ""], "not a build")

    def test_lines_only_other_copies_of_a_unique_have_are_said_once_a_job(self):
        import trade_link
        hat = {"explicit": ["(10-20)% increased Hats", "Gems have no Requirements"], "some_copies": ["Equipment has no Requirements", "Gems have no Requirements"]}
        build = self.dir / "hat.xml"
        build.write_text("<PathOfBuilding2><Items><Item id='1'>\nRarity: UNIQUE\nThe Hat\nMask\n{range:0.5}15% increased Hats\nGems have no Requirements\n</Item>"
                         "<Item id='2'>\nRarity: RARE\nOther\nMask\n</Item></Items></PathOfBuilding2>", encoding="utf-8")
        with mock.patch.object(trade_link, "unique", lambda name: [hat] if name == "The Hat" else []):
            self.assertEqual(job_guide.unread_lines(build), {"The Hat": ["Equipment has no Requirements"]})
            self.start("build")
            said = [self.call(lambda: job_guide.other_copies(build))[1] for _ in range(2)]
        self.assertIn("The Hat: Equipment has no Requirements", said[0])
        self.assertEqual(said[1], "")

    def test_every_job_gets_the_toolkits_prompt_then_its_own(self):
        for kind in task.PROOF:
            said = self.start(kind)
            self.assertLess(said.index("## Does it make sense?"), said.index(job_guide.job_prompt(kind)))
            self.assertEqual("## Changing this repository" in said, kind == "tool", kind)
            code, alone = self.call(task.main, "prompt", kind)
            self.assertEqual((code, alone.strip()), (0, job_guide.toolkit_prompt(kind) + "\n\n" + job_guide.job_prompt(kind)))

    def test_a_later_step_comes_once_from_its_tool_and_only_in_its_kind_of_job(self):
        self.assertEqual(job_guide.tell("build", "make"), "")
        said = self.start()
        for later in ("make", "finish", "stop"):
            self.assertNotIn(job_guide.part("build", later), said)
        self.assertEqual([job_guide.tell("build", s) for s in ("idea", "make", "make")], ["", job_guide.part("build", "make"), ""])
        self.assertEqual(job_guide.tell("craft", "judge"), "")
        self.assertIn(job_guide.part("build", "make"), self.call(task.main, "prompt", "build")[1])
        self.start("craft")
        self.assertEqual(job_guide.tell("craft", "judge"), job_guide.part("craft", "judge"))

    def test_a_stop_shows_its_words_first_and_only_once(self):
        self.start()
        stop = ("stop", "too slow", "--told", "nothing")
        code, said = self.call(task.main, *stop)
        self.assertEqual(code, 2)
        self.assertIn(job_guide.part("build", "stop"), said)
        self.assertEqual(self.call(task.main, *stop)[0], 0)

    def test_an_unfinished_file_lists_what_it_lacks(self):
        r = {"loadouts": [{"loadout": "Tiers 11-15"}], "findings": [{"level": "fail", "reason": None}, {"level": "warn", "reason": None}, {"level": "fail", "reason": "why"}]}
        said = whats_left.after_check(self.file, r)
        for part in ("NOT FINISHED", "1 warnings", "1 failed checks", "stages (", "in-game .build file", "shopping list", "fresh agent", "the receipt ("):
            self.assertIn(part, said)
        self.assertNotIn("stages (", whats_left.after_check(self.file, r, whole=False))
        with mock.patch.object(whats_left, "left", lambda *_: []):
            self.assertNotIn("NOT FINISHED", whats_left.after_check(self.file, r))


class Scripts(Case):
    def test_finish_asks_what_became_of_each_script(self):
        self.start()
        (self.dir / "my_search.py").write_text("", encoding="utf-8")
        code, said = self.finish("--gaps", "none")
        self.assertEqual(code, 2)
        self.assertIn("my_search.py", said)
        for wrong in ("my_search.py=dropped", "my_search.py=once:"):
            self.assertIn("once: <why", self.finish("--gaps", "none", "--script", wrong)[1])
        code, said = self.finish("--gaps", "none", "--script", "my_search.py=once: it only read this file")
        self.assertEqual(code, 0, said)
        body = json.loads(next(self.dir.glob("*.receipt.json")).read_text(encoding="utf-8"))
        self.assertEqual(body["scripts"], {"my_search.py": "once: it only read this file"})

    def test_older_scripts_are_not_asked_about(self):
        old = self.dir / "old.py"
        old.write_text("", encoding="utf-8")
        os.utime(old, (1, 1))
        self.start()
        self.assertEqual(self.finish("--gaps", "none")[0], 0)


class Shared(Case):
    def filled(self) -> Path:
        """Another copy's private folder with one of each thing the owner said."""
        other = self.dir / "other"
        with mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(other)}):
            records.save("owner-bars", {**BAR, "at": "2026-01-01T00:00:00.000000Z"})
            owner_rules.save(id="made-up", rule="Never jump", said="never jump", said_at="2026-01-01", source="made up", jobs=["build"], how="reader")
            records.forget()
        return other

    def test_a_copy_without_them_says_so_at_the_start_and_on_the_receipt(self):
        self.assertIn("WARNING: this copy holds none of the owner's rules, minimums, verdicts", self.start())
        self.assertNotIn("WARNING: this copy holds none", self.start("price"))
        self.start()
        self.assertIn("NOT HELD AGAINST THE OWNER'S RULES, MINIMUMS", self.finish("--gaps", "none")[1])

    def test_taking_copies_what_is_new_and_overwrites_nothing(self):
        other = self.filled()
        self.assertIn("Took 2 saves", shared_records.take(other))
        self.assertEqual([m for m in shared_records.missing() if m in ("rules", "minimums")], [])
        self.assertEqual(owner_rules.wanted("a made-up build"), ["damage on half a mirror: 1.0M DPS, the goal is 2.0M"])
        mine = next(p for n, p in shared_records.saves(paths.data_dir()).items() if n.startswith("owner-records/rules"))
        mine.write_text("{}", encoding="utf-8")
        self.assertIn("Took 0 saves", said := shared_records.take(other))
        self.assertIn("1 are different here and stayed", said)
        self.assertEqual(mine.read_text(encoding="utf-8"), "{}")

    def test_the_start_takes_from_the_remembered_folder_and_updates_it_first(self):
        other = self.filled()
        shared_records.take(other)
        self.assertEqual(json.loads((self.dir / "paths.json").read_text(encoding="utf-8")), {"shared_dir": str(other)})
        (other / ".git").mkdir()
        with mock.patch.object(shared_records.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as pull:
            self.assertIn("couldn't be updated first", shared_records.at_start())
        self.assertIn("--ff-only", pull.call_args[0][0])

    def test_a_folder_beside_the_toolkit_is_found_without_being_told(self):
        other = self.filled()
        with mock.patch.object(shared_records, "beside", lambda: other):
            said = self.start()
        self.assertIn("Took 2 saves", said)
        self.assertIn("made-up: Never jump", said)
        self.assertIn("damage on half a mirror: 1.0M", said)

    def test_a_folder_without_rules_is_refused(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            shared_records.take(self.dir)


del Private   # or its own tests would run here too

if __name__ == "__main__":
    unittest.main()
