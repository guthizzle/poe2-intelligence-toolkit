#!/usr/bin/env python3
"""COMMANDS.md lists every command, and a tool that lacks data tells the agent to decide for itself. Made-up files only."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import check  # noqa: E402
import toolkit  # noqa: E402
from harness.core import Problem, problem_envelope  # noqa: E402


class Page(unittest.TestCase):
    def said(self, page: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tools").mkdir()
            (root / "tools" / "dig.py").write_text('if __name__ == "__main__":\n    pass\n', encoding="utf-8")
            (root / "tools" / "helper.py").write_text("X = 1\n", encoding="utf-8")  # imported only: no command
            (root / "COMMANDS.md").write_text(page, encoding="utf-8")
            before = len(check.problems)
            old, check.ROOT = check.ROOT, root
            try:
                check.check_commands(root, ["get_thing"])
            finally:
                check.ROOT = old
            new = check.problems[before:]
            del check.problems[before:]
            return new

    def test_complete_page_passes(self):
        self.assertEqual(self.said("- `dig.py`: digs\n- `get_thing`: a thing\n"), [])

    def test_missing_and_gone_names_fail(self):
        self.assertIn("dig.py is missing", self.said("- `get_thing`: a thing\n")[0])
        self.assertIn("get_thing is missing", self.said("- `dig.py`: digs\n")[0])
        self.assertIn("old.py is no command", self.said("- `dig.py` `get_thing` `old.py`\n")[0])


class Names(unittest.TestCase):
    def test_a_name_nothing_defines_is_found(self):
        code = "import os\nx = 1\ndef top(a):\n    global made\n    made = a\n    n = 2\n    return [os, made, x, n, json.loads(a), *(i for i in a)]\nprint(__file__, gone)\n"
        self.assertEqual(check.undefined_names(code, "made_up.py"), [(7, "json"), (8, "gone")])


class Decide(unittest.TestCase):
    def message(self, status: str, tool: str = "get_item") -> str:
        return problem_envelope(tool, Problem(status, "No +3 melee in the data."), [])["error"]["message"]

    def test_missing_data_is_named_first_and_then_left_to_the_agent(self):
        for status in ("not_found", "unavailable"):
            self.assertEqual(self.message(status), "No +3 melee in the data. " + toolkit.DECIDE)

    def test_a_bad_call_or_a_missing_build_file_is_not_a_decision(self):
        self.assertNotIn(toolkit.DECIDE, self.message("invalid"))
        self.assertNotIn(toolkit.DECIDE, self.message("not_found", "get_build"))


if __name__ == "__main__":
    unittest.main()
