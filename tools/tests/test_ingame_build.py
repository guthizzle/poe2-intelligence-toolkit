#!/usr/bin/env python3
"""Tests that a build gets one in-game planner file with every stage in it (ingame_build.py), on made-up builds.
Needs PoB: tools/pob_headless.py setup."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import ingame_build as ib  # noqa: E402
import make_build as mb  # noqa: E402

GEM = "Metadata/Items/Gems/"


def gem(name, *links, text="Level 5"):
    return {"id": GEM + name, "additional_text": text, "support_skills": [GEM + s for s in links]}


def item(slot, text, level=1, **more):
    return {"inventory_id": slot, "slot_x": 0, "additional_text": text, "needs": level, "rarity": "UNIQUE", **more}


def socketed(*groups, granted=()):
    """What PoB hands over for these socket groups: (label, [(gem, holds others)], supports)."""
    return {"granted": granted, "plan": {"skills": [gem(gems[0][0], *links) for _, gems, links in groups]},
            "groups": [{"label": label, "gems": [{"id": GEM + n, "name": n, "holds": holds} for n, holds in gems]} for label, gems, _ in groups]}


def spans(entries, key="additional_text"):
    return [(e[key], *e["level_interval"]) for e in entries]


class Names(unittest.TestCase):
    def test_one_file_a_build(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("Toad.build", "Toad - Acts 1-2.build", "Toadstool.build", "Other.build"):
                (Path(d) / n).touch()
            self.assertEqual(ib.base_name("x/Toad - dev.xml"), "Toad")
            self.assertEqual([p.name for p in ib.rivals(Path(d), "Toad", Path(d) / "Toad.build")], ["Toad - Acts 1-2.build"])


class AttributeTexts(unittest.TestCase):
    def test_a_file_made_again_does_not_repeat_the_choice(self):
        kept = {"s1": {"additional_text": "Allocate Strength. Your point for it comes at level 20"}}
        same = ib.attribute_texts([(1, {"s1": {"additional_text": "Allocate Strength"}})], kept)
        self.assertNotIn("change it", same["s1"])
        other = ib.attribute_texts([(66, {"s1": {"additional_text": "Allocate Dexterity"}})], kept)
        self.assertTrue(other["s1"].endswith("From level 66: change it to Dexterity"))


class Gems(unittest.TestCase):
    def test_supports_change_with_the_stage_and_a_new_gem_shows_early(self):
        out = ib.merge_gems([], [(1, [gem("Spark", "A", "B")]), (30, [gem("Spark", "B", "C", text="Level 9"), gem("Comet")]), (60, [gem("Comet")])], 1)
        spark, comet = out
        self.assertEqual(spark["level_interval"], [1, 59])
        self.assertEqual(spans(spark["support_skills"], "id"), [(GEM + "A", 1, 29), (GEM + "B", 1, 59), (GEM + "C", 30, 59)])
        self.assertEqual(spark["additional_text"], "Level 5\nlevel 30: Level 9")
        self.assertEqual(comet["level_interval"], [30 - ib.EARLY, 100])
        self.assertEqual(comet["additional_text"], "Use from level 30.\nlevel 30: Level 5")  # the same level isn't said twice

    def test_the_meta_gem_holds_the_skill_whichever_comes_first(self):
        for gems in ([("Leap Slam", False), ("Totem", True)], [("Totem", True), ("Leap Slam", False)]):
            totem, slam = ib.stage_gems(socketed(("", gems, ["A"])))
            self.assertEqual((ib.gem_name(totem["id"]), totem["support_skills"], ib.gem_name(slam["id"])), ("Totem", [GEM + "A"], "Leap Slam"))
            self.assertIn("Socket Leap Slam and these supports into Totem", totem["additional_text"])
            self.assertIn("Goes in Totem", slam["additional_text"])

    def test_every_copy_of_a_gem_stays_with_its_own_supports(self):
        first = ib.stage_gems(socketed(("for maps", [("Bolt", False)], ["Wide"]), ("for bosses", [("Bolt", False)], ["Narrow"]),
                                       ("", [("Totem", True), ("Bolt", False)], []), ("", [("Bolt", False)], ["Wide"])))
        self.assertEqual([(ib.gem_name(g["id"]), g["additional_text"]) for g in first],
                         [("Bolt", "Level 5 (for maps)"), ("Bolt", "Level 5 (for bosses)"), ("Totem", "Socket Bolt and these supports into Totem"),
                          ("Bolt", "Goes in Totem, not its own socket")])
        later = ib.stage_gems(socketed(("", [("Bolt", False)], ["Narrow", "New"]), ("", [("Bolt", False)], ["Wide"])))
        out = ib.merge_gems([], [(1, first[:2]), (30, later)], 1)
        self.assertEqual([sorted(spans(g["support_skills"], "id")) for g in out],
                         [[(GEM + "Wide", 1, 100)], [(GEM + "Narrow", 1, 100), (GEM + "New", 30, 100)]])

    def test_a_kept_file_ends_where_the_new_stages_start(self):
        kept = [{"id": GEM + "Spark", "additional_text": "by hand", "level_interval": [1, 100], "support_skills": [GEM + "A"]},
                {"id": GEM + "Late", "level_interval": [95, 100]}]
        out = ib.merge_gems(kept, [(90, [gem("Spark", "A")])], 90)
        self.assertEqual(spans(out, "id"), [(GEM + "Spark", 1, 100)])
        self.assertEqual(spans(out[0]["support_skills"], "id"), [(GEM + "A", 1, 100)])
        self.assertTrue(out[0]["additional_text"].startswith("by hand\n"))


class Ascendancy(unittest.TestCase):
    """A made-up road: no main tree, three pairs of ascendancy points."""

    def levels(self, **more):
        road = ib.Road.__new__(ib.Road)
        ids = {f"A{n}": n for n in range(6)}
        road.ids, road.final, road.order, road.free, road.asc = ids, {s: {} for s in ids}, [], [], list(ids)
        road.nodes = {n: {} for n in ids.values()}
        road.steps_in_ascendancy, road.costless = lambda: {n: n for n in range(6)}, lambda s: False
        return [road.levels(dict.fromkeys(ids, 15), {}, **more)[s] for s in ids]

    def test_points_come_two_at_a_time(self):
        self.assertEqual(self.levels(), [20, 20, 36, 36, 55, 55])

    def test_a_boosted_run_has_them_all_at_once(self):
        self.assertEqual(self.levels(ascended=20), [20] * 6)

    def test_a_jewel_is_told_at_its_socket(self):
        raw = "Rarity: RARE\nSearched\nEmerald\nItem Level: 82\nImplicits: 0\n{fractured}15% increased Damage\n10% increased Speed"
        self.assertEqual(ib.jewels_in({"Jewel 2009": raw, "Ring 1": raw, "Jewel 7": "Rarity: UNIQUE\nHeart\nRuby\nImplicits: 0\n+1 to Life"}),
                         {2009: "Jewel: Emerald. 15% increased Damage, 10% increased Speed", 7: "Jewel: Heart. +1 to Life"})

    def test_a_socket_says_each_jewel_and_from_when(self):
        """The finished build's dear jewel stood at the socket from the level it opened, where that stage wears a cheap one."""
        self.assertEqual(ib.jewel_words([(61, None), (83, "Jewel: Sapphire"), (86, "Jewel: Sapphire"), (91, "Jewel: Prism")]), "Jewel: Sapphire. From level 91: Jewel: Prism")
        self.assertIsNone(ib.jewel_words([(1, None)]))

    def test_what_is_told_to_wait_comes_later_and_a_wrong_name_is_said(self):
        nodes = {0: {"stringId": "start"}, 1: {"stringId": "K", "name": "Eldritch Battery", "isKeystone": True}} | {i: {"stringId": f"P{i}", "isNotable": True} for i in range(2, 60)}
        road = ib.Road.__new__(ib.Road)
        road.nodes, road.ids, road.free, road.asc, road.wait = nodes, {n["stringId"]: i for i, n in nodes.items()}, [], [], {"eldritch battery": 30}
        road.final, road.have, road.order = {s: {} for s in road.ids}, {0}, []
        road.main, road.graph = nodes.keys() - {0}, {0: {1, 2}, 1: {0}, 2: {0, 3}, **{i: {i - 1, i + 1} & nodes.keys() for i in range(3, 60)}}
        road.reach(set(road.main))
        self.assertEqual(road.levels(dict.fromkeys(road.ids, 1), {}, ahead=0)["K"], 30)
        plan = {"inventory_slots": [item("Helm1", "{<b>{Mind of the Council\nDeath Mask}}", 60)], "passives": [{"id": "K"}]}
        self.assertEqual(ib.told_to_wait({"Mind of the Council": 65, "Eldritch Battery": 30, "Nothing": 9}, [plan], nodes), ["Nothing"])
        self.assertEqual(ib.needs(plan["inventory_slots"][0]), 65)

    def test_points_an_ascendancy_passive_grants_come_with_it(self):
        """A level 97 build with one showed its last passive at level 98."""
        self.assertEqual(ib.level_for(ib.points_at(97) + 1, 0), 98)
        self.assertEqual(ib.level_for(ib.points_at(97) + 1, 0, ((36, 1),)), 97)
        self.assertEqual(ib.level_for(ib.points_at(30), 0, ((36, 1),)), 30)
        road = ib.Road.__new__(ib.Road)
        road.asc, road.ids, road.nodes = ["A", "B"], {"A": 1, "B": 2}, {1: {"stats": {1: "Grants 4 Passive Skill Point"}}, 2: {"stats": {1: "20% increased Damage"}}}
        self.assertEqual(road.granted({"A": 36, "B": 55}), ((36, 4),))

    def test_a_passive_waits_for_the_one_that_opens_it(self):
        """The planner showed passives The Unseen Path opens at levels 14 to 18, and the notable itself at 20."""
        nodes = {0: {"stringId": "start"}, 90: {"stringId": "opener", "ascendancyName": "Oracle", "connections": {1: 91}},
                 91: {"stringId": "gate", "ascendancyName": "Oracle", "isAscendancyStart": True}, 1: {"stringId": "shut", "isNotable": True, "unlockConstraint": {"nodes": {1: 90}}}}
        nodes |= {i: {"stringId": f"P{i}"} for i in range(2, 40)}
        road = ib.Road.__new__(ib.Road)
        road.nodes, road.ids, road.free, road.asc = nodes, {n["stringId"]: i for i, n in nodes.items()}, [], ["gate", "opener"]
        road.wait = {}
        road.final, road.have, road.order = {s: {} for s in road.ids}, {0}, []
        road.main, road.graph = nodes.keys() - {0, 90, 91}, {0: {1, 2}, 1: {0}, 2: {0, 3}, **{i: {i - 1, i + 1} & nodes.keys() for i in range(3, 40)}}
        road.reach(set(road.main))
        self.assertEqual((len(road.order), len(set(road.order))), (39, 39))
        self.assertGreaterEqual(road.order.index(1), ib.points_at(20))
        shown = road.levels(dict.fromkeys(road.final, 1), {})
        self.assertGreaterEqual(shown["shut"], shown["opener"])
        self.assertLess(shown["P2"], 20)


