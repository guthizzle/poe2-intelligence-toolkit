#!/usr/bin/env python3
"""Tests the refund order (respec_order.py) on a small tree, the checks that began as a reviewer's finding (review_checks.py), what a reason for a
detour has to say, and which owned gear counts as better (owned_better.py). Needs no PoB.

  python tools/tests/test_review_checks.py
"""
import sys
import unittest
from collections import Counter
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build_check as bc  # noqa: E402
import owned_better as ob  # noqa: E402
import try_out  # noqa: E402
import respec_order as ro  # noqa: E402
import review_checks as rc  # noqa: E402

# 0 is the start: 1 is an attribute passive before the old branch 2-3 (3 is a notable), 4 one before the new branch 5-6; 7 joins 3 and 6.
NODES = {i: {"name": f"P{i}", "isNotable": i in (3, 6), "isAttribute": i in (1, 4), "stats": []} for i in range(8)}
GRAPH = {0: {1, 4}, 1: {0, 2}, 2: {1, 3}, 3: {2, 7}, 4: {0, 5}, 5: {4, 6}, 6: {5, 7}, 7: {3, 6}}


def steps(was, now, points, **spare):
    return [(s.kind, s.id) for s in ro.order(NODES, GRAPH, 0, was, now, points, spare)]


class Order(unittest.TestCase):
    OLD = {1: (0, "dex"), 2: (0, ""), 3: (0, "")}
    NEW = {4: (0, "dex"), 5: (0, ""), 6: (0, "")}

    def test_a_support_that_only_costs_is_named_once(self):
        """Momentum in a slam: PoB counts nothing for it. One that works in any copy of the skill is no finding, nor is one in a skill that deals no counted damage."""
        base = {"dps": 100.0, "mana_cost": 9, "req_str": 50, "spirit_unreserved": 0}
        less = {"Momentum": {"mana_cost": 7}, "Heavy Swing": {"dps": 80.0}, "Brutality": {}, "Tireless": {}}
        gem = lambda n, support=True: {"name": n, "enabled": True, "support": support}
        groups = [{"index": 1, "enabled": True, "main": True, "gems": [gem("Stampede", False), gem("Momentum"), gem("Heavy Swing")]},
                  {"index": 2, "enabled": True, "full_dps": True, "gems": [gem("Stampede", False), gem("Heavy Swing")]},
                  {"index": 3, "enabled": True, "gems": [gem("Blink", False), gem("Tireless")]}]
        pob = mock.Mock(swap=lambda gems: {**base, **less[groups[gems[0]["group"] - 1]["gems"][gems[0]["index"] - 1]["name"]]})
        found = []
        rc.idle_supports(pob, "x", groups, base, mock.Mock(add=lambda *a: found.append(a[-1])))
        self.assertEqual(found, ["Momentum"])

    def test_a_support_with_a_long_cooldown_is_named(self):
        base = {"dps": 100.0, "speed": 0.1}
        groups = [{"index": 1, "enabled": True, "main": True, "gems": [{"name": "Comet", "enabled": True, "support": False}, {"name": "Hourglass", "enabled": True, "support": True}]}]
        found = []
        rc.idle_supports(mock.Mock(swap=lambda gems: {"dps": 90.0, "speed": 1.2}), "x", groups, base, mock.Mock(add=lambda *a: found.append((a[0], a[-1]))))
        self.assertEqual(found, [("slow-support", "Hourglass")])

    def test_a_minion_build_says_what_its_minions_lack(self):
        """The Companion Spirit Walker: PoB gave the beasts the player's culling, a third of the damage hung on Presence, and they had no resistances."""
        base = {"dps": 100.0, "cull_dps": 5.0, "minion_cull": 0, "presence": 6.0, "minion_life": 30000, "minion_ehp": 28000,
                **{f"minion_{k}_res": 0 for k in ("fire", "cold", "lightning", "chaos")}}
        asked, found = [], []
        pob = mock.Mock(swap=lambda items, remove: asked.append((items, remove)) or {"dps": 65.0})
        view = {"nodes": [{"id": 7, "stats": ["Companions in your Presence deal 20% increased Damage"]}, {"id": 8, "stats": ["10% increased Damage"]}, {"id": 9, "stats": None}]}
        items = {"Helmet": "Rarity: RARE\nX\nAllies in your Presence deal 9 to 20 added Attack Physical Damage\n+50 to maximum Life", "Boots": "+5 to Strength"}
        rc.minions(pob, "x", view, items, base, mock.Mock(add=lambda *a: found.append((a[0], a[1], a[3]))))
        self.assertEqual(asked, [([{"slot": "Helmet", "raw": "Rarity: RARE\nX\n+50 to maximum Life"}], [7])])
        self.assertEqual([f[:2] for f in found], [("minion-cull", "info"), ("presence", "warn"), ("minion-life", "warn")])
        self.assertIn("35% of the damage", found[1][2])
        rc.minions(pob, "x", view, items, {"dps": 100.0}, mock.Mock(add=lambda *a: self.fail("no minions, no finding")))

    def test_stages_nobody_set_are_named(self):
        skill = lambda name, **n: {"name": name, "stages": n} if n else {"name": name}
        found = []
        rc.stages("x", {"skills": [skill("Bonestorm", at=1, most=20, set=False), skill("Incinerate", at=1, most=10, set=True), skill("Flameblast", at=10, most=10, set=False), skill("Spark")]},
                  mock.Mock(add=lambda *a: found.append(a[-1])))
        self.assertEqual(found, ["Bonestorm"])

    def test_the_anointment_is_held_against_the_others(self):
        nodes = {i: {"name": n, "isNotable": True} for i, n in enumerate(("Worn", "Strong", "Near", "No recipe"), 1)}
        dps = {2: 150.0, 3: 112.0, 4: 900.0}
        line = {"dps": 110.0, "ehp": 1000, "move": 5, "chaos_res": 0, "rarity": 100}
        pob = mock.Mock(swap=lambda items: {**line, "dps": 100.0} if "Allocates" not in items[0]["raw"] and "Implicits: 0" in items[0]["raw"] else None, eval_all=lambda changes: [{**line, "dps": dps[c["add"][0]]} for c in changes])
        import gear_search
        found = []
        out = mock.Mock(add=lambda *a: found.append(a[3]))
        with mock.patch.object(rc.tree_path, "load_tree", lambda: nodes), mock.patch.object(rc.tree_path, "main_graph", lambda n: n), mock.patch.object(rc.tree_path, "flask_only", lambda *a: {}), \
                mock.patch.object(gear_search, "anointable", lambda: {"Worn", "Strong", "Near"}), mock.patch.object(rc.upgrades, "broken", lambda *a: []):
            rc.anoint(pob, "x", {"nodes": [{"id": 1}]}, "Rarity: RARE\nX\nGold Amulet\nImplicits: 1\n{enchant}Allocates Worn\n+5 to Strength", line, out)
            rc.anoint(pob, "x", {"nodes": []}, "Rarity: RARE\nX\nGold Amulet\nImplicits: 0", line, out)
        self.assertIn("Worn on the amulet is worth 10% here, and others give more: Strong (36%)", found[0])
        self.assertNotIn("Near", found[0])
        self.assertIn("no anointment", found[1])
        with mock.patch.object(rc.tree_path, "load_tree", lambda: nodes), mock.patch.object(rc.tree_path, "main_graph", lambda n: n), mock.patch.object(rc.tree_path, "flask_only", lambda *a: {}), \
                mock.patch.object(gear_search, "anointable", lambda: {"Strong"}), mock.patch.object(rc.upgrades, "broken", lambda *a: []):
            pob = mock.Mock(swap=lambda items: line, eval_all=lambda changes: [{**line, "dps": dps[c["add"][0]]} for c in changes])
            rc.anoint(pob, "x", {"nodes": []}, "Rarity: RARE\nX\nGold Amulet\nImplicits: 1\n{enchant}Allocates No recipe", line, out)
        self.assertTrue(any("No recipe, which has no recipe" in x for x in found[2:]), found)

    def test_defence_in_one_weapon_set_only_fails(self):
        """Asked of a level 80 slam build, whose shield counted only while one set was held."""
        node = lambda s, *stats, name="x", **more: {"name": name, "weapon_set": s, "stats": list(stats), **more}
        pob = mock.Mock(eval=lambda weapon_set: {"ehp": {1: 17735, 2: 20589}[weapon_set]})
        found = []
        out = mock.Mock(add=lambda *a: found.append((a[1], a[3], a[-1])))
        rc.set_defence(pob, "x", {"nodes": [node(2, "15% increased Armour", name="Armour"), node(2, "15% increased Armour", name="Armour"), node(2, "+30% of Armour also applies to Elemental Damage", name="Prism Guard"),
                                            node(1, "6% increased Area of Effect for Attacks"), node(1, "Break 25% increased Armour"), node(0, "+5% to Fire Resistance"), node(1, "5% increased maximum Life", granted=True)]}, out)
        (level, said, about), = found
        self.assertEqual((level, about), ("fail", "set-2"))
        for part in ("3 defensive passives only in weapon set 2: Armour x2, Prism Guard", "17,735 with set 1", "20,589 with set 2"):
            self.assertIn(part, said)
        found.clear()
        rc.set_defence(pob, "x", {"nodes": [node(2, "10% increased Melee Damage", "5% increased maximum Life")]}, out)
        self.assertEqual([x[0] for x in found], ["info"])
        found.clear()
        rc.set_defence(pob, "x", {"nodes": [node(0, "15% increased Armour")]}, out)
        self.assertEqual(found, [])

    def test_a_planner_file_that_fell_behind_its_build(self):
        gem = lambda s, *more: {"id": f"Metadata/Items/Gems/{s}", "support_skills": [{"id": f"x/{m}"} for m in more]}
        plan = lambda ids, *skills: {"passives": [{"id": i} for i in ids], "skills": list(skills)}
        old = plan("abc", gem("Sunder", "Heft"), {**gem("Leap"), "level_interval": [1, 40]})
        same, new = plan("abc", gem("Sunder", "Heft")), plan("abd", gem("Sunder", "Defy"), gem("Blink", "Rapid"), gem("Granted"))
        self.assertEqual(rc.ingame_build.outdated(old, {"End": new, "Other": same}), ("Other", []), "one loadout is enough")
        title, said = rc.ingame_build.outdated(old, {"End": new})
        self.assertEqual(said, ["1 passive of the build missing", "1 passive the build no longer has", "Blink missing", "Sunder: lacks Defy, still has Heft"])

    def test_damage_that_needs_no_recent_crit_on_a_build_that_always_crits(self):
        found, on = [], []
        out = mock.Mock(add=lambda check, level, name, what, *rest: found.append((check, level)))
        pob = mock.Mock(settings=lambda: on, with_settings=lambda inputs: {"dps": 80.0})
        rc.never_crit(pob, "x", {"dps": 100.0, "crit": 60.0, "speed": 3.0}, out)
        self.assertEqual(found, [("not-crit-recently", "warn")])
        rc.never_crit(pob, "x", {"dps": 100.0, "crit": 5.0, "speed": 1.0}, out)
        on.append({"var": "conditionCritRecently", "value": True})
        rc.never_crit(pob, "x", {"dps": 100.0, "crit": 60.0, "speed": 3.0}, out)
        self.assertEqual(len(found), 1, "one that seldom crits, or has the setting on, is right")

    def test_effective_life_that_changes_with_the_first_hit_is_said(self):
        found = []
        out = mock.Mock(add=lambda check, level, name, what, *rest: found.append(what))
        rc.first_hit("x", {"ehp_unhit": 18654.0, "ehp_hit": 15280.0}, out)
        rc.first_hit("x", {"ehp_unhit": 100.0, "ehp_hit": 100.0}, out)
        self.assertEqual(len(found), 1)
        self.assertIn("18,654 before the first hit and 15,280", found[0])

    def test_an_item_that_only_its_own_attributes_let_you_wear(self):
        found = []
        out = mock.Mock(add=lambda check, level, name, what, *rest: found.append(what))
        sword = "Rarity: RARE\nMade Up\nGreatsword\nImplicits: 0\n+50 to Strength\n+10 to maximum Life"

        def pob(others):   # what everything else asks for; the sword asks for 100
            have = lambda raw: {"str": 80 + 50 * ("Strength" in raw), "req_str": max(others, 100 * ("Greatsword" in raw)), "dex": 0, "req_dex": 0, "int": 0, "req_int": 0}
            return mock.Mock(swap=lambda items: have(items[0]["raw"])), have(sword)
        for others in (0, 110):
            bridge, base = pob(others)
            rc.holds_itself(bridge, "x", {"Weapon 1": sword}, base, out)
        rc.holds_itself(mock.Mock(swap=mock.Mock(side_effect=ValueError)), "x", {"Jewel 5": sword}, {}, out)     # PoB can't swap a jewel with a radius
        self.assertEqual(len(found), 1, "with 110 asked by another piece this one only helps")
        self.assertIn("Weapon 1 meets its own requirement only with the attributes on it: 20 Strength short", found[0])

    def test_a_line_that_does_nothing_and_a_skill_given_twice(self):
        """A Blood Mage's review: maximum mana on a ring whose skill costs life, and Exsanguinate from the wand and the ascendancy both."""
        found = []
        out = mock.Mock(add=lambda check, level, name, what, *rest: found.append((check, what)))
        ring = "Rarity: RARE\nMade Up\nRuby Ring\nItem Level: 82\nImplicits: 0\n+150 to maximum Mana\n+100 to maximum Life"
        base = {"dps": 100.0, "ehp": 900.0, "mana": 500.0, "mana_cost": 0.0, "mana_cost_ps": 0.0}
        pob = mock.Mock(unread=lambda: [], swap=lambda items: {**base, **({} if "maximum Mana" in items[0]["raw"] else {"mana": 350.0}), **({} if "maximum Life" in items[0]["raw"] else {"ehp": 800.0})})
        rc.idle_lines(pob, "x", {"Ring 1": ring}, base, out)
        self.assertEqual([x[0] for x in found], ["idle-line", "free-affix"])
        self.assertIn("Ring 1: +150 to maximum Mana.", found[0][1])
        self.assertIn("Ring 1 (4)", found.pop()[1])
        rc.idle_lines(pob, "x", {"Ring 1": ring + "\nCorrupted"}, {**base, "mana_cost": 20.0}, out)
        self.assertEqual(len(found), 1, "a skill that costs mana can use it")
        group = lambda source, **more: {"enabled": True, "source": source, "gems": [{"name": "Exsanguinate", "enabled": True}], **more}
        rc.granted_twice("x", {"groups": [group("Tree:5"), group("Item:2:Bone Wand", slot="Weapon 1")], "nodes": [{"id": 5, "name": "Blood Barbs"}]}, out)
        self.assertIn("Blood Barbs and by Weapon 1", found[1][1])
        rc.granted_twice("x", {"groups": [group("Tree:5")], "nodes": []}, out)
        self.assertEqual(len(found), 2)

    def test_what_a_blind_build_was_faulted_for(self):
        """Three reviewers of one Deadeye: no charm, no rune in the body armour, damage at 7 m only, full Tailwind, no life coming back, under the asked minimums."""
        found = []
        out = mock.Mock(add=lambda check, level, name, what, *rest: found.append((check, what)))
        items = [{"slot": "Body Armour", "sockets": 0, "can_socket": True, "runes": []}, {"slot": "Boots", "sockets": 1, "can_socket": True, "runes": ["Iron Rune"]}, {"slot": "Charm 1"}, {"slot": "Belt", "can_socket": False}]
        base = {"charm_slots": 3, "life_regen": 0, "life_leech": 0, "life": 1754, "dps": 100.0, "ehp": 16000, "rarity": 104}
        rc.left_empty("x", {"items": items}, base, out)
        self.assertEqual([w.split(":")[0] for _, w in found], ["2 charm slots of the belt empty", "no rune where one fits"])
        self.assertNotIn("Boots", found[1][1])
        found.clear()
        rc.left_empty("x", {"items": [{"slot": "Ring 1"}]}, {"third_ring": 1}, out)
        rc.left_empty("x", {"items": [{"slot": "Ring 3"}]}, {"third_ring": 1}, out)
        self.assertEqual(len(found), 1, "Unfurled Finger's third ring")
        found.clear()
        rc.left_empty("x", {"items": [{"slot": "Jewel 7"}], "nodes": [{"id": i, "type": "Socket"} for i in (7, 9)] + [{"id": 1, "type": "Normal"}]}, {}, out)
        self.assertEqual([w.split(".")[0] for _, w in found], ["1 jewel socket taken in the tree and left empty: 9"])
        found.clear()
        rc.no_recovery("x", base, [{"line": "3% of Damage taken Recouped as Life"}], out)
        rc.no_recovery("x", {**base, "life_leech": 5}, [], out)
        rc.no_recovery("x", base, [{"line": "24% of Damage taken Recouped as Life"}], out)
        self.assertEqual([c for c, _ in found], ["no-recovery"])
        found.clear()
        pob = mock.Mock(settings=lambda: [{"var": "enemyDistance", "value": "70"}, {"var": "multiplierTailwind", "value": "10"}],
                        with_settings=lambda s: {"dps": 46.0 if s.get("enemyDistance") == rc.NEAR else 98.0, "ehp": 12000 if "multiplierTailwind" in s else 16000})
        rc.rests_on(pob, "x", base, out)
        self.assertEqual(len(found), 2)
        self.assertIn("-54% at 3.5 m", found[0][1])
        self.assertNotIn("9 m", found[0][1])
        found.clear()
        pob.settings = lambda: []
        rc.rests_on(pob, "x", base, out)
        self.assertIn("for an enemy 2 m away: -54% at 3.5 m", found[0][1], "PoB's own distance when the build sets none")
        found.clear()
        with mock.patch.object(rc.builds, "least", lambda what, gear="", build=None: {"effective life": 40000, "item rarity": 100}.get(what)):
            rc.under_bar("x", base, out)
        self.assertIn("effective life 16,000 of 40,000", found[0][1])
        self.assertNotIn("rarity", found[0][1])

    def test_the_played_out_fight_counts_where_there_is_one(self):
        found = []
        out = mock.Mock(add=lambda code, level, name, what, *rest: found.append(what))
        base = {"ehp": 30000, "rarity": 120, "dps": 10_400_000}
        with mock.patch.object(rc.builds, "least", lambda what, gear="", build=None: 10e6 if what == "damage" else None):
            rc.under_bar("x", base, out, fight=10_100_000)
            self.assertEqual(found, [])
            rc.under_bar("x", base, out, fight=9_900_000)
        self.assertIn("damage 9,900,000 of 10,000,000", found[0])
        self.assertIn("PoB shows 10,400,000", found[0])

    def test_damage_that_is_there_only_on_the_middle_reading_is_named_to_an_ideas_maker(self):
        found = []
        out = mock.Mock(add=lambda code, *rest: found.append(code))
        base = {"ehp": 30000, "rarity": 120, "dps": 10_400_000}
        with mock.patch.object(rc.builds, "least", lambda what, gear="", build=None: 10e6 if what == "damage" else None):
            rc.under_bar("x", base, out, fight=11_500_000, low=9_400_000)
            rc.under_bar("x", base, out, fight=12_500_000, low=10_100_000)
            rc.under_bar("x", base, out, fight=12_500_000)
            self.assertEqual(found, ["on-a-guess"])
            rc.under_bar("x", base, out, fight=9_000_000, low=8_000_000)      # short either way: that is said already
        self.assertEqual(found, ["on-a-guess", "owner-bar"])
        self.assertIn("on-a-guess", rc.DRAFT)
        self.assertNotIn("on-a-guess", rc.STANDING)

    def test_effects_pushed_out_before_they_go_off(self):
        row = {"name": "Shards", "counted": 1, "limit": 0, "projectiles": 1, "burst_uses": 16, "held_cast": 2.6 / 16, "cast": 3 / 16, "detonation": 3.0, "minion": False, "triggered": False}
        for change, faults in (({}, 1), ({"held_cast": 3.1 / 16}, 0), ({"detonation": 1.5}, 0), ({"counted": 0}, 0), ({"burst_uses": None, "limit": 16}, 1), ({"burst_uses": None}, 0)):
            with self.subTest(change=change):
                found = []
                rc.too_fast("x", [{**row, **change}], mock.Mock(add=lambda *a: found.append(a)))
                self.assertEqual(len(found), faults)

    def test_more_charms_than_slots(self):
        for slots, faults in ((2, 1), (3, 0), (None, 0)):
            found = []
            rc.charm_slots("x", {"items": [{"slot": f"Charm {n}"} for n in (1, 2, 3)]}, {"charm_slots": slots}, mock.Mock(add=lambda *a: found.append(a)))
            self.assertEqual(len(found), faults)

    def test_a_finished_build_whose_enablers_nobody_looked_at_is_named(self):
        look = {"at": "2027-01-01T00:00:00Z", "skill": "Spark", "best": "a hat", "gain": 0.1, "share": 0.5, "unproven": ""}
        for late, looks, said in (({}, [], None), ({"Endgame (lvl 95)": "Spark"}, [], "packages.py rank"), ({"Endgame (lvl 95)": "Spark"}, [{**look, "skill": "Comet"}], "packages.py rank"),
                                  ({"Endgame (lvl 95)": "Spark"}, [look], None), ({"Endgame (lvl 95)": "Spark"}, [{**look, "unproven": "a guess"}], "which is a guess")):
            with self.subTest(late=late, looks=looks), mock.patch.object(rc.fight_rows, "looks", return_value=looks):
                found = []
                rc.enablers(Path("x.xml"), late, mock.Mock(add=lambda *a: found.append(a[3])))
                self.assertEqual(len(found), said is not None)
                self.assertTrue(said is None or said in found[0])

    def test_a_campaign_that_changes_its_belt_at_every_stage_is_named(self):
        worn = lambda belt: {"items": [{"slot": "Belt", "lines": [belt]}, {"slot": "Gloves", "lines": ["one pair"]}, {"slot": "Ring 1", "lines": [belt]}]}
        found = []
        out = mock.Mock(add=lambda *a: found.append(a[3]))
        rc.gear_changes([("20", 20, worn("a")), ("40", 40, worn("b")), ("60", 60, worn("b"))], out)
        self.assertEqual(found, [])
        rc.gear_changes([("20", 20, worn("a")), ("40", 40, worn("b")), ("60", 60, worn("c"))], out)
        self.assertIn("another Belt 3 times", found[0])
        self.assertNotIn("Gloves", found[0])

    def test_everything_goes_at_once_when_nothing_worn_needs_it(self):
        self.assertEqual(steps(self.OLD, self.NEW, 3, dex=5), [("refund", 3), ("refund", 2), ("refund", 1), ("take", 4), ("take", 5), ("take", 6)])

    def test_the_new_attribute_comes_before_the_old_one_goes(self):
        self.assertEqual(steps(self.OLD, self.NEW, 3, dex=0), [("refund", 3), ("refund", 2), ("take", 4), ("refund", 1), ("take", 5), ("take", 6)])

    def test_an_attribute_that_changes_in_its_place_waits_for_another(self):
        self.assertEqual(steps({1: (0, "dex")}, {1: (0, "str"), 4: (0, "dex")}, 2, dex=0), [("take", 4), ("change", 1)])

    def test_what_stays_but_hangs_on_what_goes_is_joined_first(self):
        got = steps({1: (0, "str"), 2: (0, ""), 3: (0, ""), 7: (0, "")}, {4: (0, "str"), 5: (0, ""), 6: (0, ""), 7: (0, "")}, 4, str=9)
        have = {1, 2, 3, 7}
        for kind, i in got:
            have = have - {i} if kind == "refund" else have | {i}
            self.assertLessEqual(len(have), 4)
            self.assertFalse(have - ro.tp.connected(GRAPH, 0, have | {0}), got)
        self.assertEqual(have, {4, 5, 6, 7})

    def test_a_weapon_set_has_points_of_its_own(self):
        got = steps({4: (0, "dex")}, {4: (0, "dex"), 5: (1, ""), 1: (2, "str"), 2: (2, "")}, 3)
        self.assertEqual(sorted(got), [("take", 1), ("take", 2), ("take", 5)])

    def test_without_the_points_the_rest_comes_later(self):
        self.assertEqual(steps({4: (0, "dex")}, self.NEW, 2), [("take", 5), ("later", 6)])

    def test_the_words(self):
        p = ro.Plan(ro.order(NODES, GRAPH, 0, self.OLD, self.NEW, 3, {"dex": 0}), [], "", {i: f"P{i}" for i in NODES})
        self.assertEqual(ro.labels(p), {4: "New, number 1 of 3", 5: "New, number 2 of 3", 6: "New, number 3 of 3"})
        with mock.patch.object(ro.tp, "load_tree", return_value=NODES):
            self.assertEqual(ro.in_short(p), "Give back 2: P3 and 1 small one, then take new number 1, then give back 1 small one (P1), then take new number 2 to 3.")
        self.assertEqual(ro.told(p)[2], "give back 1: P1 (Dexterity) [1]")


