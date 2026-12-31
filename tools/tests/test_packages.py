#!/usr/bin/env python3
"""Tests of enablers with their payoffs: what a line does to a state, the shares, and what a package is. Run: python tools/tests/test_packages.py (no PoB)"""
from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import conditions_build as cb  # noqa: E402
import db  # noqa: E402
import own_data  # noqa: E402
import packages  # noqa: E402

SURROUNDED = {"id": "surrounded", "name": "Surrounded", "who": "player", "setting": "conditionSurrounded"}


def rows(line: str, state: str = "surrounded", does: str = "eases", enabler: str = "surrounded/Constricting_Command/1", **more) -> list[dict]:
    return [{"condition_id": state, "id": enabler, "does": does, "kind": "unique", "thing": "Constricting Command", "line": line, "node": None, **more}]


class Lines(unittest.TestCase):
    def test_what_a_line_does_to_a_state(self):
        for line, who, state, does in (
                ("Require (2-4) fewer enemies to be Surrounded", "player", "Surrounded", "eases"), ("You are Blind", "player", "Blinded", "makes"),
                ("The Effect of Blind on you is reversed", "player", "Blinded", "turns"), ("Cannot be Ignited", "player", "Ignited", "prevents"),
                ("Ignites you cause are reflected back to you", "player", "Ignited", "makes"), ("Enemies in your Presence are Blinded", "enemy", "Blinded", "makes"),
                ("Blind you inflict with Hits against Enemies is also applied to You", "player", "Blinded", "makes"),
                # an adjective, a rule for the state or a way to use it up brings nothing about
                ("30% increased Damage against Ignited enemies", "enemy", "Ignited", None), ("30% increased Damage while Surrounded", "player", "Surrounded", None),
                ("Hits that Freeze targets always inflict Bleeding", "enemy", "Frozen", None), ("Double the number of your Poisons that targets can be affected by at the same time", "enemy", "Poisoned", None),
                ("Hits Daze enemies that are on full life", "enemy", "FullLife", None), ("You count as on Low Life", "enemy", "LowLife", None), ("You count as on Low Life", "player", "LowLife", "makes")):
            with self.subTest(line=line, who=who):
                self.assertEqual(cb.brings(line, who, cb.stem(state)), does)

    def test_a_line_waits_for_its_state(self):
        self.assertTrue(cb.waits_for("Regenerate 2% of Life while Surrounded", "player", "surrounded"))
        self.assertFalse(cb.waits_for("You are Surrounded by friends", "player", "surrounded"))

    def test_rows_have_ids_that_stay(self):
        options = [{"var": "conditionSurrounded", "label": "Are you Surrounded?", "tip": "", "sets": ["player:Surrounded"]}]
        found = [{"of": "unique_id", "key": "Hat", "line": "Require 4 fewer enemies to be Surrounded"}, {"of": "node", "key": 7, "line": "20% increased Damage while Surrounded"},
                 {"of": "node", "key": 7, "line": "5% increased Armour while Surrounded"}]
        read = {"20% increased Damage while Surrounded": {"needs": ["player:Surrounded"], "not": [], "makes": []}}
        state, = cb.sort(found, read, options, [], {})
        self.assertEqual([(e["id"], e["does"], e["amount"], e["pob"]) for e in state["enablers"]], [("surrounded/Hat/1", "eases", 4.0, 0)])
        self.assertEqual([(p["id"], p["pob"]) for p in state["payoffs"]], [("surrounded/7/1", 1), ("surrounded/7/2", 0)])


class Shares(unittest.TestCase):
    known = {("surrounded", None, "boss"): {"share": 0.0, "near": 0, "needs": "", "basis": "", "why": ""},
             ("surrounded", "surrounded/Constricting_Command/1", "boss"): {"share": 0.9, "near": 1, "needs": "stay near", "basis": "estimate", "why": ""}}

    def test_a_share_nobody_settled_counts_half_and_says_so(self):
        with mock.patch.object(packages, "uptimes", lambda: self.known):
            share = packages.share
            self.assertEqual(share("surrounded", [], "boss")[0], 0)
            self.assertEqual(share("surrounded", ["surrounded/Constricting_Command/1"], "boss")[0], 0.9)
            self.assertEqual(share("surrounded", ["surrounded/Other/1"], "boss"), (packages.UNKNOWN, None))
            part, row = share("surrounded", ["surrounded/Constricting_Command/1"], "boss", near=0.5)
            self.assertAlmostEqual(part, 0.45)      # a skill that hits from afar isn't always within 3 metres
            self.assertIn("is played that close", row["needs"])

    def test_close_by_how_a_skill_is_played(self):
        """Grenades counted half, as any skill that isn't melee, though they are played beside the boss."""
        close = lambda *tags: packages.fight_rows.close(set(tags))[0]      # noqa: E731
        self.assertEqual(close("Attack", "Melee"), 1)
        self.assertGreater(close("Attack", "Projectile", "Grenade"), 0.8)
        self.assertGreater(close("Spell", "Nova"), close("Spell", "Projectile"))

    @own_data.needs("conditions", "keywords")
    def test_the_rows_point_at_real_things(self):
        """Every settled share belongs to a line that is there now, and its page exists."""
        con = db.game()
        self.assertEqual(con.execute("select e from (select enabler_id e from condition_uptime where enabler_id is not null) where e not in (select id from condition_enabler)").fetchall(), [])
        self.assertEqual(con.execute("select source from condition_uptime where source like 'keyword/%' and source not in (select id from keyword)").fetchall(), [])


