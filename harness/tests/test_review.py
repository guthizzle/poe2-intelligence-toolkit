#!/usr/bin/env python3
"""Faults an independent review found on 2026-12-23, kept fixed. Real files, no network.
Run: python harness/tests/test_review.py"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import registry  # noqa: E402
from own_data import needs  # noqa: E402

BUILD = """<PathOfBuilding2><Build level="62" className="Ranger" ascendClassName="Deadeye" mainSocketGroup="1">
<PlayerStat stat="FullDPS" value="9628201.94"/><PlayerStat stat="Life" value="1701"/></Build>
<Skills activeSkillSet="1"><SkillSet id="1" title="Acts 5-6 (lvl 62)"/><SkillSet id="2" title="High (lvl 96)"/></Skills>
<Items activeItemSet="1"><ItemSet id="1" title="Acts 5-6 (lvl 62)"/><ItemSet id="2" title="High (lvl 96)"/></Items>
<Tree activeSpec="1"><Spec title="Acts 5-6 (lvl 62)" treeVersion="1_0"/><Spec title="High (lvl 96)" treeVersion="1_0"/></Tree></PathOfBuilding2>"""


def ask(tool, **args):
    return registry.run(tool, args, log=False)


def texts(out, code):
    return " ".join(w["text"] for w in out["warnings"] if w["code"] == code)


class Review(unittest.TestCase):
    @needs("records")
    def test_saved_build_numbers_are_not_vouched_for(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "builds/Ranger/Frenzy Spiral Deadeye"
            folder.mkdir(parents=True)
            (folder / "Frenzy Spiral - dev.xml").write_text(BUILD, encoding="utf-8")
            with mock.patch.dict(os.environ, POE2_PROJECT_FILES=tmp):
                out = ask("get_build", name="Frenzy Spiral", numbers_from="saved")
        self.assertIsNone(out["data"]["numbers"]["for_this_loadout"])
        self.assertIn("nothing here can check it", texts(out, "partial_data"))
        self.assertIn("PV-0018", out["data"]["ledger"]["pob_corrections"])
        self.assertIn("PV-0018 puts 9,628,201 at 4,813,464", texts(out, "pob_not_game"))

    @needs("prices")
    def test_tablet_price_says_which_version(self):
        self.assertIn("versions", texts(ask("get_item", name="Irradiated Tablet"), "partial_data"))

    @needs("keywords")
    def test_glossary_never_gives_another_term(self):
        for topic in ("crit", "pin", "electrocute", "critical hit chance"):
            game = (ask("get_mechanics", topic=topic)["data"] or {}).get("game_text")
            self.assertTrue(game is None or game["ref"] == "keyword/" + topic.replace(" ", "-"), (topic, game))
        self.assertEqual(ask("get_mechanics", topic="detonator")["data"]["game_text"]["ref"], "keyword/detonator-skills")

    def test_initials_do_not_match_plain_words(self):
        ids = {r["id"] for r in ask("get_mechanics", topic="attack speed")["data"]["pob_corrections"]}
        self.assertFalse(ids & {"PV-0005", "PV-0020", "PV-0023", "PV-0031"})

    def test_search_says_when_a_page_has_more(self):
        out, seen = ask("search_knowledge", query="poison", kinds=["library"], limit=20), 0
        while out["more"] and out["more"]["next"]["tool"] == "search_knowledge" and seen < 10:
            out, seen = ask("search_knowledge", **out["more"]["next"]["args"]), seen + 1
        self.assertEqual(out["more"]["next"]["tool"], "read_source")

    def test_a_word_in_a_test_answer_is_not_a_confidence(self):
        self.assertEqual(ask("get_test_results", query="T-0029")["trust"]["confidence"], "unknown")

    def test_refs_of_data_files_name_the_right_tool(self):
        for ref, tool in (("D-prices/2026-12-22T1440", "get_market_history"), ("build:Toad", "get_build"), ("ledgers/verdicts", "get_verdicts")):
            out = ask("read_source", ref=ref)
            self.assertEqual((out["status"], out["error"]["choices"]), ("invalid", [tool]))

    @needs("prices", "records")
    def test_smaller_ones(self):
        self.assertEqual(ask("filter_uniques", slot="ring", offset=900)["status"], "invalid")
        self.assertEqual(ask("search_knowledge", query="PV-0018")["data"]["use_instead"]["args"], {"ref": "PV-0018"})
        self.assertEqual(ask("search_knowledge", query="price of mageblood")["data"]["use_instead"]["tool"], "get_market_history")
        self.assertIn("Mageblood", ask("get_market_history", item="Mageblod")["error"]["choices"])
        self.assertGreater(len(ask("get_market_history", item="Uncut Skill Gem")["error"]["choices"]), 8)


if __name__ == "__main__":
    unittest.main()