def view(set1=0, set2=0, sources=()):
    return {"points": {"set1": set1, "set2": set2}, "items": [{"slot": "Weapon 1"}, {"slot": "Weapon 1 Swap"}], "sources": [{"name": n, "dps": d} for n, d in sources]}


class Checks(unittest.TestCase):
    USE = {"groups": [{"set1": True, "set2": False}, {"set1": False, "set2": True}, {"set1": True, "set2": True}],
           "skills": [{"name": "Sunder", "group": 1}, {"name": "Rolling Slam", "group": 2}, {"name": "Herald", "group": 3}]}

    def said(self, check, *args):
        out = bc.Findings()
        check("L", *args, out)
        return out

    def test_the_set_with_fewer_passives_is_named(self):
        self.assertIn("weapon set 2 has 2 passives fewer", self.said(rc.weapon_sets, view(24, 22), 95)[0]["what"])
        self.assertEqual(self.said(rc.weapon_sets, view(24, 24), 95), [])

    def test_two_weapon_sets_that_share_every_passive_leave_points_unused(self):
        """Two reviewers of an Eviscerate build with nothing in either set found 10% more damage in them."""
        said = self.said(rc.weapon_sets, view(0, 0), 97)
        self.assertEqual((len(said), said[0]["level"]), (1, "fail"))
        self.assertIn("24 of them a set aren't used", said[0]["what"])
        self.assertIn("tree_sets.py", said[0]["what"])
        self.assertEqual(self.said(rc.weapon_sets, view(0, 0), 40), [])      # the campaign's quest points come one by one
        one = {**view(0, 0), "items": [{"slot": "Weapon 1"}]}
        self.assertEqual(self.said(rc.weapon_sets, one, 97), [])

    def test_two_sets_are_not_added_up(self):
        never = lambda s: False  # noqa: E731
        got = self.said(rc.full_dps, view(sources=[("Sunder", 100), ("Rolling Slam", 300), ("Herald", 10)]), self.USE, never)
        self.assertIn("to quote is 310", got[0]["what"])
        self.assertEqual(self.said(rc.full_dps, view(sources=[("Sunder", 100), ("Herald", 10)]), self.USE, never), [])
        self.assertEqual(self.said(rc.full_dps, view(sources=[("Sunder", 100), ("Rolling Slam", 300)]), self.USE, lambda s: s == "Sunder"), [])

    def test_gems_and_weapon_sets_nobody_can_have(self):
        """Reviewers found a gem above level 20 and a weapon in a third set that a Monk can't open."""
        gem = lambda level, corrupted=False: {"name": f"G{level}", "level": level, "max_level": 20, "corrupted": corrupted, "enabled": True, "support": False}  # noqa: E731
        view = {"groups": [{"enabled": True, "gems": [gem(20), gem(21), gem(22, True), {**gem(21, True), "name": "ok"}]}], "items": [{"name": "Staff", "slot": "Weapon 1 Set 3", "lines": []}], "nodes": []}
        with mock.patch.object(bc, "everything", lambda _: "plain"):
            self.assertEqual([(x["about"], x["level"]) for x in bc.not_to_be_had(view)], [("G21", "warn"), ("G22", "fail"), ("third weapon set", "fail")])
        with mock.patch.object(bc, "everything", lambda _: "Gain an additional Weapon Set"):
            self.assertEqual(len(bc.not_to_be_had(view)), 2)

    def test_a_reason_for_a_detour_has_to_say_its_price(self):
        for reason, kept in (("the owner wants armour", False), ("Costs 1 point, for armour", True)):
            out = bc.Findings()
            out.add("detour", "fail", "L", "longer way", "", states="costs 1 point")
            self.assertEqual(bc.excuse(out, {"detour": reason}), [])
            self.assertEqual(bool(out[0]["reason"]), kept)
            self.assertEqual("doesn't count" in out[0]["what"], not kept)


