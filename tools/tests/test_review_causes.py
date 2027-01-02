#!/usr/bin/env python3
"""The causes that failed reviews name (review_causes.py), in an empty private folder with made-up reviews."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import records  # noqa: E402
import review_causes as rc  # noqa: E402


class Causes(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.addCleanup(records.forget)
        p = mock.patch.dict(os.environ, {"POE2_DATA_DIR": d.name})
        p.start()
        self.addCleanup(p.stop)

    def call(self, *args) -> str:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", *map(str, args)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.code = rc.main()
        return out.getvalue()

    def stops(self, *args) -> str:
        with self.assertRaises(SystemExit) as e:
            self.call(*args)
        return str(e.exception)

    def failed(self, review, *found, kind="recorder", subject="the recorder"):
        return self.call("failed", kind, subject, "--review", review, *(x for f in found for x in ("--found", f)))

    def prints(self, by_review):
        """Each earlier failure's proof prints this."""
        return mock.patch.object(rc, "run_on", lambda proof, review, folder: by_review[review])

    def test_a_bug_holds_up_nothing_until_it_comes_back(self):
        self.assertIn("fix it with its test", self.failed("round 1", "a digit was lost | bug | new: lost-digit"))
        self.assertIn("Nothing holds it up", self.call("ready", "recorder", "the recorder"))
        self.assertIn("CAME BACK, lost-digit: also in round 1", self.failed("round 2", "a digit was lost at the front | bug | same: lost-digit"))
        self.assertIn("lost-digit", self.call("ready", "recorder"))
        self.assertEqual(self.code, 1)
        self.assertIn("Nothing holds it up", self.call("ready", "craft"))

    def test_two_readers_of_one_version_are_not_a_cause_that_came_back(self):
        for _ in range(2):
            said = self.failed("run 1", "x | bug | new: odd-name" if _ == 0 else "x | bug | same: odd-name")
        self.assertNotIn("CAME BACK", said)

    def test_a_mend_counts_only_for_the_kinds_of_work_it_was_shown_on(self):
        self.failed("LR-1", "x | source | new: no-cost-told", kind="build", subject="a")
        with self.prints({"LR-1": "cost: none told"}):
            self.assertIn("is mended", self.call("mend", "no-cost-told", "--what", "the check now asks each build for its cost", "--proof", "check.py {}", "--caught", "cost:"))
        said = self.failed("LR-2", "x | source | same: no-cost-told", kind="answer", subject="b")
        self.assertIn("MENDED ELSEWHERE ONLY, no-cost-told", said)
        self.assertIn("Nothing holds it up", self.call("ready", "build", "a"))
        self.assertIn("no-cost-told", self.call("list", "answer"))
        ran = lambda proof, review, folder: "cost: none told" if proof.startswith("check") else "pack would take it as it was."  # noqa: E731
        args = ("mend", "no-cost-told", "--kind", "answer", "--what", "the check now asks each answer for its cost", "--proof", "check.py {}", "--caught", "cost:")
        with mock.patch.object(rc, "run_on", ran):
            self.assertIn("nobody runs it before", self.stops(*args))
        asked = []
        by_words = lambda proof, review, folder: asked.append(proof) or ("cost: none told" if proof.startswith("check") or proof.endswith("--words") else "")  # noqa: E731
        with mock.patch.object(rc, "run_on", by_words), mock.patch.object(rc, "TOOLS", rc.TOOLS):
            self.assertIn("is mended", self.call(*args))
        self.assertEqual(asked, ["check.py {}", "last_read.py again LR-2 --words"], "what the words show needs no build measured")
        self.failed("LR-3", "x | source | same: no-cost-told", kind="answer", subject="c")
        args = (*args[:-1], "cost:", "--without", "LR-2=shown a moment ago")
        with self.prints({"LR-3": "cost: none told"}):
            self.assertIn("is mended", self.call(*args))
        self.assertIn("No cause holds up", self.call("list", "answer"))

    def test_a_page_drawn_anew_from_one_saved_craft_is_another_version(self):
        """One saved craft failed 13 page reviews with changes to the page between them."""
        self.failed("run 1~aaaaaa", "x | bug | new: odd-name")
        self.assertIn("CAME BACK", self.failed("run 1~bbbbbb", "x | bug | same: odd-name"))
        with self.prints({"run 1": "fine"}):
            self.assertIn("for run 1", self.call("mend", "odd-name", "--what", "every name comes from one table now", "--proof", "check.py {}", "--gone", "No private data"))

    def test_a_cause_at_the_source_holds_up_its_own_work_at_once(self):
        self.failed("run 1", "prices belong to the plan | source | new: plan-prices", kind="craft", subject="ring")
        self.assertIn("plan-prices", self.call("ready", "craft", "ring"))
        self.assertIn("Nothing holds it up", self.call("ready", "craft", "sword"))
        self.failed("run 1", "squeezed | source | new: list-squeezed", kind="craft-use", subject="ring")
        self.assertIn("list-squeezed", self.call("ready", "craft-use", "sword"), "one page serves every craft")

    def test_mended_means_gone_on_every_earlier_failure(self):
        self.failed("round 1", "covered lines | source | new: covered-line")
        self.failed("round 2", "covered lines | source | same: covered-line")
        args = ("mend", "covered-line", "--what", "a covered line is never a step any more", "--proof", "check.py {}", "--gone", "No private data")
        with self.prints({"round 1": "No private data here", "round 2": "fine"}):
            self.assertIn("still there in round 1", self.stops(*args))
        with self.prints({"round 1": "fine", "round 2": "fine"}):
            self.assertIn("for round 1, round 2", self.call(*args))
            self.assertIn("no tool can print", self.stops(*args[:-1], "words that no tool " + "prints, ever"))
        self.assertIn("Nothing holds it up", self.call("ready", "recorder"))
        self.assertIn("it didn't hold: a covered line is never", self.failed("round 3", "covered again | bug | same: covered-line"))
        with self.prints({"round 1": "seen", "round 2": "", "round 3": "seen"}):
            self.assertIn("misses it in round 2", self.stops("mend", "covered-line", "--what", "a check now finds every covered line", "--proof", "check.py {}", "--caught", "seen"))

    def test_by_eye_a_fresh_agent_looks_at_every_one(self):
        self.failed("round 1", "dull | source | new: dull-thing")
        self.call("failed", "recorder", "the recorder", "--review", "round 2", "--found", "dull | source | same: dull-thing", "--reader", "ann")
        args = ("mend", "dull-thing", "--what", "the whole thing was drawn anew", "--saw", "round 1=it is lively and clear now")
        self.assertIn("round 2", self.stops(*args, "--reader", "bob"))
        both = (*args, "--saw", "round 2=also lively and clear now")
        self.assertIn("named it", self.stops(*both, "--reader", "ann"))
        self.assertIn("is mended", self.call(*both, "--reader", "bob"))

    def test_every_cause_is_sorted_and_named(self):
        for text, why in (("dull", "ends with"), ("dull | bug", "ends with"), ("dull | bug | same: nothing-known", "is called"), ("dull | bug | new: X", "isn't an id"), ("bug | new: no-words", "say the cause")):
            self.assertIn(why, self.stops("failed", "page", "p", "--review", "r", "--found", text), text)

    def test_a_page_is_tried_in_every_way_the_owner_named(self):
        tried = [f"{k}=works, two presses and no sums" for k in rc.USE if k != "mistake"]
        with self.assertRaises(SystemExit) as e:
            rc.used([*tried, "mistake=works"], "pass")
        self.assertIn("mistake:", str(e.exception))
        self.assertNotIn("choose:", str(e.exception))
        no = [*tried, "mistake=fails, a wrong press lost my item"]
        self.assertIn("mistake: fails, a wrong press", rc.used(no, "fail"))
        with self.assertRaises(SystemExit):
            rc.used(no, "pass")

    def test_a_proof_that_breaks_proves_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            script = Path(d, "breaks.py")
            script.write_text("raise ValueError", encoding="utf-8")
            with self.assertRaises(SystemExit):
                rc.run_on(f'"{script.as_posix()}" {{}}', "round 1", Path(d))
            script.write_text("import sys; print('looked at', sys.argv[1])", encoding="utf-8")
            self.assertIn("looked at round 1", rc.run_on(f'"{script.as_posix()}" {{}}', "round 1", Path(d)))


if __name__ == "__main__":
    unittest.main()
