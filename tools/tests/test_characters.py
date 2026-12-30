#!/usr/bin/env python3
"""The player's own characters, with made-up ones in an empty private folder.

    python tools/tests/test_characters.py

Stdlib only, no network. Nothing is written to the real private folder.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import zlib
from datetime import timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import characters as ch  # noqa: E402
import records  # noqa: E402
import share_code  # noqa: E402

WORN = '<Item id="1">\nRarity: RARE\nDoom Song\nIron Ring\n</Item>'
LINK = "https://poe.ninja/poe2/profile/Someone-1234"


def xml(level=43, items="", slots="") -> str:
    return (f'<PathOfBuilding2><Build level="{level}" className="Ranger" ascendClassName="Pathfinder"/><Items activeItemSet="1">{items}'
            f'<ItemSet id="1">{slots}</ItemSet></Items><Skills activeSkillSet="1"><SkillSet id="1"><Skill><Gem nameSpec="Wind Dancer" level="10"/>'
            '<Gem nameSpec="Maim" level="1"/></Skill></SkillSet></Skills><Tree activeSpec="1"><Spec nodes="1,2,3"/></Tree></PathOfBuilding2>')


def page(text: str, updated: str, name="madeup") -> str:
    """What character_page.js returns."""
    code = share_code.encode(text).rstrip("=")
    lines = [code[i:i + 80] for i in range(0, len(code), 80)]
    head = {"name": name, "level": 43, "class": "Pathfinder", "league": "Test League", "updated": updated, "sum": f"{zlib.adler32(code.encode()):x}"}
    return "\n".join([json.dumps(head), *(f"{n} {zlib.adler32(x.encode()):x} {x}" for n, x in enumerate(lines))])


def row(name, league="Test League", updated="2026-12-28T01:03:50.9860891Z", **more) -> dict:
    return {"name": name, "level": 43, "league": league, "leagueUrl": league.replace(" ", "").lower(), "updated": updated, "className": "Pathfinder", **more}


class Characters(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        patch = mock.patch.dict(os.environ, {"POE2_DATA_DIR": self.dir.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(records.forget)      # what is worn goes in the folder's database; Windows can't delete an open one
        self.file = Path(self.dir.name) / "answer.txt"

    def give(self, text: str) -> Path:
        self.file.write_text(text, encoding="utf-8")
        return self.file

    def web(self, rows=None, error=None):
        return mock.patch("urllib.request.urlopen", side_effect=error, return_value=io.BytesIO(json.dumps(rows).encode()))

    def test_page_answer_is_saved_and_shown(self):
        fresh = ch.now().isoformat()
        shown = ch.save("MadeUp", self.give(page(xml(items=WORN, slots='<Slot name="Ring 1" itemId="1"/>'), fresh)))
        self.assertIn("level 43 Pathfinder, Test League", shown)
        self.assertIn("Ring 1: Doom Song, Iron Ring (rare)", shown)
        self.assertIn("Wind Dancer 10 > Maim", shown)
        self.assertNotIn("WARNING", shown)
        self.assertNotIn("WEARS NOTHING", shown)

    def test_a_naked_character_says_so(self):
        self.assertIn("WEARS NOTHING", ch.save("madeup", self.give(page(xml(), ch.now().isoformat()))))

    def test_an_old_read_warns_and_says_what_to_do(self):
        shown = ch.save("madeup", self.give(page(xml(), (ch.now() - timedelta(days=3)).isoformat())))
        self.assertIn("WARNING", shown)
        self.assertIn("90 days of access", shown)

    def test_wrong_and_missing_lines_are_named(self):
        lines = page(xml(items=WORN), ch.now().isoformat()).splitlines()
        self.assertGreater(len(lines), 4)
        wrong = [*lines[:2], lines[2][:-1] + ("A" if lines[2][-1] != "A" else "B"), *lines[3:]]
        for text, says in ((wrong, "missing: 1"), (lines[:2] + lines[3:], "missing: 1"), (lines[:-1], "last lines are missing")):
            with self.subTest(says), self.assertRaisesRegex(ch.Problem, says):
                ch.save("madeup", self.give("\n".join(text)))
        self.assertFalse(ch.saved("madeup").exists())

    def test_share_code_and_build_file_work_without_poe_ninja(self):
        for text in (share_code.encode(xml()), xml()):
            self.assertIn("from Path of Building", ch.save("madeup", self.give(text)))

    def test_what_is_no_character_is_refused(self):
        for text in ("hello", "<html/>", "FAILED: no code", page(xml(), ch.now().isoformat(), name="other")):
            with self.subTest(text[:20]), self.assertRaises(ch.Problem):
                ch.save("madeup", self.give(text))
        with self.assertRaises(ch.Problem):
            ch.saved("../escape")

    def test_a_new_character_of_the_same_profile_belongs_to_the_same_account(self):
        fresh = ch.now().isoformat()
        with mock.patch.object(ch.accounts, "new", return_value="unknown"):
            ch.save("madeup", self.give(page(xml(), fresh)), "main")
            text = page(xml(), fresh).replace("madeup", "another")
            ch.save("another", self.give(text))
            self.assertEqual(ch.note("another")["account"], "main")
            ch.save("elsewhere", self.give(xml()))
            self.assertEqual(ch.note("elsewhere")["account"], "unknown", "a PoB file says nothing about the profile")

    def test_a_build_that_is_played_starts_from_the_character_as_it_is_today(self):
        self.assertFalse(ch.starting_point("Ranger, Pathfinder")[1])
        ch.save("madeup", self.give(page(xml(), ch.now().isoformat())), "main")
        says, known = ch.starting_point("Ranger, Pathfinder")
        self.assertTrue(known, says)
        self.assertIn("level 43 Pathfinder", says)
        self.assertFalse(ch.starting_point("Ranger, Deadeye")[1])
        ch.save("madeup", self.give(page(xml(), (ch.now() - timedelta(days=1)).isoformat())))
        self.assertIn("read it again", ch.starting_point("Ranger, Pathfinder")[0])

    def test_an_earlier_state_is_kept(self):
        ch.save("madeup", self.give(xml(43)))
        ch.save("madeup", self.give(xml(44)))
        self.assertIn('level="44"', ch.saved("madeup").read_text())
        self.assertEqual(1, len(list((ch.folder() / "earlier").iterdir())))

    def test_list_open_and_leagues(self):
        ch.set_account(LINK)
        rows = [row("madeup"), row("madeup", "Old League"), row("newone", updated=None, className="None")]
        rows[2].pop("className")
        with self.web(rows):
            text = ch.list_all()
        self.assertIn("Old League", text)
        self.assertRegex(text, r"newone +43 +class unknown +never read")
        with self.web(rows):
            self.assertIn(LINK + "/oldleague/character/madeup", ch.open_page("madeup", "old"))
        with self.web(rows), self.assertRaisesRegex(ch.Problem, "Refresh character"):
            ch.open_page("newone", None)
        with self.web(rows), self.assertRaisesRegex(ch.Problem, "no character called nobody"):
            ch.open_page("nobody", None)

    def test_refusals_name_the_reason_and_the_other_way(self):
        ch.set_account("Someone#1234")
        for code, says in ((403, "check"), (404, "no such public profile"), (429, "too many")):
            with self.subTest(code), self.web(error=urllib.error.HTTPError("u", code, "", None, None)), self.assertRaisesRegex(ch.Problem, says) as e:
                ch.list_all()
            self.assertIn("Path of Building", str(e.exception))
        with self.web([]), self.assertRaisesRegex(ch.Problem, "connected and public"):
            ch.list_all()

    def test_access_that_ends_is_announced(self):
        ch.set_account(LINK)
        self.assertEqual("", ch.access(ch.account()))
        for days, says in ((85, "ends about"), (91, "ended about")):
            own = {"account": "Someone-1234", "connected": (ch.now() - timedelta(days=days)).isoformat()}
            self.assertIn(says, ch.access(own))

    def test_no_account_and_no_link(self):
        with self.assertRaisesRegex(ch.Problem, "no account is set"):
            ch.account()
        with self.assertRaises(ch.Problem):
            ch.set_account("https://example.org/me")


if __name__ == "__main__":
    unittest.main()