class BeforeTheFirstRead(unittest.TestCase):
    """What seven readers of one build of ten stages found, one after another (decision 0077)."""
    def said(self, check, *args):
        out = bc.Findings()
        check("L", *args, out)
        return [(f["id"], f["level"]) for f in out]

    def test_what_has_to_be_settled_first(self):
        f = lambda ident, level, reason=None: {"id": ident, "level": level, "reason": reason}  # noqa: E731
        found = [f("points:ascendancy@l20", "warn"), f("slack-branches@l20", "warn", "nothing better"), f("empty-support@l40", "warn", "nothing fits"), f("resist-cap", "fail"), f("idle-support:x@maps", "warn"), f("rings", "info")]
        self.assertEqual([x["id"] for x in rc.unsettled(found)], ["points:ascendancy@l20", "empty-support@l40", "resist-cap"])

    def test_every_standing_rule_is_a_finding_of_the_check(self):
        text = "".join(f.read_text(encoding="utf-8") for f in Path(rc.__file__).parent.glob("*.py"))
        self.assertEqual([x for x in rc.STANDING if not any(f'add({q}"{x}{end}' in text for q in ("", "f") for end in ('"', ":"))], [])

    def test_mana_in_front_of_life_that_is_hardly_there(self):
        with_it = {"nodes": [{"name": "Mind Over Matter"}]}
        self.assertEqual(self.said(rc.shield_mana, with_it, {"mana_unreserved": 357, "life": 989}), [("shield-mana@l", "warn")])
        self.assertEqual(self.said(rc.shield_mana, with_it, {"mana_unreserved": 3000, "life": 989}), [])
        self.assertEqual(self.said(rc.shield_mana, {"nodes": []}, {"mana_unreserved": 0, "life": 989}), [])

    def test_mana_that_takes_the_hits_has_to_pay_for_the_next_use_too(self):
        with_it, pools = {"nodes": [{"name": "Mind Over Matter"}]}, {"life": 1500, "es": 1500, "ward": 400, "phys_max_hit": 4300}
        fuel = lambda mana, hit: self.said(lambda *a: rc.shield_mana(*a, hit, 250.0), with_it, {**pools, "mana_unreserved": mana})  # noqa: E731
        self.assertEqual(fuel(800, 1400), [("shield-fuel@l", "warn")], "two hits left nothing to attack with, and nobody said so")
        self.assertEqual(fuel(800, 200), [])

    def gaps(self, stood, notes):
        out = bc.Findings()
        with mock.patch.object(rc, "first_level", {"Mudball": 1, "Big Mudball": 52}.get):
            rc.stage_gaps(stood, notes, out)
        return [f["id"] for f in out]

    def test_levels_that_nothing_is_made_for(self):
        early, late = ("To 40", 40, "Mudball"), ("To 60", 60, "Big Mudball")
        self.assertEqual(self.gaps([late, early], ""), ["stage-gap:start", "stage-gap@to-60"])
        self.assertEqual(self.gaps([early, ("To 51", 51, "Mudball"), late], "At level 1 throw mud."), [])
        self.assertEqual(self.gaps([late], ""), [], "a file for one stage promises no others")

    def test_a_gem_starts_at_the_level_of_its_tier(self):
        tables = {"tier": 13}, {"levels": [{"level": 1, "needs": 0}, {"level": 13, "needs": 52}]}
        with mock.patch.object(rc.obtainable, "gem_index", lambda: {"mudball": tables[0]}), mock.patch.object(rc.pob_facts, "skill", lambda name: tables[1]):
            self.assertEqual(rc.first_level("Mudball"), 52)
        with mock.patch.object(rc.obtainable, "gem_index", dict), mock.patch.object(rc.pob_facts, "skill", lambda name: None):
            self.assertEqual(rc.first_level("Unheard"), 0)

    def test_a_piece_bought_for_one_map_stage_only(self):
        wears = lambda line: {"items": [{"slot": "Belt", "name": "Mud Belt, Heavy", "lines": [line]}, {"slot": "Flask 1", "name": line, "lines": []}]}  # noqa: E731
        def said(*rows):
            out = bc.Findings()
            rc.bought_twice(list(rows), out)
            return [f["what"] for f in out]
        self.assertIn("Early to Late: Belt (Mud Belt)", said(("Early", 82, wears("+1")), ("Late", 90, wears("+2")))[0])
        self.assertEqual(said(("Early", 82, wears("^x8888FF+1")), ("Late", 90, wears("+1"))), [], "a colour isn't another item")
        self.assertEqual(said(("Maps", 90, wears("+1")), ("Low life", 90, wears("+2"))), [], "two versions of one stage")

    def test_points_that_a_later_stage_spends_better(self):
        def said(worth):
            on = mock.Mock(nodes={1: {"name": "Mud Mastery", "stats": []}, 2: {"name": "Loud", "stats": []}})
            on.offers.return_value, on.weakest.return_value, on.big.return_value = [[{2}]], ([(1.0, [1] * 10, 1)], [(worth, {2, 3, 4, 5})]), "Loud"
            with mock.patch.object(rc.tree_path, "view", lambda n: n):
                return self.said(lambda name, out: rc.late_payoff(on, {2}, name, out))
        self.assertEqual(said(5.0), [("late-payoff:1@l", "warn")])
        self.assertEqual(said(2.5), [], "6% is no reason to reorder a tree")


