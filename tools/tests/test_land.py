#!/usr/bin/env python3
"""Tests of land.py on a made-up library: drafts land with ids and index rows, and two branches that took the same id both land.

  python tools/tests/test_land.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import land  # noqa: E402

RAW = "---\nid: {id}\ntitle: {title}\nsummary: {title} said so.\nsource_type: wiki\nsource_url: https://example.com\nretrieved: 2026-01-02\ngame_version: 1.0.0\ncaptured_by: a test\n---\n\n## Capture\n\n{body}\n"
SORTED = "---\nid: {id}\ntitle: {title}\nsummary: {title} in short.\ndomain: mechanics\nfrom: [{source}]\ngame_version: 1.0.0\nstatus: curated\n---\n\n## Claims\n\n- It works. [{source}]\n"
PAGE = "---\nid: anything\ntitle: {title}\nsummary: {title} for readers.\ndomain: mechanics\ngame_version: 1.0.0\nconfidence: likely\nstatus: current\nsources: [{source}]\nupdated: 2026-01-01\nreviewed: 2026-01-01 by me\n---\n\nIt works [{source}].\n"


class Library(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.top = Path(folder.name)
        self.root = self.top / "one"
        for name, header in (("raw", "| Id | File | Source type | Game version | Status | Summary |"), ("sorted", "| Id | File | Domain | From | Status | Summary |"),
                             ("curated/mechanics", "| Id | File | Game version | Confidence | Status | Summary |"), ("curated", "| Domain | Index | Pages | Covers |")):
            (self.root / "research" / name).mkdir(parents=True, exist_ok=True)
            (self.root / "research" / name / "INDEX.md").write_text(f"# Index\n\n{header}\n|{'---|' * header.count(' | ')}---|\n", encoding="utf-8")
        with open(self.root / "research/curated/INDEX.md", "a", encoding="utf-8") as f:
            f.write("| mechanics | [mechanics/INDEX.md](mechanics/INDEX.md) | 0 | Everything |\n")
        first = self.root / "research/raw/2026-01-01_first.md"
        first.write_text(RAW.format(id="R-0001", title="First", body="Old."), encoding="utf-8")
        with open(self.root / "research/raw/INDEX.md", "a", encoding="utf-8") as f:
            f.write("| R-0001 | [2026-01-01_first.md](2026-01-01_first.md) | wiki | 1.0.0 | sorted | First said so. |\n")
        self.git("init", "-q", "-b", "main")
        self.settle(self.root)
        self.git("add", ".")
        self.git("commit", "-qm", "start")
        self.git("clone", "-q", "--bare", str(self.root), str(self.top / "hub"), where=self.top)
        self.git("remote", "add", "origin", str(self.top / "hub"))
        self.git("fetch", "-q", "origin")

    def git(self, *args, where=None):
        return subprocess.run(["git", *args], cwd=where or self.root, check=True, capture_output=True, text=True).stdout

    def settle(self, where):
        for key, value in (("user.name", "Tester"), ("user.email", "tester@example.com"), ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
            self.git("config", key, value, where=where)

    def draft(self, name, text):
        path = self.top / name
        path.write_text(text, encoding="utf-8")
        return path

    def set_of(self, slug, **more):
        """A source, its note and its page, citing each other."""
        return [self.draft(f"{slug}.md", RAW.format(id="R-new", title=slug.title(), body="New.")),
                self.draft(f"mechanics_{slug}.md", SORTED.format(id="S-new", title=slug.title(), source="R-new")),
                self.draft(f"{slug}-page.md", PAGE.format(title=slug.title(), source="S-new"))]

    def read(self, name, root=None):
        return ((root or self.root) / "research" / name).read_text(encoding="utf-8")

    def test_what_names_a_page_is_listed_and_nothing_changes(self):
        """T-land-remove-landed-pages-and-list-what-still-cites, the listing half."""
        land.add(self.set_of("leech"), [], self.root)
        self.git("add", ".")
        private = self.top / "private"
        (private / "ledgers").mkdir(parents=True)
        (private / "ledgers" / "combos.a-1.jsonl").write_text('{"evidence": ["mechanics/leech-page", "R-00021"]}\n', encoding="utf-8")
        before = self.git("status", "--porcelain")
        got = land.cites(["R-0002", "mechanics/leech-page"], self.root, private)
        self.assertEqual(got["R-0002"]["page"][:13], "research/raw/")
        self.assertEqual((set(got["R-0002"]["git"]), got["R-0002"]["private"]), ({"research/raw/INDEX.md", "research/sorted/INDEX.md", "research/sorted/mechanics_leech.md"}, {}))
        self.assertEqual(got["mechanics/leech-page"]["private"], {"ledgers/combos.a-1.jsonl": [1]})
        self.assertIn("mechanics_leech.md:", "\n".join(land.told_cites(got)))
        self.assertEqual(self.git("status", "--porcelain"), before)

    def test_drafts_that_cite_each_other_land_together(self):
        said = land.add(self.set_of("leech"), [], self.root)
        self.assertEqual([x.split()[0] for x in said], ["R-0002", "S-0001", "mechanics/leech-page"])
        self.assertIn("- It works. [R-0002]", self.read("sorted/mechanics_leech.md"))
        page = self.read("curated/mechanics/leech-page.md")
        self.assertIn("sources: [S-0001]", page)
        self.assertIn("reviewed: pending", page)
        self.assertIn("| R-0002 | [2026-01-02_leech.md](2026-01-02_leech.md) | wiki | 1.0.0 | sorted | Leech said so. |", self.read("raw/INDEX.md"))
        self.assertIn("(mechanics/INDEX.md) | 1 | Everything", self.read("curated/INDEX.md"))
        self.assertEqual(land.fill_all(self.root), 0)

    def test_a_bad_draft_writes_nothing(self):
        good, note, page = self.set_of("leech")
        for bad in (self.draft("a.md", RAW.format(id="R-0002", title="A", body="")), self.draft("b.md", "no front matter"),
                    self.draft("c.md", SORTED.format(id="S-x", title="C", source="R-0999")), self.draft("d.md", RAW.format(id="R-d", title="D" * 130, body="")),
                    self.draft("e.md", RAW.format(id="R-new", title="E", body=""))):
            with self.assertRaises(land.Refused, msg=bad.name):
                land.add([good, note, page, bad], [], self.root)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_long_summary_is_told_how_much_to_cut(self):
        with self.assertRaisesRegex(land.Refused, r'has 140 characters and may have 120: cut 20\. It fits up to "\.\.\.D{30}"'):
            land.add([self.draft("d.md", RAW.format(id="R-new", title="D" * 131, body="x"))], [], self.root)

    def test_a_number_on_another_branch_is_not_taken_again(self):
        self.git("checkout", "-qb", "other")
        land.add(self.set_of("leech")[:1], [], self.root)
        self.git("add", ".")
        self.git("commit", "-qm", "leech")
        self.git("push", "-q", "origin", "other")
        self.git("checkout", "-q", "main")
        self.assertEqual(land.add(self.set_of("block")[:1], [], self.root)[0].split()[0], "R-0003")

    def test_two_branches_with_the_same_ids_both_land(self):
        two = self.top / "two"
        self.git("clone", "-q", str(self.top / "hub"), str(two), where=self.top)
        self.settle(two)
        for root, slug in ((self.root, "leech"), (two, "block")):  # neither has pushed, so both take R-0002 and S-0001
            self.assertEqual(land.add(self.set_of(slug), [], root)[0].split()[0], "R-0002")
            self.git("add", ".", where=root)
            self.git("commit", "-qm", slug, where=root)
        self.git("push", "-q", "origin", "main")
        said = land.merge(two)
        self.assertIn("R-0002 is now R-0003", said)
        self.assertIn("S-0001 is now S-0002", said)
        self.assertIn("[R-0002]", self.read("sorted/mechanics_leech.md", two))
        self.assertIn("from: [R-0003]", self.read("sorted/mechanics_block.md", two))
        self.assertIn("sources: [S-0002]", self.read("curated/mechanics/block-page.md", two))
        rows = [line.split(" | ")[0] + line.split(" | ")[4] for line in self.read("raw/INDEX.md", two).splitlines() if line.startswith("| R-")]
        self.assertEqual(rows, ["| R-0001sorted", "| R-0002sorted", "| R-0003sorted"])
        self.assertIn("(mechanics/INDEX.md) | 2 | Everything", self.read("curated/INDEX.md", two))
        self.assertEqual((land.fill_all(two), self.git("status", "--porcelain", where=two)), (0, ""))
        self.git("push", "-q", "origin", "HEAD:main", where=two)

    def test_a_real_conflict_is_left_to_the_agent(self):
        two = self.top / "two"
        self.git("clone", "-q", str(self.top / "hub"), str(two), where=self.top)
        self.settle(two)
        for root, text in ((self.root, "one"), (two, "two")):
            (root / "notes.md").write_text(text, encoding="utf-8")
            self.git("add", ".", where=root)
            self.git("commit", "-qm", text, where=root)
        self.git("push", "-q", "origin", "main")
        with self.assertRaisesRegex(land.Refused, "notes.md"):
            land.merge(two)
        self.assertEqual(((two / "notes.md").read_text(), self.git("status", "--porcelain", where=two)), ("two", ""))


if __name__ == "__main__":
    unittest.main()
