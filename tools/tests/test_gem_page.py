#!/usr/bin/env python3
"""The gem tables hold everything a gem's page says, so no tool needs the page itself.

    python tools/tests/test_gem_page.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import db  # noqa: E402
import gem_page  # noqa: E402

PAGES = sorted((db.DATA / "skill-gems-1_0" / "gems").glob("*.md"))


@unittest.skipUnless(PAGES, "no gem pages here")
class Page(unittest.TestCase):
    def test_every_page_comes_back_from_the_tables(self):
        said = lambda text: [x for x in text.splitlines() if x.strip() and not x.startswith("## ") and not (x[0] == x[-1] == "*")]  # noqa: E731  a heading with nothing under it holds nothing
        for page in PAGES:
            self.assertEqual(said(gem_page.text(page.stem)), said(page.read_text(encoding="utf-8")), page.stem)

    def test_a_name_finds_each_gem_that_has_it(self):
        self.assertGreater(len(gem_page.named()["mace strike"]), 1)
        self.assertEqual(gem_page.text("no such gem"), "")


if __name__ == "__main__":
    unittest.main()
