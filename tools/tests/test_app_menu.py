#!/usr/bin/env python3
"""app_menu.py in an empty private folder: the file the app reads, made from rows.

    python tools/tests/test_app_menu.py

Stdlib only, no network. Nothing is written to the real private folder.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app_menu as am  # noqa: E402
import records  # noqa: E402

MENU = {"about": "x", "hidden": {"crafts": "being rebuilt", "b": "old"}, "stand_ins": {"builds": {"title": "Builds", "link": "https://example.org/b"}},
        "groups": [{"id": "game", "name": "Game"}, {"id": "archive", "name": "Old", "old": True}],
        "pages": [{"id": i, "group": "game", "kind": "live", "icon": "map", "title": i.upper(), "blurb": "Words.", "link": f"https://example.org/{i}", "updated": "2026-01-01"} for i in "ab"]}


class Menu(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        p = mock.patch.object(am.paths, "data_dir", lambda: self.dir)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(records.forget)
        (self.dir / "app").mkdir()
        am.file().write_text(json.dumps(MENU), encoding="utf-8")
        self.run_it("take")

    def run_it(self, *args):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["app_menu.py", *args]), contextlib.redirect_stdout(out):
            am.main()
        return out.getvalue()

    def now(self):
        return json.loads(am.file().read_text(encoding="utf-8"))

    def save(self, *flags, **page):
        f = self.dir / "one.json"
        f.write_text(json.dumps({**MENU["pages"][0], **page}), encoding="utf-8")
        return self.run_it("save", str(f), *flags)

    def test_a_taken_menu_comes_back_the_same(self):
        self.assertEqual({k: v for k, v in self.now().items() if k != "about"}, {k: v for k, v in MENU.items() if k != "about"})
        self.assertIn("0 new rows", self.run_it("take"))

    def test_add_order_set_and_drop(self):
        self.save("--after", "a", id="c")
        self.assertEqual([p["id"] for p in self.now()["pages"]], ["a", "c", "b"])
        self.run_it("set", "c", "group", "archive")
        self.run_it("drop", "a", "--why", "read")
        self.assertEqual([(p["id"], p["group"]) for p in self.now()["pages"]], [("c", "archive"), ("b", "game")])
        con = records.connect("app-menu")
        self.assertEqual(con.execute("select why_dropped from app_menu where id = 'a' and dropped_at is not null").fetchall(), [("read",)])

    def test_hide_and_unhide(self):
        self.run_it("unhide", "crafts")
        self.run_it("hide", "a", "--why", "later")
        self.assertEqual(self.now()["hidden"], {"a": "later", "b": "old"})

    def test_a_wrong_page_is_refused_with_every_fault(self):
        with self.assertRaises(SystemExit) as e:
            self.save(id="Not An Id", group="none", updated="today", extra=1)
        for word in ("id:", "group:", "updated:", "'extra'"):
            self.assertIn(word, str(e.exception))
        self.assertEqual(len(self.now()["pages"]), 2)

    def test_a_change_by_hand_is_never_written_over(self):
        m = self.now()
        m["pages"][0]["title"] = "By hand"
        am.file().write_text(json.dumps(m), encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.run_it("hide", "a", "--why", "x")
        self.assertEqual(self.now()["pages"][0]["title"], "By hand")
        self.run_it("take")
        self.run_it("hide", "a", "--why", "x")
        self.assertEqual(self.now()["pages"][0]["title"], "By hand")


if __name__ == "__main__":
    unittest.main()
