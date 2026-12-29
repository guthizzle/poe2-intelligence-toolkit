#!/usr/bin/env python3
"""Tests campaign_kit.py with made-up items: places on both grids, acts, what is carried, and the faults it stops at.

  python tools/tests/test_campaign_kit.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import campaign_kit as K  # noqa: E402
import records  # noqa: E402


class Known:
    bases = {n: {"name": n, "requirements": {"level": lvl}, "size": size} for n, lvl, size in
             (("Staff", 5, [2, 4]), ("Hood", 16, [2, 2]), ("High Hood", 38, [2, 2]), ("Coat", 1, [2, 3]), ("Ring", 1, [1, 1]))}
    uniques = {"Torch": {"base_type": "Staff", "level": 11, "implicit": [], "explicit": ["Burns"], "flavour": "Hot"}, "Grief": {"base_type": "Hood", "level": 16, "implicit": [], "explicit": []}}
    gems = {"Burn": {"kind": "support", "colour": "red"}, "Blast": {"kind": "active", "colour": "red"}}

    def gem_text(self, name):
        return [name]


REAL = K.time.gmtime
STACKS = {"Orb": [20, "Changes it"]}
STAGES = [{"act": 1, "level": 14}, {"act": 2, "level": 28}]


def item(i, slot, level, base="Ring", **more):
    return {"id": i, "name": i, "base": base, "slot": slot, "level": level, **more}


def plan(**kit):
    return K.plan({"build": "b", "stages": STAGES, **kit}, Known(), STACKS)


class Layout(unittest.TestCase):
    def overlap(self, things, place, size):
        seen = set()
        for t in things:
            x, y = place(t)
            for a in range(x, x + t["w"]):
                for b in range(y, y + t["h"]):
                    self.assertTrue(a < size[0] and b < size[1])
                    self.assertNotIn((t.get("tab"), a, b), seen)
                    seen.add((t.get("tab"), a, b))

    def test_everything_has_its_own_squares(self):
        run = plan(items=[item("Torch", "Weapon 1", 11, "Staff", unique=True), item("coat", "Body Armour", 1, "Coat"), item("ring", "Ring 1", 3), item("hood", "Helmet", 16, "Hood")],
                   gems=[{"name": "Burn", "kind": "support", "level": 16, "in_skill": "Blast"}, {"name": "Blast", "kind": "skill", "level": 1}], currency=[{"name": "Orb", "qty": 45}])
        self.assertEqual(run["tabs"], ["Campaign"])
        self.overlap(run["things"], lambda t: t["at"], K.STASH)
        self.assertEqual([t["name"] for t in run["things"] if t["kind"] == "gear"], ["coat", "ring", "Torch", "hood"])
        self.assertEqual([t["qty"] for t in run["things"] if t["kind"] == "currency"], [20, 20, 5])
        self.assertEqual([t["name"] for t in run["things"] if t.get("skill")], ["Blast", "Burn"])
        self.assertEqual({t["at"][1] for t in run["things"] if t["kind"] == "currency"}, {11})

    def test_a_second_tab_when_one_is_too_small(self):
        slots = [s for s in K.SLOTS if s != "Jewel"]
        run = plan(items=[item(f"{s} {n}", s, lvl, "Staff", **({"out_level": 20} if n == 0 else {})) for n, lvl in ((0, 5), (1, 20)) for s in slots[:6]],
                   gems=[{"name": "Burn", "kind": "support", "level": 28, "in_skill": f"s{n}", "qty": 5} for n in range(1)] + [{"name": "Blast", "kind": "skill", "level": 1, "in_skill": f"k{n}"} for n in range(12)])
        self.assertEqual(run["tabs"], ["Gear", "Gems"])
        self.overlap(run["things"], lambda t: t["at"], K.STASH)

    def test_what_is_carried(self):
        run = plan(items=[item("old", "Helmet", 1, "Hood", out_level=16) | {"level": 16, "out_level": 20}, item("new", "Helmet", 20, "Hood", replaces="old"), item("ring", "Ring 1", 14)])
        old, new, ring = (next(t for t in run["things"] if t["id"] == i) for i in ("old", "new", "ring"))
        self.assertEqual((ring["act"], old["act"], new["act"]), (1, 2, 2))
        self.assertEqual(ring["bag"], {1: [11, 0]})
        self.assertNotEqual(old["bag"][2], new["bag"][2])   # both are carried at the act's start
        self.assertEqual(old["off"][2], new["bag"][2])
        self.assertEqual(run["acts"][1]["room"], 60 - 8)

    def test_faults(self):
        # an owned copy with its rolls goes by its base's level: the table's level for the unique can be wrong
        plan(items=[item("Torch", "Weapon 1", 5, "Staff", unique=True, owned=True, mods=["Burns"])])
        for fault, kit in {"needs 38": {"items": [item("Grief", "Helmet", 16, "High Hood", unique=True)]}, "needs 11": {"items": [item("Torch", "Weapon 1", 8, "Staff", unique=True)]},
                           "no unique is called Nope": {"items": [item("Nope", "Ring 1", 1, unique=True)]}, "no gem is called": {"gems": [{"name": "Nope", "kind": "support", "level": 1}]},
                           "no currency": {"currency": [{"name": "Nope", "qty": 1}]}, "is no slot": {"items": [item("a", "Hat", 1)]}, "no item's id": {"items": [item("a", "Ring 1", 1, replaces="b")]},
                           "still on at level 9": {"items": [item("a", "Ring 1", 1), item("b", "Ring 1", 9)]}}.items():
            with self.subTest(fault), self.assertRaisesRegex(SystemExit, fault):
                plan(**kit)

    def test_amount_not_decided(self):
        self.assertEqual([t["qty"] for t in plan(currency=[{"name": "Orb", "qty": None}])["things"]], [None])

    def test_starts_share_one_stash(self):
        burn = {"name": "Burn", "kind": "support", "level": 5}
        first = plan(start="Ranger", items=[item("coat", "Body Armour", 1, "Coat"), item("ring", "Ring 1", 3)], gems=[burn | {"in_skill": "a"}], currency=[{"name": "Orb", "qty": 5}])
        alone = [(t["tab"], t["at"]) for t in first["things"]]
        second = plan(start="Witch", items=[item("staff", "Weapon 1", 5, "Staff"), item("ring", "Ring 1", 9)], gems=[burn | {"in_skill": "b", "qty": 2}], currency=[{"name": "Orb", "qty": 5}])
        K.together([first, second])
        self.assertEqual([(t["tab"], t["at"]) for t in first["things"]], alone)   # the first class's places don't move
        every = {t["key"]: t for run in (first, second) for t in run["things"]}
        self.assertEqual(sorted(every), ["b:coat", "b:currency|Orb|1", "b:ring", "b:staff", "b:support|Burn|1", "b:support|Burn|2"])
        self.overlap(every.values(), lambda t: t["at"], K.STASH)
        for t in second["things"]:
            self.assertEqual(t["at"], every[t["key"]]["at"])

    def test_one_id_is_one_thing(self):
        with self.assertRaisesRegex(SystemExit, "one id is one thing"):
            K.together([plan(start="Ranger", items=[item("a", "Ring 1", 1)]), plan(start="Witch", items=[item("a", "Ring 1", 1) | {"name": "b"}])])

    def test_extras_open_a_tab_when_the_first_is_full(self):
        full = plan(start="Ranger", items=[item(f"s{n}", "Jewel", 1, "Coat") for n in range(18)])
        more = plan(start="Witch", items=[item("extra", "Jewel", 1, "Coat")])
        K.together([full, more])
        self.assertEqual((full["tabs"], more["tabs"], more["things"][0]["tab"]), (["Campaign"], ["Campaign", "More"], 1))


class Database(unittest.TestCase):
    FULL = {"build": "a-run", "start": "Witch", "name": "A run", "updated": "2026-01-02", "settled": False, "note": "Not yet", "stages": STAGES,
            "items": [item("old", "Helmet", 1, "Hood", rarity="magic", out_level=16, mods=["b", "a"], sockets=["Emerald", "Emerald"], owned=False, note="n"), item("Grief", "Helmet", 16, unique=True, owned=True, replaces="old")],
            "gems": [{"name": "Burn", "kind": "support", "level": 5, "in_skill": "Blast", "qty": 2, "out_level": 9}, {"name": "Blast", "kind": "skill", "level": 1, "note": "Hold it"}],
            "currency": [{"name": "Orb", "qty": 3, "level": 4, "use": "Raises it"}]}

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.addCleanup(records.forget)
        env = mock.patch.dict(os.environ, {"POE2_DATA_DIR": self.dir.name})
        env.start()
        self.addCleanup(env.stop)

    def test_a_list_comes_back_whole(self):
        K.store(self.FULL)
        self.assertEqual(K.saved(), {"a-run--witch": self.FULL})
        con = records.connect("setups")
        self.assertEqual(con.execute("select slot, level, out_level, owned from setup_item where name = 'old'").fetchall(), [("Helmet", 1, 16, 0)])
        self.assertEqual(con.execute("select text from setup_item_line where kind = 'socket'").fetchall(), [("Emerald",), ("Emerald",)])

    def test_an_amount_not_decided_stays_so(self):
        K.store({**self.FULL, "currency": [{"name": "Orb", "qty": None}]})
        self.assertEqual(K.saved()["a-run--witch"]["currency"], [{"name": "Orb"}])

    def test_a_new_list_replaces_the_old_one_and_keeps_its_place(self):
        with mock.patch.object(K.time, "gmtime", side_effect=(REAL(n) for n in range(100, 10**6, 100))):
            K.store(self.FULL)
            K.store({**self.FULL, "start": "Ranger"})
            K.store({**self.FULL, "items": self.FULL["items"][:1]})
            self.assertEqual([(k, len(v["items"])) for k, v in K.saved().items()], [("a-run--witch", 1), ("a-run--ranger", 2)])
            self.assertEqual(records.connect("setups").execute("select count(*) from setup_item").fetchone()[0], 3)
            K.store({**K.saved()["a-run--witch"], "dropped": True})
        self.assertEqual([*K.saved()], ["a-run--ranger"])
        self.assertEqual(records.lost(), [])

    def test_a_field_the_database_does_not_have_is_refused(self):
        for fault, kit in {"items: no field is called colour": {"items": [item("a", "Ring 1", 1, colour="red")]}, "no field is called loot": {"loot": 1}, "small letters": {"build": "A Run"}, "give a class": {"start": "Wizard"}}.items():
            with self.subTest(fault), self.assertRaisesRegex(SystemExit, fault):
                K.check({**self.FULL, **kit})


class SecondSet(unittest.TestCase):
    def test_each_weapon_set_has_its_own_hand(self):
        both = [item("wand", "Weapon 1", 2, second_set=11, out_level=20), item("Torch", "Weapon 1", 11, "Staff"), item("staff", "Weapon 1", 20, "Staff", second_set=20)]
        self.assertEqual([t["second"] for t in plan(items=both)["things"]], [11, None, 20])
        with self.assertRaises(SystemExit) as e:   # the staff is in the same set and hand
            plan(items=[{**both[0], "out_level": 25}, *both[1:]])
        self.assertIn("wand is still on at level 20", str(e.exception))
        with self.assertRaises(SystemExit):
            plan(items=[item("hood", "Helmet", 16, "Hood", second_set=16)])


@unittest.skipUnless((K.trade_link.DATA / "items.tsv").exists(), "the trade site's lists aren't in this copy")
class Trade(unittest.TestCase):
    """Links for a thing still to get, made offline."""

    def query(self, **thing):
        from urllib.parse import unquote
        import json
        base = thing.pop("known", None)
        url = K.trade({"kind": "gear", "sure": True, "text": [], **thing}, base)
        return json.loads(unquote(url.partition("?q=")[2]))["query"] if url else None

    def test_a_unique_goes_by_name_on_its_plain_base(self):
        q = self.query(name="Radiant Grief", base="Lace Hood", rarity="unique", slot="Helmet", level=16, sure=False)
        self.assertEqual((q["name"], q["type"]), ("Radiant Grief", "Lace Hood"))
        self.assertNotIn("stats", q)

    def test_a_line_that_must_be_there_keeps_its_roll(self):
        q = self.query(name="Agnar", base="Vampiric Longsword", rarity="unique", slot="Weapon 1", level=9, text=["+7% to Critical Hit Chance", "75% increased Immobilisation Buildup"], must=["+7% to Critical Hit Chance"], ilvl=78)
        self.assertEqual(q["filters"]["type_filters"]["filters"]["ilvl"], {"min": 78})
        self.assertEqual(sorted(f["value"]["min"] for f in q["stats"][0]["filters"]), [7, 56.2])

    def test_a_rare_goes_by_level_and_the_lines_that_matter(self):
        q = self.query(name="Any", base="Suede Bracers", rarity="rare", slot="Gloves", level=16, known={"properties": {"evasion": {"max": 10}}},
                       text=["+40 to maximum Life", "+15% to Fire Resistance", "+15% to Cold Resistance", "+1 to Level of all Melee Skills"])
        self.assertEqual(q["filters"]["req_filters"]["filters"]["lvl"], {"max": 16})
        self.assertEqual(q["filters"]["type_filters"]["filters"]["category"], {"option": "armour.gloves"})
        self.assertIn("ev", q["filters"]["equipment_filters"]["filters"])
        self.assertEqual([(g["type"], len(g["filters"])) for g in q["stats"]], [("and", 1), ("count", 3)])
        self.assertEqual((q["stats"][1]["value"]["min"], q["stats"][1]["filters"][0]["value"]["min"]), (2, 28))

    def test_a_rare_with_lines_it_must_have_asks_for_those_alone(self):
        q = self.query(name="Any", base="Topaz Ring", rarity="rare", slot="Ring 2", level=14, text=["16% increased Fire Damage", "+30 to maximum Life"], must=["10% increased Fire Damage"])
        self.assertEqual((q["type"], [(g["type"], [f["value"] for f in g["filters"]]) for g in q["stats"]]), ("Topaz Ring", [("and", [{"min": 10}])]))

    def test_the_rest_goes_by_name_and_an_unknown_line_or_thing_makes_no_wrong_link(self):
        real = K.trade_link.read_tsv
        def listed(name):   # a fresh copy's list has no gems or currency
            return real(name) + ([{"group": "gem", "unique": "", "type": "Cold Attunement", "variant": ""}] if name == "items.tsv" else [])
        with mock.patch.object(K.trade_link, "read_tsv", listed):
            self.assertEqual(self.query(kind="support", name="Cold Attunement")["type"], "Cold Attunement")
            self.assertIsNone(self.query(kind="support", name="No such gem"))
        q = self.query(name="Any", base="Ruby Ring", rarity="rare", slot="Ring 1", level=9, text=["+20 to maximum Life", "Sings at night"])
        self.assertEqual(len(q["stats"][0]["filters"]), 1)


if __name__ == "__main__":
    unittest.main()