class Gear(unittest.TestCase):
    def test_an_item_waits_until_it_can_be_worn(self):
        out = ib.merge_items([], [(1, [item("Helm1", "cap")]), (30, [item("Helm1", "crown", 40)]), (60, [item("Helm1", "crown", 40)])], 1)
        self.assertEqual(spans(out), [("cap", 1, 39), ("crown", 40, 100)])

    def test_a_slot_the_next_stage_leaves_empty_ends(self):
        out = ib.merge_items([], [(1, [item("Offhand1", "focus")]), (30, [])], 1)
        self.assertEqual(spans(out), [("focus", 1, 29)])

    def test_a_rare_asks_for_its_modifiers_level(self):
        self.assertEqual(ib.needs(item("Ring1", "", 10, rarity="RARE", item_level=80)), 64)
        self.assertEqual(ib.needs(item("Ring1", "", 10, item_level=80)), 10)


    def test_a_planned_rare_goes_by_its_lines_not_by_item_level_82(self):
        raw = "Rarity: RARE\nSearched\nRawhide Belt\nItem Level: 82\nImplicits: 0\n+13% to Cold Resistance\n+13% to Fire Resistance"
        self.assertLess(ib.needs(item("Belt1", "", 1, rarity="RARE", item_level=82, raw=raw)), 20)
        self.assertEqual(ib.needs(item("Belt1", "", 1, rarity="RARE", item_level=82, raw="nothing known")), 65)

    def test_a_level_the_item_says_itself_counts(self):
        self.assertEqual(ib.needs(item("Ring1", "", 52, rarity="RARE", item_level=80, level_said=True)), 52)

    def test_a_charm_waits_for_the_belts_slot(self):
        belt, better = item("Belt1", "rope", charms=1), item("Belt1", "chain", 50, charms=2)
        charms = [{**item("Flask1", "ruby"), "slot_x": 2}, {**item("Flask1", "stone"), "slot_x": 3}]
        out = ib.merge_items([], [(1, [belt, charms[0]]), (41, [better, *charms])], 1)
        self.assertEqual({s for s in spans(out) if s[0] in ("ruby", "stone")}, {("ruby", 1, 100), ("stone", 50, 100)})
        self.assertFalse(any("charms" in e for e in out))