class Packages(unittest.TestCase):
    raw = "Rarity: UNIQUE\nConstricting Command\nViper Cap\n{range:0.5}+(80-120) to maximum Life\n{variant:2}{range:0.5}Require (2-4) fewer enemies to be Surrounded"
    line = "Require (2—4) fewer enemies to be Surrounded"

    def package(self) -> packages.Package:
        with mock.patch.object(packages, "uptimes", lambda: Shares.known):
            return packages.Package(SURROUNDED, rows(self.line), items=[{"slot": "Helmet", "raw": self.raw}], slot="Helmet")

    def test_the_roll_to_buy_is_the_one_that_does_it(self):
        text = packages.best_roll(self.raw, [self.line])
        self.assertIn("{variant:2}{range:1}Require", text)
        self.assertIn("{range:0.5}+(80-120)", text)

    def test_away_from_the_enemy_the_line_is_gone(self):
        """Path of Building ticks Surrounded by itself for whoever wears it, so without this the state never lapsed."""
        self.assertNotIn("Surrounded", packages.without(self.raw, [self.line]))
        x = {"items": {"Helmet": self.raw, "Belt": "b"}, "config": {"conditionSurrounded": True, "other": 1}}
        got = packages.lapsed({"loadouts": [x]}, self.package())["loadouts"][0]
        self.assertNotIn("Surrounded", got["items"]["Helmet"])
        self.assertEqual(got["config"], {"other": 1})

    def test_damage_counts_for_the_share_of_the_fight(self):
        p = self.package()
        m = p.at("boss", {"dps": 200, "ehp": 10, "move": 1}, {"dps": 100, "ehp": 10, "move": 1})
        self.assertAlmostEqual(m["dps"], 190)

    def test_a_search_keeps_the_package_whole(self):
        p = self.package()
        p.steps, p.pays, p.gems = [("Thrill of Battle", (1, 2)), ("Exploit", (3,))], {"Thrill of Battle"}, [{"group": 1, "index": 3, "name": "Defy I"}]
        self.assertEqual(p.keeps, ["item: Helmet", "passive: Thrill of Battle", "support: Defy I"])
        self.assertEqual(p.change(back=[9]), {"items": p.items, "gems": p.gems, "add": [1, 2, 3], "remove": [9]})

    def test_a_near_miss_gets_its_search(self):
        """What a replaced rare gave in resistances comes back with new gear; a settled share is asked for, and damage from the state itself."""
        r = packages.Rank.__new__(packages.Rank)
        r.scene = "boss"
        def one(**more):
            p = self.package()
            for k, v in ({"deep": True, "adds": 0.1, "gain": {"boss": 0.1}, "score": -0.3, "hope": -0.1, "on": {"spirit_unreserved": 0}} | more).items():
                setattr(p, k, v)
            return p
        near, far, idle, guess, unpaid = one(), one(hope=-0.5), one(adds=0.0), one(), one(on={"spirit_unreserved": -160})
        guess.shares = {"boss": (0.5, None)}
        self.assertEqual(r.worth_trying([far, near, idle, guess, unpaid]), [near])

    def test_what_was_tried_can_be_read_again(self):
        saved, said, p = [], io.StringIO(), self.package()
        with mock.patch.object(packages.records, "save", lambda kind, row: saved.append(row)), mock.patch.object(packages.db, "version", lambda name: "1.0"):
            packages.save("/tmp/none/Bolt.xml", "Endgame (lvl 95)", "boss", p, {"dps": 100, "ehp": 10}, {"dps": 120, "ehp": 5}, False, "too little life")
        with mock.patch.object(packages.records, "rows", lambda kind: saved), contextlib.redirect_stdout(said):
            packages.cmd_tried("bolt")
        self.assertIn("Constricting Command (surrounded). lost: damage +20%, effective life -50%. too little life", said.getvalue())


if __name__ == "__main__":
    unittest.main()
