#!/usr/bin/env python3
"""Tests of patch_effects.py: replays patch 1.0.0c and checks what it names against what is known to be in the library and the builds.

  python tools/tests/test_patch_effects.py
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import patch_effects as pe  # noqa: E402
from own_data import needs  # noqa: E402

NOTES = ROOT / "research/raw/2026-12-21_official-1.0.0c-notes.txt"
BUILD = """<PathOfBuilding2><Build/><Items><Item id="1">Rarity: RARE
Doom Choker
Jade Amulet
Opening Blows Leech 27.5% of Physical Attack Damage as Life</Item></Items>
<Skills><SkillSet id="1"><Skill><Gem nameSpec="Orb of Storms"/></Skill></SkillSet></Skills><Tree><Spec nodes=""/></Tree></PathOfBuilding2>"""


@needs("captures")
class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "archive").mkdir()
            for f in ("leech.xml", "archive/old.xml"):
                (Path(t) / f).write_text(BUILD, encoding="utf-8")
            cls.saved = pe.builds(Path(t))
        cls.found = {c["line"]: c for c in pe.affected(NOTES.read_text(encoding="utf-8"), cls.saved)}

    def of(self, start):
        return next(c for c in self.found.values() if c["text"].startswith(start))

    def test_the_leech_modifier_is_found_by_its_words(self):
        c = self.of("The Blood Marked Modifier")
        self.assertEqual([m["text"] for m in c["modifiers"]], ["Opening Blows Leech 30% of Physical Attack Damage as Life"])
        self.assertEqual(list(c["builds"]), ["yours: leech.xml"])   # any roll counts, the archive does not

    def test_pages_that_explain_a_changed_thing(self):
        self.assertIn("mechanics/chance-to-poison", self.of("The Atsak's Sight")["pages"])
        self.assertIn("mechanics/charges-remnants", self.of("Infusion Remnants")["pages"])
        self.assertIn("items/unique-sources", self.of("Quality on the Perfect Draw")["pages"])
        self.assertFalse(any(p.startswith("patches/") for c in self.found.values() for p in c["pages"]))

    def test_builds_and_results(self):
        c = self.of("Infusion Remnants")
        self.assertEqual({"examples: spark-sorceress.xml", "yours: leech.xml"}, set(c["builds"]))
        self.assertIn("test T0035", self.of("Fixed a bug where Volcano")["kept"])

    def test_plural_gem_and_everyday_words(self):
        self.assertIn("Explosive Shot", self.of("Quality on Explosive Shots")["names"])
        self.assertNotIn("Barrage", self.of("Reduced the target tracking")["names"])
        self.assertNotIn("Life", self.of("The Igniferis")["names"])

    def test_lines_about_looks(self):
        self.assertTrue(self.of("Fixed a bug that could cause game performance")["looks_only"])
        self.assertFalse(self.of("The Igniferis")["looks_only"])


class Missing(unittest.TestCase):
    def test_a_table_this_copy_lacks_has_no_rows(self):
        self.assertEqual(pe.rows(ROOT / "data" / "not-here.jsonl"), [])
        self.assertIn("Explosive Shot", pe.known())  # and the names from the other tables still come

    def test_it_says_which_table_is_missing_and_how_to_fetch_it(self):
        with tempfile.TemporaryDirectory() as t:
            notes = Path(t) / "notes.txt"
            notes.write_text("- Comet is changed", encoding="utf-8")
            said = io.StringIO()
            pe.known.cache_clear()
            pe.finder.cache_clear()
            self.addCleanup(pe.known.cache_clear)
            self.addCleanup(pe.finder.cache_clear)
            with mock.patch.object(pe, "ROOT", Path(t)), mock.patch.object(pe, "pages", dict), mock.patch.object(pe, "described", lambda text: []), \
                    mock.patch.object(sys, "argv", ["patch_effects.py", str(notes), "--builds", "none"]), contextlib.redirect_stdout(said):
                self.assertEqual(pe.main(), 0)
        self.assertIn("NOT COMPLETE", said.getvalue())
        self.assertRegex(said.getvalue(), r"tools/get\.py items uniques gems")


if __name__ == "__main__":
    unittest.main()