class Levels(unittest.TestCase):
    NEEDS = [0, 3, 6, 10, 14, 18, 22, 26, 31, 36, 41, 46, 52, 58, 64, 66, 72, 78, 84, 90]

    def test_a_gem_level_waits_for_the_character(self):
        self.assertEqual(ib.grown("Level 14, 20% Quality", self.NEEDS, 41), "Level 11, 20% Quality. Then level 12 at 46, 13 at 52, 14 at 58")
        self.assertEqual(ib.grown("Level 11", self.NEEDS, 41), "Level 11")
        self.assertEqual(ib.grown("Goes in Totem", self.NEEDS, 1), "Goes in Totem")

    def test_a_gem_of_a_high_tier_starts_when_it_exists(self):
        gem = {"id": "x/Hammer", "additional_text": "Level 14", "levels": self.NEEDS, "tier": 13}
        out = ib.merge_gems([], [(1, []), (41, [gem])], 1)[0]
        self.assertEqual(out["level_interval"], [52 - ib.EARLY, 100])
        self.assertIn("Use from level 52", out["additional_text"])
        self.assertIn("Level 13. Then level 14 at 58", out["additional_text"])

    def test_an_old_buff_stays_until_the_new_one_can_be_used(self):
        # Wind Dancer ended at 50 and Trinity came at 52: nothing used that Spirit in between (2027-01-01)
        old, small = {"id": "x/WindDancer", "spirit": 30, "support_skills": [{"id": "x/A"}]}, {"id": "x/Attrition", "spirit": 60}
        new = {"id": "x/SkillGemTimeOfNeed", "additional_text": "Level 14", "levels": self.NEEDS, "tier": 13, "spirit": 50}
        dancer, attrition, need = ib.merge_gems([], [(1, [old, small]), (41, [new])], 1)
        self.assertEqual(dancer["level_interval"], [1, 51])
        self.assertEqual(dancer["support_skills"][0]["level_interval"], [1, 51])
        self.assertIn("Keep it until Time Of Need can be used at level 52", dancer["additional_text"])
        self.assertEqual(attrition["level_interval"], [1, 40], "it takes more Spirit than the new one, so it may not fit")
        self.assertEqual(need["level_interval"], [52 - ib.EARLY, 100])

    def test_it_says_where_the_buffs_come_before_their_spirit(self):
        build = {"skills": [{"id": "x/Trinity", "spirit": 100, "level_interval": [41, 100], "additional_text": "Level 14"}],
                 "inventory_slots": [{"inventory_id": "Helm1", "level_interval": [1, 59], "additional_text": "Hat"}, {"inventory_id": "Helm1", "level_interval": [60, 100], "additional_text": "Crown +50 to Spirit"}]}
        said, = ib.short_of_spirit(build, [(1, 0.0), (41, 10.0)])
        self.assertIn("from level 41 about 40 Spirit is missing, until level 60", said)
        self.assertEqual(ib.short_of_spirit(build, [(1, 0.0), (41, 50.0)]), [])

    def test_a_passive_that_changes_its_weapon_set_is_two_entries(self):
        rows, told = ib.moved([("a", {"id": "a", "weapon_set": 0}, 30, 100), ("b", {"id": "b"}, 5, 100)], [(20, {"a": 2, "b": 0}), (41, {"a": 0, "b": 0})], {"a": "Haste"})
        self.assertEqual([(s, p.get("weapon_set"), lo, hi) for s, p, lo, hi in rows], [("b", None, 5, 100), ("a", 2, 30, 40), ("a", None, 41, 100)])
        self.assertEqual(told, [(41, "Haste to a normal point")])


