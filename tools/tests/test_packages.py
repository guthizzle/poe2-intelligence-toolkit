#!/usr/bin/env python3
"""Tests of enablers with their payoffs: what a line does to a state, the shares, and what a package is. Run: python tools/tests/test_packages.py (no PoB)"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import conditions  # noqa: E402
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
        with mock.patch.object(conditions, "uptimes", lambda: self.known):
            share = packages.share
            self.assertEqual(share("surrounded", [], "boss")[0], 0)
            self.assertEqual(share("surrounded", ["surrounded/Constricting_Command/1"], "boss")[0], 0.9)
            self.assertEqual(share("surrounded", ["surrounded/Other/1"], "boss"), (conditions.UNKNOWN, None))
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


class Worked(unittest.TestCase):
    """A share that can be worked out isn't left at half."""
    rule = "Blinded enemies have less Accuracy. Lasts 4 seconds."

    def test_a_chance_on_hit(self):
        by = lambda line, *tags, hits=1.0, crit=50.0: packages.by_hits(line, self.rule, set(tags) or {"Attack"}, hits, crit)      # noqa: E731
        self.assertAlmostEqual(by("(10-30)% chance to Blind Enemies on Hit with Attacks")[0], 1 - 0.8 ** 4)
        self.assertGreater(by("10% chance to Blind Enemies on hit", hits=8)[0], 0.9)
        self.assertAlmostEqual(by("20% chance to gain Onslaught for 4 seconds when you deal a Critical Hit")[0], 1 - 0.9 ** 4)
        for line, tags in (("10% chance to Blind Enemies on Hit with Attacks", ("Spell",)), ("20% chance to Blind on Hit while on Full Life", ("Attack",)), ("Blinds nearby Enemies", ("Attack",))):
            with self.subTest(line=line):
                self.assertIsNone(by(line, *tags))
        self.assertIsNone(packages.by_hits("10% chance to Blind Enemies on hit", "no time is given", {"Attack"}, 1, 50))

    def test_how_long_a_state_lasts(self):
        self.assertEqual(packages.lasts(self.rule), 4)
        self.assertEqual(packages.lasts("Lasts 4 seconds on players, 8 seconds on non-players"), 8)
        self.assertIsNone(packages.lasts("while three enemies are near"))


