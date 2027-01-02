"""The scores of an idea's ten answers (idea_score.py), in an empty private folder with made-up ideas."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import idea_score as s  # noqa: E402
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
        self.assertEqual(list(s.MEANS), list(s.QUESTIONS))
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

    def test_an_idea_answers_ten_questions_with_sources_that_exist(self):
        pages = {"gem/spark": "Spark", "mechanics/leech": "Leech"}
        said = {q: f"{q[0].upper()}{q[1:]}? So it does [gem/spark]." for q in ("what makes it OP", "what skill", "what resource", "how does it do damage", "how does it clear", "how does it move fast", "how does it survive", "what does it need")}
        said["what makes it OP"] += " In a pack: Spark feeds it. On the way: it holds 4 s. On a boss: Spark, 3 a second."
        said["what does it need"] += " 900 div in all."
        said |= {"int": "3. What interaction, if any? None.", "press": "What do you press? 0 s Spark."}

        def left(**more):
            return s.unanswered("\n".join({**said, **more}.values()), pages)
        self.assertEqual(left(), [])
        self.assertEqual(len(s.unanswered("A fine build", pages)), 10)
        op = "What makes it OP? Rage is full at once [gem/spark]. In a pack: no, another skill clears. On a boss: Spark."
        self.assertEqual(["doesn't run in a pack" in x or "does it run on the way" in x for x in left(**{"what makes it OP": op})], [True, True])
        self.assertIn("no price", left(**{"what does it need": "What does it need? A belt [gem/spark]."})[0])
        self.assertIn("still unknown", left(**{"how does it clear": "How does it clear? It chains, unproven [gem/spark]."})[0])
        self.assertIn("no source named", left(**{"what resource": "What resource? Mana."})[0])
        self.assertIn("gem/sparkle", left(**{"what skill": "**What skill?** [gem/sparkle]"})[0])
        self.assertIn("pack_clear.py", left(**{"how does it clear": "How does it clear? About 40%, my estimate [gem/spark]."})[0])
        self.assertEqual(left(int="What interaction, if any? It leeches [mechanics/leech#rate]."), [])
        with mock.patch.object(s.ledger, "rows", return_value=[{"id": "C-0001", "confidence": "pob-result", "claim": "much"}, {"id": "C-0002", "confidence": "measured", "claim": "much"}]):
            self.assertIn("only calculated", left(**{"what skill": "What skill? [C-0001]"})[0])
            self.assertEqual(left(**{"what skill": "What skill? [C-0002]"}), [])


if __name__ == "__main__":
    unittest.main()
