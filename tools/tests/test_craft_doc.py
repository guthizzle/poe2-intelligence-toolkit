#!/usr/bin/env python3
"""Tests for craft_doc.py: no purchase without a link, no material without a price, and the links in the document are the list's own.

  python tools/tests/test_craft_doc.py        needs data/trade; made-up prices, no network
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_doc  # noqa: E402

SOLD = {"Greater Exalted Orb": 0.02, "Exalted Orb": 0.001, "Sanguine Iron": 0.85, "Omen of Whittling": 1.4}


class CraftDoc(unittest.TestCase):
    def setUp(self):
        self.craft = copy.deepcopy(craft_doc.TEMPLATE)

    def wrong(self) -> str:
        return "\n".join(craft_doc.check_craft(self.craft, SOLD))

    def test_the_template_is_fine(self):
        self.assertEqual(self.wrong(), "")

    def test_a_purchase_needs_a_search_and_a_price(self):
        del self.craft["buy"][0]["search"], self.craft["buy"][0]["most"]
        self.assertIn('has no "search"', self.wrong())
        self.assertIn('has no "most"', self.wrong())

    def test_a_fractured_start_names_the_locked_mod_and_how_many(self):
        search = {"item": "Dreaming Quarterstaff", "mod": ["+4 to Level of all Melee Skills"], "filter": ["fractured_item=yes"]}
        with self.assertRaises(craft_doc.Wrong):
            craft_doc.make_link(search)
        search = {"item": "Dreaming Quarterstaff", "mod": ["fractured: +4 to Level of all Melee Skills"]}
        with self.assertRaises(craft_doc.Wrong):
            craft_doc.make_link(search)
        search["mod"].append("# Fractured Modifiers :: 1:1")
        asks = json.loads(unquote(craft_doc.make_link(search).split("?q=")[1]))["query"]["stats"][0]["filters"]
        self.assertEqual(asks, [{"id": "fractured.stat_9187492", "value": {"min": 4}},
                                {"id": "pseudo.pseudo_number_of_fractured_mods", "value": {"min": 1, "max": 1}}])
        self.assertEqual(craft_doc.describe(search), "fractured +4 to Level of all Melee Skills; Fractured Modifiers (exactly 1)")

    def test_buying_in_a_step_needs_a_link_or_a_row(self):
        self.craft["steps"] = ["Buy a white staff."]
        self.assertIn("without a link", self.wrong())
        self.craft["steps"] = ["Buy {link:base|a staff}. Don’t buy quality. Buy another Sanguine Iron."]
        self.assertEqual(self.wrong(), "")

    def test_a_material_must_trade_on_the_exchange(self):
        self.craft["materials"].append({"name": "Headhunter", "count": 1})
        self.assertIn("Headhunter", self.wrong())

    def test_a_step_may_not_use_what_is_not_listed(self):
        self.craft["steps"] = ["Switch on two Omens of Whittling, then use Greater Exalted Orbs."]
        self.assertIn("uses Omen of Whittling", self.wrong())
        self.assertNotIn("uses Exalted Orb", self.wrong())
        self.craft["mentions"] = ["Omen of Whittling"]
        self.assertEqual(self.wrong(), "")

    def test_a_way_out_stands_somewhere_and_says_how_sure_its_worth_is(self):
        self.craft["outs"] = [{"at": 3, "when": "a", "do": "b"}, {"at": "sell", "when": "c", "do": "Use an Omen of Whittling.", "worth": "1 div"}, {"at": True, "when": "d"}]
        for said in ('"a": "at" is a step from 1 to 2', 'needs "sure"', "uses Omen of Whittling", '"d" has no "do"', '"d": "at" is'):
            self.assertIn(said, self.wrong())

    def test_a_craft_without_ways_out_is_refused(self):
        del self.craft["outs"][1:]
        self.assertIn("no way out for buy, sell", self.wrong())

    def test_no_hand_written_address_and_no_unknown_link(self):
        self.craft["sell"] = "See https://example.com and {link:nowhere|this}."
        self.assertIn("web address", self.wrong())
        self.assertIn("no search called 'nowhere'", self.wrong())

    def test_the_words_follow_the_search(self):
        said = craft_doc.describe({"mod": ["135% increased Physical Damage"], "any": ["+30% to Fire Resistance", "+30% to Cold Resistance"], "any_min": 1,
                                   "not": ["10% increased Attack Speed ::"], "filter": ["ilvl=65:74", "corrupted=no", "crafted=no"]})
        self.assertEqual(said, "135% increased Physical Damage; any 1 of: +30% to Fire Resistance, +30% to Cold Resistance; no Attack Speed; "
                               "item level 65 to 74; not corrupted or crafted")

    def test_the_most_to_pay_is_rounded_up(self):
        self.assertEqual([craft_doc.most(p) for p in (0.02, 0.85, 1.4)], ["0.023", "0.98", "1.7"])

    def test_the_document_holds_exactly_the_links_of_the_list(self):
        old = {"id": "gone", "name": "Gone", "status": "old", "why": "It lost money."}
        with tempfile.TemporaryDirectory() as d:
            listed = Path(d) / "steps.json"
            listed.write_text(json.dumps({"crafts": [self.craft, old]}), encoding="utf-8")
            plan = craft_doc.load(listed, SOLD)
            craft_doc.now_doc(plan, SOLD, "today").save(Path(d) / "now.docx")
            links = {r[3] for r in craft_doc.all_links(plan)}
            self.assertEqual(len(links), 2)
            self.assertEqual(craft_doc.links_in(Path(d) / "now.docx"), links)
            self.assertTrue(any("%22max%22%3A5%2C%22option%22%3A%22chaos%22" in u for u in links))   # the row's highest price is in the link

    def test_a_craft_to_make_says_when_it_was_priced(self):
        for bad in ("yesterday", "2026-12-26", "2999-01-01T00:00Z", None):
            self.craft["priced_at"] = bad
            self.assertIn('"priced_at" must be', self.wrong())

    def test_what_to_make_now_names_a_craft_that_can_be_made(self):
        plan = {"crafts": [self.craft], "next": [{"id": "short-name", "count": 2, "since": "2026-12-26T18:00Z"}]}
        self.assertEqual(craft_doc.check_next(plan), [])
        plan["next"] += [{"id": "nothing", "count": "two"}]
        self.assertEqual(len(craft_doc.check_next(plan)), 3)

    def test_the_page_gets_each_link_with_the_search_it_was_made_for(self):
        with tempfile.TemporaryDirectory() as d:
            listed = Path(d) / "steps.json"
            listed.write_text(json.dumps({"crafts": [self.craft]}), encoding="utf-8")
            page = craft_doc.page_data(craft_doc.load(listed, SOLD), SOLD, 0)
        row = self.craft["buy"][0]
        self.assertEqual(json.loads(page["links"]["short-name/base"]["for"]), [row["search"], row["most"]])
        self.assertEqual((page["kinds"], page["sold_at"]), ({"short-name": "Quarterstaves"}, "1970-01-01T00:00Z"))
        self.assertEqual(set(page["sold"]), {"Greater Exalted Orb", "Sanguine Iron", "Exalted Orb"})  # the last for prices the page turns into divines

    def test_an_impossible_modifier_makes_no_document(self):
        self.craft["buy"][0]["search"]["mod"] = ["135% increased Nonsense"]
        with tempfile.TemporaryDirectory() as d:
            listed = Path(d) / "steps.json"
            listed.write_text(json.dumps({"crafts": [self.craft]}), encoding="utf-8")
            with self.assertRaisesRegex(craft_doc.Wrong, "no trade mod reads"):
                craft_doc.load(listed, SOLD)


if __name__ == "__main__":
    unittest.main()