class NextLevels(unittest.TestCase):
    def test_each_weapon_sets_points_come_beside_the_others(self):
        S = ro.Step
        steps = [S("refund", 1, 2, ""), S("take", 2, 0, ""), S("later", 3, 0, ""), S("later", 4, 1, ""), S("later", 5, 2, ""), S("later", 6, 2, "")]
        with mock.patch.object(ro.build_stages, "points", lambda level: level):
            got = ro.to_come({1: (2, ""), 9: (0, "")}, steps, 2, 2)
        self.assertEqual({i: at for i, (_, at) in got.items()}, {3: 3, 4: 4, 5: 4, 6: 5})


class Piled(unittest.TestCase):
    """T-try-out-several-supports-tried-with-keep-into-one: an agent looped over --keep and never saw that it refused to overwrite."""

    def test_variants_that_add_go_on_top_of_each_other(self):
        adds = {"a": 10, "b": 20, "c": -5}
        with mock.patch.object(try_out, "needs", return_value={}), mock.patch.object(try_out.gear_search, "lacks", return_value=[]):
            m = lambda have: {"dps": 100 + sum(adds[x] for x in have) - 15 * ({"a", "b"} <= set(have)), "gone": Counter()}  # noqa: E731
            rows = [([x], m([x])) for x in adds]
            alone = try_out.piled(list(adds), rows, m([]), lambda plan, texts: [([*plan, x], m([*plan, x])) for x in texts])
            adds["a"] = 19
            rows = [([x], m([x])) for x in adds]
            both = try_out.piled(list(adds), rows, m([]), lambda plan, texts: [([*plan, x], m([*plan, x])) for x in texts])
        self.assertEqual([t for t, _, _ in alone], ["b"], "a adds nothing on top of b")
        self.assertEqual([(t, p) for t, p, _ in both], [("b", ["b"]), ("a", ["b", "a"])])