class Rares(unittest.TestCase):
    def package(self, **more) -> packages.Package:
        with mock.patch.object(conditions, "uptimes", dict):
            return packages.Package(SURROUNDED, rows("x", thing="Mod7"), **more)

    def test_a_changed_rare_keeps_only_what_it_was_changed_for(self):
        p = self.package(items=[{"slot": "Gloves", "raw": "g"}, {"slot": "Belt", "raw": "b"}], slot="Gloves", kept=("modifier: Gloves = 15% chance to Blind",))
        self.assertEqual(p.keeps, ["modifier: Gloves = 15% chance to Blind", "item: Belt"])

    def test_a_skill_cast_beside_costs_its_time_and_goes_with_its_state(self):
        p = self.package(skill="Despair")
        p.time = 0.1
        self.assertAlmostEqual(p.at("boss", {"dps": 100, "ehp": 1, "move": 1})["dps"], 90)
        plan = packages.with_skill({"loadouts": [{"skills": [{"gems": ["Spark"]}], "items": {}, "config": {}}]}, "Despair")
        self.assertEqual([g["gems"] for g in plan["loadouts"][0]["skills"]], [["Spark"], ["Despair"]])
        self.assertEqual([g["gems"] for g in packages.lapsed(plan, p)["loadouts"][0]["skills"]], [["Spark"]])

    def test_a_new_skill_leaves_every_group_its_number(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.xml"
            f.write_text('<PathOfBuilding2><Skills><SkillSet id="1" title="A"><Skill><Gem nameSpec="Spark"/></Skill></SkillSet></Skills></PathOfBuilding2>', encoding="utf-8")
            packages.socket_skill(f, "A", "Despair")
            self.assertEqual([g.get("nameSpec") for g in packages.build_xml.parse(f).getroot().iter("Gem")], ["Spark", "Despair"])


class Packages(unittest.TestCase):
    raw = "Rarity: UNIQUE\nConstricting Command\nViper Cap\n{range:0.5}+(80-120) to maximum Life\n{variant:2}{range:0.5}Require (2-4) fewer enemies to be Surrounded"
    line = "Require (2—4) fewer enemies to be Surrounded"

    def package(self) -> packages.Package:
        with mock.patch.object(conditions, "uptimes", lambda: Shares.known):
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
        """What a replaced rare gave in resistances comes back with new gear; damage has to come from the state itself, and one search at most goes to a share nobody settled."""
        r = packages.Rank.__new__(packages.Rank)
        r.scene = "boss"
        def one(**more):
            p = self.package()
            for k, v in ({"deep": True, "adds": 0.1, "gain": {"boss": 0.1}, "score": -0.3, "hope": -0.1, "on": {"spirit_unreserved": 0}} | more).items():
                setattr(p, k, v)
            return p
        near, far, idle, guess, unpaid = one(), one(hope=-0.5), one(adds=0.0), one(), one(on={"spirit_unreserved": -160})
        guess.shares = {"boss": (0.5, None)}
        self.assertEqual(r.worth_trying([far, near, idle, guess, unpaid]), [near, guess])
        self.assertEqual((near.unproven, guess.unproven), ("an estimate", "a guess"))
        self.assertEqual(r.worth_trying([guess, one(shares={"boss": (0.5, None)}, hope=0.3)])[0].hope, 0.3)
        self.assertEqual(len(r.worth_trying([guess, one(shares={"boss": (0.5, None)}, hope=0.3)])), 1)
        worse, curse = one(skill="Despair", hope=0.1), one(skill="Enfeeble", hope=0.2)      # two skills for one state would take both searches
        self.assertEqual(r.worth_trying([worse, near, curse]), [curse, near])

    def test_a_unique_goes_in_the_weapon_set_the_skill_uses(self):
        """The Empty Roar went in the first set while the skill fired the crossbow in the second, and its Empowered counted."""
        import skill_test
        for lower, end in (("Weapon 1 Swap", " Swap"), ("Weapon 1", "")):
            pob = mock.Mock()
            pob.view.return_value = {"items": [{"slot": "Weapon 1"}, {"slot": "Weapon 1 Swap"}]}
            pob.swap.side_effect = lambda items: {"dps": 1.0 if items[0]["slot"] == lower else 9.0}
            self.assertEqual(skill_test.in_hand(pob, {"dps": 10.0}), end)
            r = packages.Rank.__new__(packages.Rank)
            r.end, r.hands, r.texts = end, {}, {}
            with mock.patch.object(skill_test, "put_on", return_value=[{"slot": "Weapon 1", "raw": "Rarity: UNIQUE\nX\nY"}]), mock.patch.object(packages, "best_roll", lambda raw, _: raw):
                self.assertEqual([i["slot"] for i in r.wear(pob, "X", "Weapon 1", "Maces")], ["Weapon 1" + end])
            self.assertEqual(r.held("Ring 1"), "Ring 1")

    def test_the_builds_own_hits_are_an_enabler(self):
        """A build that shocks by itself never had what waits for Shocked counted: nobody had to buy anything for it."""
        r = packages.Rank.__new__(packages.Rank)
        r.loadout, zero = "x", {"share": 0.0, "by": []}
        hits = {"enemy": {k: zero for k in packages.ailments.KINDS} | {"shock": {"share": 0.85, "by": ["Rapid Shot"]}}, "held": {"pin": zero, "heavy stun": zero}}
        with mock.patch.object(packages.ailments, "on_boss", return_value=hits):
            self.assertEqual(r.own_hits(mock.Mock()), {"enemy-shocked": (0.85, "Rapid Shot")})

    def test_a_look_is_saved_with_its_best_and_found_again(self):
        saved, p = [], self.package()
        p.deep, p.adds, p.gain = True, 0.1, {"boss": 0.07}
        r = mock.Mock(loadout="x (lvl 95)", main="Spark")
        with mock.patch.object(packages.records, "save", lambda kind, row: saved.append(row)), mock.patch.object(packages.db, "version", lambda name: "1.0"), mock.patch.object(packages.records, "rows", lambda kind: saved), \
                mock.patch.object(conditions, "missing", return_value="") as missing:
            packages.save_look("/tmp/none/Bolt.xml", r, [p])
            self.assertEqual([(x["best"], x["unproven"], x["looked"]) for x in packages.fight_rows.looks("/tmp/other/Bolt.xml")], [("Constricting Command", "an estimate", 1)])
            self.assertEqual(packages.fight_rows.looks("/tmp/none/Spark.xml"), [])
            missing.return_value = "no table of states"     # a copy without the table can't look, so nobody is warned
            self.assertIsNone(packages.fight_rows.looks("/tmp/none/Bolt.xml"))

    def test_what_was_tried_can_be_read_again(self):
        saved, said, p = [], io.StringIO(), self.package()
        with mock.patch.object(packages.records, "save", lambda kind, row: saved.append(row)), mock.patch.object(packages.db, "version", lambda name: "1.0"):
            packages.save("/tmp/none/Bolt.xml", "Endgame (lvl 95)", "boss", p, {"dps": 100, "ehp": 10}, {"dps": 120, "ehp": 5}, False, "too little life")
        with mock.patch.object(packages.records, "rows", lambda kind: saved), contextlib.redirect_stdout(said):
            packages.cmd_tried("bolt")
        self.assertIn("Constricting Command (surrounded). lost: damage +20%, effective life -50%. too little life", said.getvalue())


if __name__ == "__main__":
    unittest.main()
