"""The scores of an idea's ten answers (idea_score.py), in an empty private folder with made-up ideas."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import idea_score as s  # noqa: E402
import ledger  # noqa: E402
import records  # noqa: E402


def lines(**other) -> list[str]:
    said = {q: f"{q} | 2 | game text | its own line says so" for q in s.MEANS} | other
    return [f"{n}. {x}" for n, x in enumerate(said.values(), 1)]


class Scores(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.addCleanup(records.forget)
        here = mock.patch.dict("os.environ", {"POE2_DATA_DIR": folder.name})
        here.start()
        self.addCleanup(here.stop)

    def test_every_question_has_four_meanings_and_the_readers_lines_are_read(self):
        self.assertEqual(list(s.MEANS), list(ledger.QUESTIONS))
        self.assertEqual({len(m) for m in s.MEANS.values()}, {4})
        got = s.read(lines(**{"what interaction, if any": "What interaction, if any? | none"}))
        self.assertEqual([x["score"] for x in got], [2, 2, None, 2, 2, 2, 2, 2, 2, 2])

    def test_a_half_scored_idea_or_a_strong_estimate_is_refused(self):
        for line, why in (("how it clears | 3 | estimate | it looks very wide", "an estimate"), ("how it clears | 5 | measured | it looks very wide", "needs 0 to 3"), ("how it clears | 2 | measured |", "and why"), ("", "how it clears: no score")):
            with self.assertRaises(SystemExit) as e:
                s.read(lines(**{"how it clears": line}))
            self.assertIn(why, str(e.exception))

    def test_the_weakest_is_named_and_later_reviews_are_held_against_it(self):
        weak = s.read(lines(**{"how it clears": "how it clears | 0 | measured | 12% of a screen"}))
        self.assertIn("weakest 0 of 3, how it clears. It doesn't work as it is", s.save("Mudball Roller", "r1", weak))
        s.save("Mudball Kicker", "r1", s.read(lines()))
        self.assertIn("nothing says", s.learn())
        records.save("last-reads", {"id": "LR-0001", "at": "2027-01-01T00:00:00Z", "kind": "build", "subject": "Mudball Roller - dev.xml", "asked": "a", "message": "m", "reader": "r2", "verdict": "fail", "read_at": "2027-01-01T00:00:00Z"})
        self.assertIn("how it clears: passed none; failed 1 with 0", s.learn())
        self.assertEqual([x["score"] for x in s.newest()["Mudball Roller"] if x["question"] == "how it clears"], [0])


if __name__ == "__main__":
    unittest.main()