class HowItIsPlayed(unittest.TestCase):
    """What three readers said no to on a Rapid Shot build, 1 January 2027."""

    class Fake:
        """A PoB in which the lines in `works` move a number, and each passive gives its share of the damage."""
        def __init__(self, works=(), gives=None):
            self.works, self.gives = works, gives or {}

        def with_settings(self, inputs):
            return {"dps": 100.0 * (1 + dict(self.works).get(inputs["customMods"], 0)), "life": 1000}

        def eval(self, remove):
            return {"dps": 100.0 * (1 - sum(self.gives[i] for i in remove))}

    def said(self, check, *args):
        out = bc.Findings()
        check(*args, out)
        return [(f["id"].split("@")[0], f["level"], f["what"]) for f in out]

    def test_an_aura_shorter_than_the_distance_you_fight_from(self):
        lines = [{"from": "Turning", "line": "Enemies in your Presence have Exposure"}, {"from": "Ally", "line": "Allies in your Presence deal more Damage"},
                 {"from": "Blasphemy", "gem": True, "inside": ["Blasphemy", "Weakness"], "line": "Socketed Skills have +1 metre to base radius"},
                 {"from": "Weakness", "gem": True, "inside": ["Blasphemy", "Weakness"], "line": "Curse radius is 3 metres"}]
        at = lambda m: [{"var": "enemyDistance", "value": m * 10}]  # noqa: E731
        said = self.said(rc.short_aura, "L", lines, {"presence": 5.5}, at(5))
        self.assertEqual(said[0][:2], ("short-aura:reach", "warn"))
        self.assertIn("Blasphemy + Weakness reaches 4.0 m", said[0][2])
        self.assertNotIn("Turning", said[0][2])
        self.assertEqual(self.said(rc.short_aura, "L", lines, {"presence": 5.5}, at(4)), [])
        unsaid = self.said(rc.short_aura, "L", lines[:1], {"presence": 5.5}, [])[0][2]
        self.assertIn("doesn't say how far", unsaid)
        self.assertIn("write 19", unsaid, "PoB never writes its own 20, so a build played at 2 m could not say so")
        lines.append({"from": "Ritualistic Curse", "gem": True, "inside": ["Blasphemy", "Weakness"], "line": "Supported Skills have 57% increased Area of Effect"})
        self.assertEqual(self.said(rc.short_aura, "L", lines, {"presence": 5.5}, at(5)), [])

    def test_a_draft_is_asked_what_needs_no_other_stage(self):
        found = [{"id": i, "level": "warn", "reason": None} for i in ("no-recovery", "stage-gap:20", "slack-branches", "enablers")]
        self.assertEqual([f["id"] for f in rc.unsettled(found, rc.DRAFT)], ["no-recovery", "slack-branches"])

    def test_a_reason_for_empty_sockets_counts_only_where_a_reader_sees_it(self):
        found = [{"id": i, "level": "warn", "reason": "costs Spirit", "loadout": "x", "text": ""} for i in ("empty-support", "slack-branches")]
        for rules in (rc.STANDING, rc.DRAFT):
            self.assertEqual([f["id"] for f in rc.unsettled(found, rules)], ["empty-support"])

    def test_a_skill_that_all_but_roots_you_is_a_warning_at_every_stage(self):
        said = self.said(rc.slow_while_using, "L", "Rapid Shot", {"move": 1.959, "move_using": 0.09})
        self.assertEqual(said[0][:2], ("slow-while-using", "warn"))
        self.assertIn("9% of normal speed, about 0.7 m/s, while Rapid Shot is held", said[0][2])
        self.assertEqual(self.said(rc.slow_while_using, "L", "Ice Shards", {"move": 1.5, "move_using": 0.3})[0][1], "info")
        self.assertIn("you stand still", self.said(rc.slow_while_using, "L", "Slam", {"move": 1.5, "move_using": 0})[0][2])

    def test_notes_that_say_you_walk_and_not_how_slowly_fail(self):
        speeds = {"A": {"move": 1.5, "move_using": 0.3}, "B": {"move": 1.5, "move_using": 0.09}}
        said = self.said(rc.walks, speeds, "Hold it. You can walk while you fire, always.")
        self.assertEqual(said[0][1], "fail")
        self.assertIn("B: 9%", said[0][2])
        self.assertEqual(self.said(rc.walks, speeds, "You walk at 9% of normal speed while firing. You can't move while you cast."), [])
        self.assertEqual(self.said(rc.walks, {"A": {"move": 1.5, "move_using": 0.9}}, "You can walk while you fire."), [])

    def test_crit_passives_wait_for_their_chance_when_they_give_less(self):
        node = lambda i, *stats: {"id": i, "name": f"N{i}", "type": "Normal", "stats": list(stats)}  # noqa: E731
        bonus = [node(i, "15% increased Critical Damage Bonus") for i in (1, 2, 3)]
        pob, base = self.Fake({"10% increased Critical Hit Chance": 0.02, "10% increased Damage": 0.03}.items(), {1: 0.01, 2: 0.01, 3: 0.05}), {"dps": 100.0, "crit": 8.0}
        said = self.said(rc.crit_unpaid, pob, "L", {"nodes": bonus}, base)
        self.assertEqual(said[0][1], "warn")
        self.assertIn("2 of them give less: N1 1.0%, N2 1.0%", said[0][2])
        pays = self.Fake(pob.works, {1: 0.04, 2: 0.04, 3: 0.05})
        self.assertEqual(self.said(rc.crit_unpaid, pays, "L", {"nodes": bonus}, base)[0][1], "info")
        self.assertEqual(self.said(rc.crit_unpaid, pob, "L", {"nodes": bonus}, {**base, "crit": 60.0}), [])
        self.assertEqual(self.said(rc.crit_unpaid, pob, "L", {"nodes": [*bonus, node(4, "12% increased Critical Hit Chance")]}, base), [])

    def test_passives_kept_for_half_their_text_are_named_together(self):
        node = lambda name, *stats, type="Notable": {"id": 1, "name": name, "type": type, "stats": list(stats)}  # noqa: E731
        works, combo = "20% increased Damage", "8% increased Damage per Combo consumed"
        nodes = [node(f"Half {i}", works, combo) for i in range(3)]
        pob = self.Fake({works: 0.1}.items())
        said = self.said(rc.half_used, pob, "L", {"nodes": nodes})
        self.assertEqual((said[0][:2], "Half 2" in said[0][2]), (("half-used", "warn"), True))
        self.assertEqual(self.said(rc.half_used, pob, "L", {"nodes": nodes[:2]})[0][1], "info")
        self.assertEqual(self.said(rc.half_used, self.Fake({works: 0.1, combo: 0.1}.items()), "L", {"nodes": nodes}), [])
        self.assertEqual(self.said(rc.half_used, pob, "L", {"nodes": [node("Whole", combo, combo)]}), [])     # idle as a whole is another check's

    def test_gear_that_fits_only_late_in_its_stage(self):
        self.assertEqual(rc.wear_levels({"Boots": "Rarity: RARE\nX\nLevelReq: 78\nImplicits: 0", "Ring 1": "Rarity: RARE"}), {"Boots": 78})
        said = self.said(rc.late_gear, [("Levels 60-80 (lvl 80)", 80, {"Boots": 80, "Gloves": 78, "Belt": 60})])
        self.assertIn("Gloves (level 78), Boots (level 80)", said[0][2])
        self.assertNotIn("Belt", said[0][2])
        self.assertEqual(self.said(rc.late_gear, [("Levels 60-80 (lvl 80)", 80, {"Boots": 80, "Belt": 60})]), [])
        self.assertEqual(self.said(rc.late_gear, [("Tiers 1-5 (lvl 82)", 82, {"Boots": 82, "Gloves": 82})]), [])

    def test_a_reader_gets_none_of_them_unanswered(self):
        self.assertTrue({"slow-while-using", "crit-unpaid", "half-used", "late-gear"} <= rc.STANDING)


