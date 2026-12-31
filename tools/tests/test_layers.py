#!/usr/bin/env python3
"""A tool that opens a data file around the storage, or closes a new circle of imports, is refused.

    python tools/tests/test_layers.py
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import layers  # noqa: E402

READS_A_TABLE = 'import db\ndef names():\n    return db.rows(db.ROOT / "data/item-bases/bases.jsonl")\n'


class Layers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "tools").mkdir()
        for name, value in (("AROUND", set()), ("FINE", {}), ("CIRCLES", ())):
            patch = mock.patch.object(layers, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def put(self, **files: str) -> list[str]:
        for name, text in files.items():
            (self.root / "tools" / f"{name}.py").write_text(text, encoding="utf-8")
        return [why for _, why in layers.problems(self.root)]

    def test_reading_through_the_storage_is_fine(self):
        self.assertEqual(self.put(shop=READS_A_TABLE, db="def rows(p):\n    return open('data/x').read()\n"), [])

    def test_a_new_read_around_the_storage_is_refused(self):
        for code in ('def names():\n    return (ROOT / "data/item-bases/names.md").read_text()\n',
                     'PAGES = ROOT / "data"\nNAMES = PAGES / "names.md"\nclass A:\n    def names(self):\n        return NAMES.read_text()\n',
                     'import paths\ndef names():\n    with open(paths.private("sales", "x.jsonl")) as f:\n        return f.read()\n',
                     'import paths\ndef folder():\n    return paths.private("sales")\ndef names():\n    return (folder() / "x.json").read_text()\n',
                     'import paths\nDAY = paths.raw("day.jsonl")\ndef names():\n    return DAY.read_text()\n'):
            why = self.put(shop=code)
            self.assertEqual(len(why), 1, code)
            self.assertIn("names() opens a data file itself", why[0])

    def test_writing_a_file_is_no_read(self):
        self.assertEqual(self.put(shop='import paths\ndef add(row):\n    with paths.private("x.jsonl").open("a") as f:\n        f.write(row)\n'), [])

    def test_the_list_only_shrinks(self):
        with mock.patch.object(layers, "AROUND", {"tools/shop.py:names"}):
            self.assertEqual(self.put(shop='def names():\n    return open("data/x")\n'), [])
            self.assertIn("take it off the list", self.put(shop=READS_A_TABLE)[0])

    def test_a_circle_of_imports_is_refused_also_inside_a_function(self):
        why = self.put(a="import b\n", b="def late():\n    import c\n", c="import a\n")
        self.assertIn("circles of [3]", why[0])
        with mock.patch.object(layers, "CIRCLES", (3,)):
            self.assertEqual(self.put(), [])
            self.assertIn("shrank to []", self.put(c="")[0])


if __name__ == "__main__":
    unittest.main()
