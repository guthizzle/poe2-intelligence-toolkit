#!/usr/bin/env python3
"""wombgifts.py, wombgift_tables.py and their agent tools, with made-up client tables, graph, exchange and listings.

    python tools/tests/test_wombgifts.py

Stdlib only, no network. Nothing is written to the real private folder or to data/.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import db  # noqa: E402
import exchange_feed  # noqa: E402
import listings  # noqa: E402
import wombgift_tables as t  # noqa: E402
import wombgifts as w  # noqa: E402


def ask(search, price, time="2026-12-27T10:00Z", id="a", **other):
    return {"search": search, "price": price, "time": time, "id": id, "state": "listed", "league": w.saved_prices.LEAGUE, **other}


class Prices(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.rows = []
        for target, name, value in ((w.paths, "private", lambda *x: Path(d.name).joinpath(*x)), (listings, "saved_rows", lambda: self.rows),
                                    (w.saved_prices, "own_ids", lambda: {"mine"}), (w, "page_data", dict)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def feed(self, **items):
        with mock.patch.object(exchange_feed, "recent", lambda hours, league: (1798387200, {k.replace("_", " "): (v, 9, hours) for k, v in items.items()})), \
                mock.patch.object(sys, "argv", ["wombgifts.py", "prices"]), contextlib.redirect_stdout(io.StringIO()):
            w.main()
        return w.saved("prices.json")

    def test_a_rare_costs_the_middle_of_the_newest_searchs_cheapest_asks(self):
        old = [ask("absent-amulet-any", "500 divine", "2026-12-20T10:00Z", f"o{i}") for i in range(3)]
        self.rows = old + [ask("absent-amulet-any", f"{n} divine", id=str(n)) for n in range(1, 13)] + [ask("absent-amulet-any", "1 chaos", id="mine")]
        d = self.feed(Chaos_Orb=.05)["gear"]["Absent Amulet"]
        self.assertEqual((d["div"], d["at"], d["from"]), (5.5, "2026-12-27T10:00Z", "asks"))

    def test_asks_in_other_currency_are_turned_into_div(self):
        self.rows = [ask("wombgift-lavish-65", "2 chaos"), ask("wombgift-lavish-65", "4 vaal", id="b"), ask("wombgift-lavish-65", "9 wisdom", id="c")]
        d = self.feed(Chaos_Orb=.05, Vaal_Orb=.05)
        self.assertEqual([(r["level"], r["div"]) for r in d["gifts"]["Currency"]], [(65, .15)])

    def test_no_search_means_no_price(self):
        d = self.feed(Chaos_Orb=.05)
        self.assertEqual((d["gear"], d["gifts"]["Rings"]), ({}, []))

    def test_a_feed_without_chaos_changes_nothing(self):
        before = self.feed(Chaos_Orb=.05)
        with self.assertRaises(SystemExit):
            self.feed(Vaal_Orb=1)
        self.assertEqual(w.saved("prices.json"), before)

    def test_every_rare_the_sums_name_has_a_search(self):
        engine = w.ENGINE.read_text(encoding="utf-8")
        for name in w.sold_as()["gear"]:
            self.assertTrue(name in engine or re.fullmatch(r"\+3 (spell|minion|melee|projectile) skills amulet", name) or name in t.BASES, name)


class Rates(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.csvs = Path(d.name)
        for name, text in {"BrequelPassiveSubTrees": "rownum,Id,MaxPoints\n0,Currency,15\n1,Other,3\n", "BrequelItemResourceValues": "FleshgraftLevel,Reward,GraftbloodStorage\n65,0,210\n65,1,9\n",
                           "BaseItemTypes": "Name,DropLevel\nChaos Orb,12\nGreater Chaos Orb,72\nChaos Orb,99\nScroll,1\n"}.items():
            (self.csvs / f"{name}.csv").write_text(text, encoding="utf-8")

    def test_each_number_says_what_it_rests_on(self):
        logs = [{"kind": "birth", "gift": "Lavish", "item": "Reaver Catalyst", "L79": "3", "L82": "4", "DC": "5"}, {"kind": "Hiveblood percent", "gift": "Lavish", "percent": "75"}]
        got = t.rates(self.csvs, logs, [{"kind": "orb share", "gift": "Lavish", "item": "Chaos Orb", "value": "55", "basis": "guess"}], "client@1")
        self.assertEqual([(r["kind"], r["item"], r["level"], r["value"], r["evidence"]) for r in got],
                         [("points", "", "", 15, "game"), ("hiveblood", "", 65, 157.5, "game"), ("birth", "Reaver Catalyst", "", 12, "log"), ("orb share", "Chaos Orb", "", 55, "estimate"),
                          ("lowest level", "Chaos Orb", "", 12, "game"), ("lowest level", "Greater Chaos Orb", "", 72, "game")])

    def test_the_library_pages_hold_the_tables_it_reads(self):
        logs, odds = ([r for r in db.md_rows(ROOT / "research" / f) if r.get("kind")] for f in (t.LOGS, t.ODDS))
        self.assertEqual(sum(int(r["L79"]) + int(r["L82"]) + int(r["DC"]) for r in logs if r["kind"] == "birth"), 4345)
        self.assertEqual(sum(int(r["L79 and L82"]) for r in logs if r["kind"] == "refined birth"), 567)
        self.assertTrue(all(float(r["value"]) > 0 and r["basis"] for r in odds))


class Tree(unittest.TestCase):
    def file(self, extra=b""):
        orbits = [1, 12, 24, 24]
        group = struct.pack("<ff9xI", 100, 200, 2) + struct.pack("<IiiI", 7, 0, 0, 1) + struct.pack("<Ii", 8, 0) + struct.pack("<IiiI", 8, 2, 6, 0)
        return struct.pack("<BBB4B", 3, 2, 4, *orbits) + struct.pack("<IQ", 1, 7) + struct.pack("<I", 1) + group + extra

    def test_places_and_links(self):
        place, links = t.graph(self.file())
        self.assertEqual((place["7"], [round(v) for v in place["8"]], links), ((100, 200), [262, 200], {("7", "8")}))

    def test_another_layout_is_refused(self):
        with self.assertRaises(SystemExit):
            t.graph(self.file(b"x"))

    def test_node_text_belongs_to_the_right_node(self):
        lines = ["x", "The Genesis Tree", "More", "Genesis: Belt", "10% more", "More", "Genesis: Belt", "20% more"]
        self.assertEqual(t.texts(lines)["Banded", "More"], [["10% more"], ["20% more"]])

    def tables(self):
        passive = lambda n, gid, name: {"rownum": n, "PassiveSkillGraphId": gid, "Name": name, "Stats": "[0]", "Stat1Value": "20", "IsNotable": "0", "Icon_DDSFile": "a/KeepersX.dds"}
        gifts = ["Currency", "Amulets", "Rings", "Belts"]
        return {"PassiveSkills": [passive(str(i), str(i), f"N{i}") for i in range(8)], "Stats": [{"rownum": "0", "Id": "brequel_reward_more_%"}],
                "BrequelPassiveSubTrees": [{"rownum": str(i), "Id": g} for i, g in enumerate(gifts)], "BrequelTreePassiveUnlocks": [{"Passive": str(i), "Tree": str(i % 4)} for i in range(8)]}

    def test_nodes_carry_their_links_and_one_start(self):
        text = {(["Lavish", "Ornate", "Signet", "Banded"][i % 4], f"N{i}"): [["20% more"]] for i in range(8)}
        links = {(str(i), str(i + 4)) for i in range(4)} | {(f"root{i}", str(i)) for i in range(4)}
        got = {n["id"]: n for n in t.nodes(self.tables(), links, text)}
        self.assertEqual((got["0"]["links"], got["0"]["start"], got["4"]["links"], got["4"]["start"], got["4"]["effects"]), (["4"], True, ["0"], False, {"more_%": 20}))
        with self.assertRaises(SystemExit):
            t.nodes(self.tables(), links - {("root0", "0")}, text)


class AgentTools(unittest.TestCase):
    def test_an_empty_copy_says_how_to_fill_it(self):
        import sqlite3
        from harness import registry
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        con.executescript((ROOT / "schema" / "game.sql").read_text(encoding="utf-8"))
        with mock.patch.object(db, "game", lambda: con):
            for name, args, kind in (("get_wombgift_rates", {}, "wombgift_rates"), ("get_wombgift_tree", {"gift": "Lavish"}, "wombgift_tree")):
                out = registry.run(name, args, log=False)
                self.assertEqual((out["status"], out["error"]["retry"]["args"]["kind"]), ("unavailable", kind))
            con.execute("insert into wombgift_rate (kind, gift, item, level, value, evidence, basis) values ('birth', 'Lavish', 'Reaver Catalyst', null, 1, 'log', 'x'), ('birth', 'Lavish', 'Flesh Catalyst', null, 3, 'log', 'x')")
            got = registry.run("get_wombgift_rates", {"item": "reaver"}, log=False)["data"]["rates"]
            self.assertEqual([(r["value"], r["share"]) for r in got], [(1, .25)])
            con.execute("insert into wombgift_node values ('1', 'Lavish', 'More', 'small', 'x', 1, null)")
            con.execute("insert into wombgift_line values ('1', 1, '20% more')")
            got = registry.run("get_wombgift_tree", {"gift": "Lavish", "text": "MORE"}, log=False)["data"]
            self.assertEqual((got["nodes"][0]["text"], got["nodes"][0]["links"]), (["20% more"], []))


if __name__ == "__main__":
    unittest.main()