class Owned(unittest.TestCase):
    WAS = {"dps": 100.0, "ehp": 1000.0, "move": 1.0, "fire_res": 75, "cold_res": 20, "lightning_res": 75, "chaos_res": 0, "rarity": 0, "str": 50, "dex": 50, "int": 50, "req_str": 40, "req_dex": 0, "req_int": 0,
           "spirit_unreserved": 0, "mana_regen": 10.0, "mana_leech": 0.0, "mana_cost_ps": 0.0, "life_regen": 0.0, "life_leech": 0.0, "life_cost_ps": 0.0, "life": 1000.0, "mana": 100.0, "es": 0.0, "mana_unreserved": 100.0}

    def find(self, changed, level=40, needs=0, line="", nodes=()):
        class Fake:
            def read_item(self, raw):
                return {"raw": f"LevelReq: {needs}"}

            def swap(self, items, attributes=()):
                if isinstance(changed, str):
                    raise ob.PobError(changed)
                m = {**Owned.WAS, **changed}
                for t in attributes:
                    m["str"], m["dex"] = m["str"] + 5, m["dex"] - 5
                    self.turns = len(attributes)
                return m
        item = {"id": "a", "name": "Blackbraid", "base": "Fur Plate", "item_class": "Body Armours", "rarity": "unique", "pob": "Blackbraid", "worn_by": "", "source": "copied"}
        worn = {"slot": "Body Armour", "name": "Tabula Rasa, Garment", "type": "Body Armour", "lines": [line]}
        with mock.patch.object(ob.owned, "everything", return_value=[item]), mock.patch.object(ob.owned, "slots", return_value=["Body Armour"]), \
                mock.patch.object(ob.upgrades, "class_of", return_value="Body Armours"), mock.patch.object(ob, "keystone_names", return_value=frozenset({"Giant's Blood"})):
            return [b.slot for b in ob.find(Fake(), {"base": self.WAS, "context": {"level": level}}, {"items": [worn], "nodes": nodes})]

    def test_a_played_build_says_what_it_replaces_at_its_next_stage(self):
        """A map gear plan started from new pieces although the character wore a good amulet and ring (2026-12-30)."""
        piece = lambda slot, i, by="someone": ob.Better(slot, {"id": i, "name": i, "base": "b", "worn_by": by, "source": "worn"}, "new", -0.1, -0.1, -0.02, [])  # noqa: E731
        tried = [("40", 40, [piece("Belt", "early")]), ("80", 80, [piece("Ring 1", "band"), piece("Ring 2", "band"), piece("Amulet", "charm"), piece("Belt", "sash", "a friend")]), ("90", 90, [piece("Belt", "late")])]
        said = {}
        out = mock.Mock(add=lambda name, level, where, what, *a: said.update({name: (where, what)}))
        for cls, builds in (("Warrior, Titan", [{"id": "x", "cls": "Warrior, Titan"}]), ("", [])):
            said.clear()
            with mock.patch.object(rc.builds, "of", return_value="x"), mock.patch.object(rc.builds, "playing", return_value=builds), \
                    mock.patch.object(rc.characters, "of_class", return_value={"name": "someone", "level": 61}), mock.patch.object(rc.characters, "starting_point", return_value=("read long ago", False)):
                rc.played(Path("x.xml"), tried, out)
            if not cls:
                self.assertEqual(said, {}, "nobody plays it")
                continue
            where, what = said["worn-replaced"]
            self.assertEqual((where, what.count("band"), "charm" in what, "sash" in what), ("80", 1, True, False))
            self.assertIn("read long ago", said["character"][1])

    def test_a_weapon_that_gives_the_main_skill_stays(self):
        """The check of a build around such a weapon stopped with an error (2027-01-01)."""
        self.assertEqual(self.find("this takes the main skill Mudball out of the build"), [])
        with self.assertRaises(ob.PobError):
            self.find("anything else")

    def test_attribute_passives_turn_for_a_heavier_piece(self):
        """Wide Slam Titan, level 60: a second hammer it owned was +34% damage, and only lacked Strength."""
        paths = [{"id": n, "name": "Dexterity", "attribute": True, "weapon_set": 0} for n in range(4)]
        twice = {"ehp": 2000.0, "req_str": 60}
        self.assertEqual(self.find(twice), [])
        self.assertEqual(self.find(twice, nodes=paths), ["Body Armour"])
        self.assertEqual(self.find(twice, nodes=paths[:1]), [], "one passive isn't enough")
        self.assertEqual(self.find({**twice, "req_dex": 48}, nodes=paths), [], "the other attribute is needed too")

    def test_what_counts_as_better(self):
        twice = {"ehp": 2000.0}
        self.assertEqual(self.find(twice), ["Body Armour"])
        self.assertEqual(self.find({"ehp": 1100.0}), [], "a near tie is no fault")
        self.assertEqual(self.find(twice, needs=50), [], "it can't be worn yet")
        self.assertEqual(self.find({**twice, "fire_res": 60}), [], "it takes a resistance under the cap")
        self.assertEqual(self.find({**twice, "cold_res": 10}), ["Body Armour"], "one that was not capped may fall")
        self.assertEqual(self.find({**twice, "str": 30}), [], "gear loses its Strength")
        self.assertEqual(self.find(twice, line="^x8888FFGiant's Blood"), [], "the worn one gives a keystone")

    def test_a_jewel_with_a_radius_is_not_judged_line_by_line(self):
        """A build with one stopped the whole build check (2026-12-30)."""
        import inspect
        self.assertIn("a jewel with a radius", inspect.getsource(rc.idle_lines))
        self.assertIn("a jewel with a radius changes the tree", (Path(rc.__file__).parent / "pob/server.lua").read_text(encoding="utf-8"), "the words the check waits for")


