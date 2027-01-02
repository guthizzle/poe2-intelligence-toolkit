#!/usr/bin/env python3
"""A trade link leaves corrupted and sanctified copies out only when the item is changed after buying, and asks for each line where the site keeps it
(trade_link.py); a message whose link can't find what it is for is refused (message_check.py)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import message_check  # noqa: E402
import trade_link as tl  # noqa: E402

KEPT = {"own": "explicit", "fractured": "explicit", "desecrated": "explicit", "crafted": "explicit"}   # the site finds the last three among the explicit ones too


def made(*args: str) -> dict:
    search, _ = tl.build(tl.parser().parse_args([*args, "--league", tl.default_league()]))
    return json.loads(unquote(tl.link(search, tl.default_league()).partition("?q=")[2]))["query"]


def address(*args: str) -> str:
    return tl.link(tl.build(tl.parser().parse_args([*args, "--league", tl.default_league()]))[0], tl.default_league())


def ids(query: dict) -> list[str]:
    return [s["id"] for g in query["stats"] for s in g["filters"]]


@unittest.skipUnless((tl.DATA / "items.tsv").exists(), "the trade site's lists aren't in this copy")
class Spoiled(unittest.TestCase):
    def test_both_boxes_stay_open_unless_the_item_is_changed(self):
        for args in (["Siege Crossbow"], ["Heart of the Well", "--any-roll"], ["Emerald"], ["--category", "jewel", "--mod", "enchant: +10% to Cold Resistance"]):
            with self.subTest(args):
                self.assertEqual(tl.misc(made(*args)), {})
        for args in (["Siege Crossbow"], ["--category", "amulet", "--mod", "enchant: Allocates Barbaric Strength"], ["Glimpse of Chaos", "--any-roll"]):
            with self.subTest(args):
                self.assertTrue(tl.unspoiled(made(*args, "--change")))
        self.assertEqual(set(tl.misc(made("Siege Crossbow", "--change", "--filter", "mirrored=no"))), {"corrupted", "sanctified", "mirrored"})

    def test_what_only_comes_corrupted_cannot_be_changed(self):
        with mock.patch.object(tl, "always_corrupted", lambda: frozenset({"Megalomaniac"})):
            for args in (["Megalomaniac", "--any-roll"], ["--category", "jewel", "--mod", "enchant: +10% to Cold Resistance"], ["Comet", "--filter", "gem_level=21:"]):
                with self.subTest(args), self.assertRaises(tl.NotFound):
                    made(*args, "--change")

    def test_a_message_with_a_link_that_misses_is_refused_also_in_what_comes_with_it(self):
        names = lambda text, *shown: [n for n, _ in message_check.judge(text, "price", [str(f) for f in shown])]  # noqa: E731
        open_, closed = address("Siege Crossbow"), address("Siege Crossbow", "--change")
        self.assertNotIn("wrong-link", names(f"Buy [this]({open_}) first. Or {tl.SITE}Standard/aBcD12\nThen anoint it."))
        self.assertIn("wrong-link", names(f"Buy [this]({open_}), then craft on it."))
        self.assertNotIn("wrong-link", names(f"Buy [this]({closed}), then craft on it."))
        as_modifier = address("Megalomaniac", "--mod", "Allocates Barbaric Strength").replace("enchant.stat", "explicit.stat")
        self.assertIn("wrong-link", names(f"[x]({as_modifier})"))
        with mock.patch.object(tl, "always_corrupted", lambda: frozenset({"Megalomaniac"})):
            self.assertIn("wrong-link", names(f"[x]({address('Megalomaniac', '--any-roll', '--filter', 'corrupted=no')})"))
        with tempfile.TemporaryDirectory() as d:
            (f := Path(d) / "list.md").write_text(f"[x]({as_modifier})", encoding="utf-8")
            self.assertIn("wrong-link", names("The list is beside it.", f))


@unittest.skipUnless((tl.DATA / "items.tsv").exists(), "the trade site's lists aren't in this copy")
class Link(unittest.TestCase):
    def test_every_group_of_filters_is_said_to_be_on(self):
        search = {"query": {"type": "Oak Stick", "filters": {"misc_filters": {"filters": {"corrupted": {"option": "false"}}}}}, "sort": {"price": "asc"}}
        sent = json.loads(unquote(tl.link(search, "Standard").split("?q=", 1)[1]))
        self.assertEqual(sent["query"]["filters"]["misc_filters"], {"disabled": False, "filters": {"corrupted": {"option": "false"}}})
        self.assertNotIn("disabled", search["query"]["filters"]["misc_filters"], "what was given stays as it was")
        self.assertEqual(tl.switched_on({"query": {"type": "Oak Stick"}}), {"query": {"type": "Oak Stick"}})


class Kept(unittest.TestCase):
    def test_a_line_is_asked_for_where_the_item_has_it(self):
        for args, kind in ((["Megalomaniac", "--mod", "Allocates Barbaric Strength"], "enchant"), (["Astramentis", "--mod", "+6 to all Attributes"], "explicit"),
                           (["Fireflower", "--mod", "+12 to Spirit"], "implicit"), (["Siege Crossbow", "--mod", "rune: 20% increased Attack Speed"], "rune")):
            with self.subTest(args):
                self.assertEqual({i.partition(".")[0] for i in ids(made(*args))}, {kind})

    def test_every_line_of_a_unique_or_jewel_seen_on_sale_is_found_where_it_was(self):
        """Holds the rules to the saved listings: a unique's own modifiers and implicits and every allocated passive. A copy without saved listings has
        nothing to hold them to, and the test above keeps one of each kind."""
        import records
        stats = [r for r in tl.read_tsv("stats.tsv") if r["kinds"] not in ("sanctum", "skill")]
        rows = records.connect("listings").execute("""select distinct s.unique_name, m.kind, m.text from listing_seen s join listing_mod m using (save, line)
            where s.unique_name is not null and (m.kind in ('own', 'implicit') or m.text like 'Allocates %')""").fetchall()
        wrong, seen = set(), set()
        for name, kind, text in rows:
            if (name, kind, tl.shape(text)) in seen:
                continue
            seen.add((name, kind, tl.shape(text)))
            have = {k: {tl.shape(x).lower() for u in tl.unique(name) for x in u[k]} for k in ("explicit", "implicit")}
            if kind == "implicit" and tl.shape(text).lower() not in have["implicit"] - have["explicit"]:
                continue
            try:
                found, _, _ = tl.find_stat(text, stats, tl.find_item(name, tl.item_list())[1], name)
            except tl.NotFound:
                continue
            if KEPT.get(kind, kind) not in {i.partition(".")[0] for i in found}:
                wrong.add((name, kind, tl.shape(text)))
        self.assertEqual(wrong, set())


if __name__ == "__main__":
    unittest.main()
