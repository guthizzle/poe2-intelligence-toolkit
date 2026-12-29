#!/usr/bin/env python3
"""Tests for tools/private_check.py: private files, text, words and commits are caught, ordinary ones pass. Run: python tools/tests/test_private_check.py"""
from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import private_check  # noqa: E402

MAIL, SESSION = "jo.bloggs" + "@gmail.com", "https://claude.ai/" + "code/session_01AbC"  # in two parts, so this file passes


class Check(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "copy"
        self.own = self.root.parent / "own"
        self.own.mkdir()
        self.enterContext(mock.patch.dict(os.environ, POE2_DATA_DIR=str(self.own)))
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Pat Sample")
        self.git("config", "user.email", MAIL)
        self.write(".gitignore", "/ledgers/verdicts.jsonl\n")
        self.git("add", ".")
        self.git("commit", "-qm", "start")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, name: str, text: str = "x\n") -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def bad(self) -> str:
        return "\n".join(private_check.problems(self.root))

    def test_private_kinds_of_file(self):
        for name in ("ledgers/stat-prices.jsonl", "ledgers/combos.20261223-041502-9f3a1c.jsonl", "ledgers/postmortems/PM-0001-x.md", "data/prices/2026-12-23/prices.tsv",
                     "projects/x/records.sqlite", "projects/x/My build.build", "receipts/a.json", "local/paths.json"):
            self.write(name)
            self.assertIn(name, self.bad())
            (self.root / name).unlink()
        self.write("projects/x/mine.xml", "<PathOfBuilding2>\n")
        self.assertIn("mine.xml: a build file", self.bad())

    def test_private_text(self):
        for text in (MAIL, "C:\\Users\\" + "Jo\\a", "/home/" + "jo/a", SESSION, "ghp_" + "a" * 36, "eN" + "a" * 500):
            self.write("page.md", f"one\n{text}\n")
            self.assertIn("page.md:2: holds", self.bad(), text)

    def test_ordinary_files_pass(self):
        self.write("ledgers/combos.jsonl", "{}\n")
        self.write("ledgers/predictions.jsonl", "{}\n")
        self.write("ledgers/verdicts.jsonl", MAIL)  # ignored by Git
        self.write("examples/made-up.xml", "<PathOfBuilding2>\n")
        self.write("page.md", "maintainer@example.invalid, /home/user/x, C:\\Users\\<you>\\x, https://claude.ai/code\n")
        self.assertEqual(self.bad(), "")

    def test_words_on_your_own_list_are_found_and_not_repeated(self):
        (self.own / private_check.OWN_WORDS).write_text("# my characters\nMadeUpWitch\n", encoding="utf-8")
        self.write("page.md", "played by madeupwitch\n")
        self.assertIn("page.md:1: holds a word on your never-in-git.txt list", self.bad())
        self.assertNotIn("madeupwitch", self.bad().lower())

    def test_commits(self):
        self.write("page.md")
        self.git("add", ".")
        self.git("commit", "-qm", "fine")
        self.assertEqual(self.bad(), "", "a contributor may commit under their own address")
        (self.own / private_check.OWN_WORDS).write_text(MAIL + "\n", encoding="utf-8")
        self.assertIn("an author on your never-in-git.txt list", self.bad())
        self.git("commit", "-q", "--amend", "-m", f"x\n\nClaude-Session: {SESSION}")
        self.assertIn("holds a link to a private session", self.bad())

    def test_history_finds_what_was_public_once(self):
        self.write("page.md", MAIL)
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        self.write("page.md", "clean\n")
        self.git("-c", "user.name=m", "-c", f"user.email={private_check.MAINTAINER}", "commit", "-qam", f"by {SESSION}")
        there = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git("init", "-q", "--bare", "-b", "main", str(there))
        self.git("remote", "add", "origin", str(there))
        self.git("push", "-q", "origin", "HEAD:refs/heads/main", "HEAD:refs/heads/idea")
        self.git("checkout", "-q", "-b", "own")
        self.write("later.md", MAIL)
        self.git("add", ".")
        self.git("commit", "-qm", "not pushed")
        before = private_check.git(self.root, "for-each-ref")
        found = private_check.history(self.root)
        self.assertEqual([len([x for x in found if part in x]) for part in ("branch idea is public", "author isn't the maintainer", "committer isn't", "message holds a link", "page.md (git show", "later.md")],
                         [1, 2, 2, 1, 1, 0], found)
        self.assertEqual(private_check.git(self.root, "for-each-ref"), before, "it changes nothing")

    def test_history_reads_what_people_wrote_and_the_run_logs(self):
        box = io.BytesIO()
        with zipfile.ZipFile(box, "w") as z:
            z.writestr("job.txt", f"C:\\Users\\RUNNER~1\\x\n{MAIL}")
        said = {"repos/a/b/issues": [{"number": 3, "pull_request": {}, "title": "t", "body": SESSION, "html_url": "url3"}],
                "repos/a/b/actions/runs": [{"id": 1, "status": "completed"}, {"id": 2, "status": "completed"}, {"id": 3, "status": "queued"}]}

        def listed(path):
            return said.get(path.split("?")[0], [])

        def api(path):
            if "/2/" in path:
                raise OSError("gone (HTTP 410)")
            return box.getvalue()
        with mock.patch.object(private_check, "listed", listed), mock.patch.object(private_check, "api", api):
            self.assertEqual(private_check.talk("a/b", None)[1:], ["url3: holds a link to a private session or page"])
            self.assertEqual(private_check.run_logs("a/b", None), ["run log 1: holds a mail address", "1 runs aren't finished, so their logs weren't read"])

    def test_many_alike_are_counted(self):
        out = private_check.summed([f"commit {n}: the author isn't the maintainer" for n in range(9)] + ["page.md (git show 1), line 2: holds x"], 3)
        self.assertEqual((len(out), out[3]), (5, "... and 6 more like the last line; --all lists them"))

    def test_the_hook_stops_only_text_for_github(self):
        def why(command: str) -> str:
            return private_check.hook({"tool_name": "Bash", "tool_input": {"command": command}})
        self.assertIn("a link to a private session", why(f"gh api repos/a/b/pulls -f body='by {SESSION}'"))
        self.assertEqual([why("gh api repos/a/b/pulls -f body='x'"), why(f"echo {SESSION}")], ["", ""])

    def test_a_maintainer_pushes_to_main_only_and_opens_no_pull_request(self):
        def refused(there: str, commit: str = "a" * 40) -> bool:
            return bool(private_check.branches(f"refs/heads/x {commit} {there} {'0' * 40}\n", self.root))
        self.assertFalse(refused("refs/heads/idea"), "somebody else works from a fork")
        self.git("config", "user.email", private_check.MAINTAINER)
        self.assertEqual([refused("refs/heads/idea"), refused("refs/tags/v1"), refused("refs/heads/main"), refused("refs/heads/idea", "0" * 40)],
                         [True, True, False, False])
        api = "gh api repos/a/poe2-intelligence-toolkit/pulls"
        for owns, answers in ((True, [True, True, False, False]), (False, [False] * 4)):
            with mock.patch.object(private_check, "maintainer", return_value=owns):
                self.assertEqual([bool(private_check.hook({"tool_name": "Bash", "tool_input": {"command": c}})) for c in
                                  (f"{api} -f title=x -f head=y", "gh pr create --fill", f"{api}?state=all", f"{api}/1/files")], answers)

    def test_git_runs_it_before_a_push(self):
        private_check.switch_on(self.root)
        self.assertEqual(private_check.git(self.root, "config", "core.hooksPath").strip(), "tools/git-hooks")
        self.assertTrue((private_check.paths.ROOT / "tools" / "git-hooks" / "pre-push").is_file())


if __name__ == "__main__":
    unittest.main()