class DearRunes(unittest.TestCase):
    def test_a_legacy_rune_costs_its_unique_and_the_rune_that_makes_it(self):
        """A delivered plan had left about 220 div out: nobody sells these, so no price was saved."""
        when = {"time": datetime(2027, 1, 1), "key": ""}
        price = {"runes/aldur's legacy": 220.0, "unique-armours/northpaw": 0.5, "runes/perfect iron rune": 1.5}
        book = SimpleNamespace(rows={k: {**when, "key": k} for k in price}, price=price.get)
        self.assertEqual(rc.obtainable.rune_price(book, "Legacy of Northpaw")[0], 220.5)
        self.assertEqual(rc.obtainable.rune_price(book, "Perfect Iron Rune")[0], 1.5)
        self.assertIsNone(rc.obtainable.rune_price(book, "Legacy of Trampletoe"), "its unique has no price")

    def test_a_dear_rune_that_a_cheap_one_matches_is_named(self):
        cost = {"Legacy of Wanderlust": (220.0, "x"), "Perfect Iron Rune": (1.5, "x"), "Perfect Body Rune": (40.0, "x")}
        pob = mock.Mock(unread=lambda: [], socket_item=lambda raw, runes: {"raw": runes[0]}, swap_all=lambda changes: [dict(base) for _ in changes])
        base = {"dps": 1e6, "ehp": 2e4, "move": 1.0}
        said = []
        with mock.patch.object(rc.obtainable, "rune_price", lambda book, n: cost.get(n)), mock.patch.object(rc.res_runes, "keeps", lambda m, b: True), mock.patch.object(rc.prices, "Book"):
            for rune in ("Legacy of Wanderlust", "Perfect Iron Rune"):
                rc.dear_runes(pob, "End", {"Boots": f"Rarity: RARE\nMud\nRough Greaves\nItem Level: 82\nRune: {rune}\nImplicits: 0"}, base, 90, SimpleNamespace(add=lambda *a: said.append(a)))
        self.assertEqual(len(said), 1)
        self.assertIn("Legacy of Wanderlust", said[0][3])
        self.assertIn("> Perfect Iron Rune (1.5 div)", said[0][3])


if __name__ == "__main__":
    unittest.main()
