#!/usr/bin/env python3
"""Trade links leave out corrupted items unless the search is for one (trade_link.py), and a message with an open link is refused (message_check.py)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import message_check  # noqa: E402
import trade_link as tl  # noqa: E402


@unittest.skipUnless((tl.DATA / "items.tsv").exists(), "the trade site's lists aren't in this copy")
class Corrupted(unittest.TestCase):
    def filter_of(self, *args: str) -> str:
        search, _ = tl.build(tl.parser().parse_args([*args, "--league", tl.default_league()]))
        before = json.dumps(search)
        made = json.loads(unquote(tl.link(search, tl.default_league()).partition("?q=")[2]))
        self.assertEqual(json.dumps(search), before, "the caller's own search stays as it was")
        return made["query"]["filters"]["misc_filters"]["filters"]["corrupted"]["option"]

    def test_every_kind_of_item_is_asked_for_uncorrupted(self):
        for args in (["Siege Crossbow"], ["Heart of the Well", "--any-roll"], ["Emerald"], ["Megalomaniac", "--mod", "Allocates Barbaric Strength"], ["--category", "ring", "--rarity", "rare"],
                     ["Siege Crossbow", "--filter", "ilvl=80:"], ["--category", "amulet", "--mod", "enchant: Allocates Barbaric Strength"]):
            with self.subTest(args):
                self.assertEqual(self.filter_of(*args), "false")

    def test_a_search_for_a_corrupted_one_says_so(self):
        for args in (["Siege Crossbow", "--filter", "corrupted=yes"], ["--category", "jewel", "--mod", "enchant: +10% to Cold Resistance"], ["Glimpse of Chaos", "--any-roll"]):
            with self.subTest(args):
                self.assertEqual(self.filter_of(*args), "true")
        self.assertTrue(tl.wants_corrupted({"filters": {"misc_filters": {"filters": {"gem_level": {"min": 21}}}}}))
        self.assertFalse(tl.wants_corrupted({"filters": {"misc_filters": {"filters": {"gem_level": {"min": 20}}}}}))

    def test_a_message_with_an_open_link_is_refused_also_in_what_comes_with_it(self):
        search = {"query": {"status": {"option": "securable"}, "type": "Emerald"}}
        bare = tl.SITE + "Standard?q=" + quote(json.dumps(search), safe="")
        names = lambda text, *shown: [n for n, _ in message_check.judge(text, "price", [str(f) for f in shown])]  # noqa: E731
        self.assertIn("corrupted-link", names(f"Buy [this Emerald]({bare}) first."))
        self.assertEqual(tl.unset(f"| a | {bare} |"), ["Emerald"])
        good = tl.link(search, "Standard")
        self.assertNotIn("corrupted-link", names(f"Buy [this Emerald]({good}) first. Or {tl.SITE}Standard/aBcD12"))
        with tempfile.TemporaryDirectory() as d:
            (f := Path(d) / "list.md").write_text(f"[x]({bare})", encoding="utf-8")
            self.assertIn("corrupted-link", names("The list is beside it.", f))


if __name__ == "__main__":
    unittest.main()
