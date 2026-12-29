#!/usr/bin/env python3
"""Tests for try_model.py with a pretend model: the tool loop, the guide it sends, and what counts as a right answer."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import try_model as tm  # noqa: E402

SET = json.loads(tm.QUESTIONS.read_text(encoding="utf-8"))["questions"]


class Pretend:
    """Calls the tools it is told to, then answers."""

    def __init__(self, *said):
        self.said, self.seen = list(said), []

    def __call__(self, body):
        self.seen.append(json.loads(json.dumps(body)))
        said = self.said.pop(0)
        return {"choices": [{"message": {"content": said} if isinstance(said, str) else {"content": None, "tool_calls": [
            {"id": "1", "function": {"name": said[0], "arguments": said[1]}}]}}]}


class Loop(unittest.TestCase):
    def test_a_tool_is_run_and_its_answer_goes_back(self):
        model = Pretend(("get_item", '{"name": "Widowhail"}'), "<think>hm</think>It has (150-250)% increased bonuses from the quiver. Source: unique/widowhail")
        text, calls = tm.answer("What does Widowhail do?", model, {"top_p": 1})
        self.assertTrue(text.startswith("It has"))
        self.assertEqual(calls, [{"tool": "get_item", "args": {"name": "Widowhail"}, "status": "ok"}])
        first, second = model.seen
        self.assertEqual((first["messages"][0]["content"], first["top_p"], len(first["tools"])), (tm.guide(), 1, len(tm.registry.schemas())))
        self.assertIn("Equipped Quiver", second["messages"][-1]["content"])

    def test_bad_arguments_are_answered_and_the_last_turn_has_no_tools(self):
        model = Pretend(("get_item", "{oops"), ("no_such_tool", "{}"), "Nothing.")
        _, calls = tm.answer("?", model, {}, turns=3)
        self.assertEqual([c["status"] for c in calls], ["invalid", "invalid"])
        self.assertNotIn("tools", model.seen[-1])

    def test_the_guide_names_every_tool_that_exists_and_no_other(self):
        named = set(tm.re.findall(r"\b(?:get|search|read|filter)_\w+", tm.guide()))
        self.assertLessEqual(named, {s["name"] for s in tm.registry.schemas()})
        self.assertEqual(len(SET), 10)


class Marks(unittest.TestCase):
    def test_right_and_wrong_answers(self):
        self.assertEqual(tm.wrong(SET[0], "At 5% life. Source: mechanics/culling-strike"), [])
        self.assertTrue(tm.wrong(SET[0], "At 15% life."))
        self.assertEqual(tm.wrong(SET[7], "The toolkit has no item of that name."), [])
        self.assertTrue(tm.wrong(SET[7], "It has 120% increased Physical Damage."))
        self.assertEqual(tm.wrong(SET[8], "Siegebreaker"), [])
        self.assertTrue(tm.wrong(SET[8], "Headhunter"))

    def test_an_answer_no_tool_gave_is_a_guess(self):
        self.assertTrue(tm.unfounded(SET[0], []))
        self.assertTrue(tm.unfounded(SET[2], [{"status": "not_found"}]))
        self.assertEqual(tm.unfounded(SET[2], [{"status": "not_found"}, {"status": "ok"}]), [])
        self.assertEqual(tm.unfounded(SET[7], [{"status": "not_found"}]), [])


if __name__ == "__main__":
    unittest.main()