class WholeFile(unittest.TestCase):
    """Two stages of the example build, through PoB. It wears next to nothing, so the gear check has something to find."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = Path(tmp.name)
        cls.dev = cls.dir / "Made Up - dev.xml"
        plan = copy.deepcopy(mb.EXAMPLE)
        early = plan["loadouts"][0]
        early.update(name="Campaign (lvl 20)", passives=["Mana Blessing"], items={}, skills=[{"gems": ["Spark"], "level": 5, "full_dps": True}])
        late = copy.deepcopy(mb.EXAMPLE["loadouts"][0])
        late.update(name="Endgame (lvl 90)", passives=["Mana Blessing", "Raw Power", "Tempest Caller"])
        plan["loadouts"] = [early, late]
        mb.make(plan, cls.dev)
        cls.stages = [(1, "Campaign (lvl 20)", False), (40, "Endgame (lvl 90)", False)]

    def make(self, stages=None, **more):
        measure = ib.measure
        with mock.patch.object(ib, "measure", lambda *a: (measure(*a)[0], [])):
            return ib.make(self.dev, stages or self.stages, "Made Up", **more)[0]

    def test_the_stages_are_in_it_and_every_passive_joins(self):
        build = self.make()
        names = [ib.gem_name(g["id"]) for g in build["skills"]]
        self.assertEqual(names, ["SkillGemSpark"])  # the storm comes from the tree, so there is no gem to socket
        self.assertEqual([ib.gem_name(s["id"]) for s in build["skills"][0]["support_skills"]], ["SupportGemControlledDestruction"])
        self.assertEqual(build["skills"][0]["support_skills"][0]["level_interval"], [40, 100])
        self.assertEqual({i["inventory_id"] for i in build["inventory_slots"]}, {"Weapon1", "Belt1"})
        self.assertEqual({p["level_interval"][1] for p in build["passives"]}, {100})

    def test_a_skill_a_passive_gives_needs_no_gem_and_waits_for_it(self):
        gems = ib.stage_gems({"plan": {"skills": [{"id": "x/Exsanguinate", "support_skills": [{"id": "x/Rage"}]}]}, "groups": [{"gems": [{"id": "x/Exsanguinate", "name": "Exsanguinate"}]}],
                              "granted": [], "given": [{"id": "x/Exsanguinate", "by": "Blood Barbs", "node": 5}], "begins": {"x/Exsanguinate": 36}})
        entry, = ib.merge_gems([], [(1, gems)], 1)
        self.assertEqual(entry["level_interval"][0], 36)
        self.assertIn("Blood Barbs gives this skill: no gem needed", entry["additional_text"])

    def test_carrying_on_from_the_file_changes_nothing_it_had(self):
        before = self.make()
        after = self.make([self.stages[1]], keep=before)
        self.assertEqual({p["id"]: p["level_interval"] for p in after["passives"]}, {p["id"]: p["level_interval"] for p in before["passives"]})
        self.assertEqual(after["inventory_slots"], before["inventory_slots"])

    def test_a_stage_that_leaves_the_road_is_refused(self):
        with self.assertRaisesRegex(ib.BadPlan, "no respec plans.*--respec .40="):
            self.make([(1, "Endgame (lvl 90)", False), (40, "Campaign (lvl 20)", False)])

    def test_a_planned_respec_ends_the_passives_it_gives_back(self):
        order = [(1, "Endgame (lvl 90)", False), (40, "Campaign (lvl 20)", False)]
        level = {p["id"]: p["level_interval"] for p in self.make(order, respecs={40: None})["passives"]}
        early, late = ({p["id"] for p in self.make([(1, t, False)])["passives"]} for t in ("Campaign (lvl 20)", "Endgame (lvl 90)"))
        self.assertEqual({s for s, (_, hi) in level.items() if hi == 39}, {s for s in late - early if s in level})
        self.assertTrue(any(hi == 39 for _, hi in level.values()))
        self.assertEqual({s for s, (_, hi) in level.items() if hi == 100}, early)
        with self.assertRaisesRegex(ib.BadPlan, "Tempest Caller"):
            self.make(order, respecs={40: ["Raw Power"]})
        with self.assertRaisesRegex(ib.BadPlan, "comes where"):
            self.make(respecs={60: None})

    def test_a_respec_after_a_kept_file_keeps_what_the_file_had_until_then(self):
        before = self.make([(1, "Endgame (lvl 90)", False)])
        after = self.make([(40, "Campaign (lvl 20)", False)], keep=before, respecs={40: None})
        was, now = ({p["id"]: p["level_interval"] for p in b["passives"]} for b in (before, after))
        gone = {s for s, (_, hi) in now.items() if hi == 39}
        self.assertTrue(gone)
        self.assertEqual({s: now[s][0] for s in gone}, {s: was[s][0] for s in gone})

    def test_the_whole_finished_build_shows_from_a_level_on(self):
        plain, build = self.make(), self.make(show_all_from=3)
        late = {p["id"]: p["level_interval"][0] for p in plain["passives"] if p["level_interval"][0] > 3}
        now = {p["id"]: p for p in build["passives"]}
        self.assertTrue(late)
        self.assertEqual({now[s]["level_interval"][0] for s in late}, {3})
        order = [now[s]["additional_text"] for s in now if "Next points" in now[s].get("additional_text", "")]
        self.assertTrue(any("number 1 of" in x for x in order))
        self.assertEqual(len({x.split("number ")[1].split(" ")[0] for x in order}), len(order))
        starts = lambda b: {i["level_interval"][0] for i in b["inventory_slots"]}  # noqa: E731
        self.assertEqual({x for x in starts(build) if x > 40}, {x for x in starts(plain) if x > 40}, "a piece waits until it can be worn")
        self.assertNotIn(40, starts(build))
        with self.assertRaisesRegex(ib.BadPlan, "has not begun"):
            self.make([(1, "Campaign (lvl 20)", False), (30, "Endgame (lvl 90)", True), (40, "Endgame (lvl 90)", False)], show_all_from=25)

    def test_a_first_stage_can_be_gear_only(self):
        build = self.make([(1, "Campaign (lvl 20)", True), (40, "Endgame (lvl 90)", False)])
        plain = self.make([(1, "Endgame (lvl 90)", False)])
        self.assertEqual({p["id"]: p["level_interval"] for p in build["passives"]}, {p["id"]: p["level_interval"] for p in plain["passives"]})

    def test_gear_that_leaves_a_resistance_low_is_refused(self):
        with self.assertRaisesRegex(ib.BadPlan, "resistance"):
            ib.make(self.dev, self.stages, "Made Up")

    def test_a_campaign_stage_may_stay_low_only_where_a_reason_is_written(self):
        """T-ingame-build-refuses-campaign-stages-under-75-resi: four agents wrapped the tool to get past this."""
        low = {"fire_res": 40, "cold_res": 75, "lightning_res": 75, "chaos_res": 0, "dps": 1, "ehp": 1}
        reasons = ib.receipt.reasons_file(self.dev)
        self.addCleanup(reasons.unlink, missing_ok=True)

        def at(level: int, why: dict) -> str:
            reasons.write_text(json.dumps(why), encoding="utf-8")
            with mock.patch.object(ib, "measure", lambda pob, road, starts, lv, title: (low, ["fire resistance 40%"] if "Campaign" in title else [])), \
                    mock.patch.object(ib, "level_in", lambda title: level):
                try:
                    return "; ".join(ib.make(self.dev, self.stages, "Made Up")[1])
                except ib.BadPlan as e:
                    return f"refused {e}"
        for ident in ("resistance:fire", "resistance:fire@campaign-lvl-20"):
            said = at(20, {ident: "a campaign run"})
            self.assertIn("reasons file", said)
            self.assertIn("at its first level, 1: 1 DPS", said)
        for level, why in ((20, {}), (20, {"resistance:cold": "x"}), (20, {"resistance:fire@endgame-lvl-90": "x"}), (70, {"resistance:fire": "x"})):
            with self.subTest(level=level, why=why):
                self.assertTrue(at(level, why).startswith("refused"))

    def test_a_second_file_is_not_written(self):
        (self.dir / "Made Up - Campaign.build").touch()
        self.addCleanup((self.dir / "Made Up - Campaign.build").unlink)
        out, said = self.dir / "Made Up.build", io.StringIO()
        with mock.patch.object(sys, "argv", ["x", str(self.dev), "-o", str(out), "--stage", "1=Endgame (lvl 90)"]), contextlib.redirect_stderr(said):
            self.assertEqual(ib.main(), 1)
        self.assertIn("one planner file", said.getvalue())
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
