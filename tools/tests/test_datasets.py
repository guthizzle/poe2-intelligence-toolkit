#!/usr/bin/env python3
"""Tests for tools/datasets.py: a hand edit, a stale build and a changed raw capture are caught, honest work is not.

  python tools/tests/test_datasets.py

Everything runs in a made-up copy with its own git history. No network.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import datasets  # noqa: E402

OLD, NEW = "a" * 12, "b" * 12


class MadeUpCopy(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.write("research/raw/2027-01-01_mods.jsonl", '{"value": 30}\n')
        self.write("research/raw/2027-01-01_notes.txt", "30% more\n")
        self.write("research/raw/2027-01-01_mods.md", "A note\n")
        self.write("vendor/pob-poe2.lock", json.dumps({"commit": OLD + "c" * 28}))
        self.write("data/item-mods/README.md", "Hand-written text.\n")
        self.write("data/item-mods/mods.jsonl", '{"value": 30}\n')
        for name, path in {"ROOT": "", "DATA": "data", "RAW": "research/raw", "VENDOR": "vendor"}.items():
            patch = mock.patch.object(datasets, name, self.root / path)
            patch.start()
            self.addCleanup(patch.stop)
        datasets.stamp("item-mods", [self.root / "research/raw/2027-01-01_mods.jsonl", f"pob-poe2@{OLD}"])
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "commit", "-qm", "made up")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def write(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "commit", "-qm", "edit")

    def move_pin(self) -> None:
        self.write("vendor/pob-poe2.lock", json.dumps({"commit": NEW + "c" * 28}))

    def test_an_unchanged_copy_passes(self):
        self.assertEqual(datasets.problems(), [])
        self.assertEqual(datasets.raw_changes(), ([], []))

    def test_an_edited_value_fails_and_names_the_way_back(self):
        self.write("data/item-mods/mods.jsonl", '{"value": 31}\n')
        [problem] = datasets.problems()
        for way in ("git checkout origin/main -- data/item-mods", "python tools/item_catalogue_build.py", "datasets.py stamp data/item-mods"):
            self.assertIn(way, problem)
        datasets.stamp("item-mods")  # a deliberate hand fix
        self.assertEqual(datasets.problems(), [])

    def test_added_and_removed_files_fail(self):
        self.write("data/item-mods/extra.md", "x")
        self.assertEqual(len(datasets.problems()), 1)
        (self.root / "data/item-mods/extra.md").unlink()
        self.assertEqual(datasets.problems(), [])

    def test_windows_line_ends_and_readme_edits_pass(self):
        (self.root / "data/item-mods/mods.jsonl").write_bytes(b'{"value": 30}\r\n')
        readme = self.root / "data/item-mods/README.md"
        readme.write_text(readme.read_text(encoding="utf-8") + "More text.\n", encoding="utf-8")
        self.assertEqual(datasets.problems(), [])

    def test_a_moved_pin_needs_a_rebuild_or_a_reason(self):
        self.move_pin()
        [problem] = datasets.problems()
        self.assertIn(f"built from pob-poe2@{OLD}, but the pin is now {NEW}", problem)
        self.assertIn('"keeps_older": {', problem)
        stamp = self.root / "data/item-mods/_source.json"
        stamp.write_text(json.dumps(datasets.read(stamp.parent) | {"keeps_older": {f"pob-poe2@{OLD}": "made-up reason"}}), encoding="utf-8")
        self.assertEqual(datasets.problems(), [])
        datasets.stamp("item-mods")
        self.assertIn("made-up reason", stamp.read_text(encoding="utf-8"))
        datasets.stamp("item-mods", [f"pob-poe2@{NEW}"])  # rebuilt, so the reason goes
        self.assertNotIn("keeps_older", stamp.read_text(encoding="utf-8"))
        self.assertEqual(datasets.problems(), [])

    def test_a_table_kept_out_of_git_is_renewed_by_setup(self):
        self.write(".gitignore", "data/item-mods/*\n")
        self.git("rm", "-rq", "--cached", "data/item-mods")
        self.assertEqual(datasets.old_tables(), [])
        self.move_pin()
        self.assertEqual(datasets.old_tables(), ["item-mods"])
        with mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.root / "private")}):
            self.assertIn("setup_toolkit.py --rebuild,", datasets.problems()[0])
            self.write("private/tables.tar.gz", "")
            self.assertIn("setup_toolkit.py,", datasets.problems()[0])

    def test_a_table_built_by_older_code_is_built_again(self):
        self.write(".gitignore", "data/item-mods/*\n")
        self.git("rm", "-rq", "--cached", "data/item-mods")
        self.write("tools/build.py", "rows = 1\n")
        pin = f"pob-poe2@{datasets.pins()['pob-poe2']}"
        datasets.stamp("item-mods", [pin])
        with mock.patch.dict(datasets.BUILT_BY, {"item-mods": ("build.py",)}):
            self.assertEqual(datasets.old_tables(), ["item-mods"])   # its stamp is from before the code was written down
            datasets.stamp("item-mods", [pin])
            self.assertEqual(datasets.old_tables(), [])
            datasets.stamp("item-mods")   # a hand fix doesn't make it newer or older
            self.assertEqual(datasets.old_tables(), [])
            self.write("tools/build.py", "rows = 2\n")
            self.assertEqual(datasets.old_tables(), ["item-mods"])

    def test_a_missing_dataset_passes_and_an_unstamped_one_does_not(self):
        (self.root / "data/item-mods/mods.jsonl").unlink()
        self.assertEqual(datasets.problems(), [])
        (self.root / "data/item-mods/_source.json").unlink()  # tables and stamp both left out of Git
        self.assertEqual(datasets.problems(), [])
        self.write("data/uniques/uniques.jsonl", "{}\n")
        [problem] = datasets.problems()
        self.assertIn("data/uniques: no _source.json says what it was built from", problem)

    def test_a_source_that_is_gone_fails(self):
        (self.root / "research/raw/2027-01-01_mods.jsonl").unlink()
        self.assertIn("which is not in research/raw/", " ".join(datasets.problems()))

    def test_a_merged_capture_cannot_change_but_a_new_one_can_land(self):
        self.write("research/raw/2027-01-02_mods.jsonl", '{"value": 31}\n')
        self.commit()
        self.assertEqual(datasets.raw_changes(), ([], []))
        self.write("research/raw/2027-01-01_notes.txt", "31% more\n")
        (self.root / "research/raw/2027-01-01_mods.jsonl").unlink()
        for commit_it in (True, False):  # caught before the commit and after it
            bad, warnings = datasets.raw_changes()
            self.assertEqual((len(bad), warnings), (2, []))
            self.assertIn("2027-01-01_notes.txt: a merged raw capture was changed", " ".join(bad))
            self.assertIn("git checkout ", bad[0])
            if commit_it:
                self.commit()

    def test_a_raw_note_only_warns(self):
        self.write("research/raw/2027-01-01_mods.md", "A better note\n")
        bad, warnings = datasets.raw_changes()
        self.assertEqual((bad, len(warnings)), ([], 1))

    def test_a_first_run_build_names_only_the_pin(self):
        """tools/setup_toolkit.py builds from temporary files read out of the pinned checkout."""
        with tempfile.TemporaryDirectory() as folder:
            datasets.stamp("item-mods", [Path(folder) / "items.jsonl", f"pob-poe2@{OLD}"])
        self.assertEqual(datasets.read(self.root / "data/item-mods")["built_from"], [f"pob-poe2@{OLD}"])
        self.assertEqual(datasets.problems(), [])

    def test_stamping_again_changes_nothing(self):
        before = (self.root / "data/item-mods/_source.json").read_text(encoding="utf-8")
        datasets.stamp("item-mods")
        self.assertEqual((self.root / "data/item-mods/_source.json").read_text(encoding="utf-8"), before)
        self.assertEqual((self.root / "data/item-mods/README.md").read_text(encoding="utf-8"), "Hand-written text.\n")


class NewPatch(unittest.TestCase):
    def test_the_refresh_list_names_every_dataset_and_only_real_files(self):
        root = Path(datasets.__file__).resolve().parent.parent
        text = (root / "governance" / "new-patch.md").read_text(encoding="utf-8")
        folders = re.findall(r"^\| D-[^|]*\| \[([^\]]+)/\]", (root / "data" / "INDEX.md").read_text(encoding="utf-8"), re.M)
        self.assertGreater(len(folders), 10)
        self.assertEqual([f for f in folders if f not in text], [])
        named = {n for n in re.findall(r"(?:tools|data|vendor|governance|projects|research)/[\w./-]+\.(?:py|md|lock|json)", text)}
        self.assertEqual(sorted(n for n in named if not (root / n).exists() and not n.startswith("data/")), [])


if __name__ == "__main__":
    unittest.main()
