#!/usr/bin/env python3
"""Tests for tools/quick_build.py on a made-up build: what a draft leaves out, ascendancies, idle passives, and that a search never makes it worse.
Needs PoB: tools/pob_headless.py setup. The long searches themselves have their own tests."""
import contextlib
import copy
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import aims  # noqa: E402
import make_build  # noqa: E402
import quick_build as qb  # noqa: E402
import try_out  # noqa: E402

NAME = "Endgame (lvl 92)"


def plan():
    p = copy.deepcopy(make_build.EXAMPLE)
    p["loadouts"][0] |= {"name": NAME}
    p["loadouts"][0] = {"custom": {}, "jewels": {}, **p["loadouts"][0]}
    return p


class Parts(unittest.TestCase):
    def test_a_build_left_out_lends_nothing_at_the_level_asked_for(self):
        """The search asks for the lenders with a level; leaving a build out crashed there once."""
        asked = []

        def run(_, __):
            asked.extend(qb.skill_test.donors(90))
            return [], []

        a = SimpleNamespace(out=Path("/none/such.xml"), skill="Eviscerate", inside=None, ascendancy="", without="TITAN", donor=None, loadout=None, stages=None)
        with mock.patch.object(qb.skill_test, "donors", lambda at=0: [(Path("wide-titan.xml"), at), (Path("ice-deadeye.xml"), at)]), \
                mock.patch.object(qb.skill_test, "run", run), self.assertRaises(qb.CantBuild):
            qb.draft(a, Path("/none"))
        self.assertEqual(asked, [(Path("ice-deadeye.xml"), 90)])

    def test_the_owners_least_life_counts_at_endgame_only(self):
        with mock.patch.object(qb.builds, "least", lambda what: 40000.0):
            self.assertEqual([qb.least_life(97), qb.least_life(60)], [40000, qb.NEED["life"]])
        with mock.patch.object(qb.builds, "least", lambda what: None):
            self.assertEqual(qb.least_life(97), qb.NEED["life"])

    def test_a_passive_with_a_choice_gets_the_best_one(self):
        """Left open, PoB counts Far Shot and Point Blank both: 2.51M that is 1.57M."""
        node = next(i for i, n in qb.make_build.tree_data()["nodes"].items() if isinstance(n, dict) and n.get("name") == "Projectile Proximity Specialisation")
        w = mock.Mock(picked={}, score=lambda m: m["v"], measure=lambda plans: [{"v": 5 if "Point Blank" in p["loadouts"][0]["passives"] else 3} for p in plans])
        plan, m, made = qb.Work.decided(w, {"loadouts": [{"passives": ["Resonance", node]}]})
        self.assertEqual((plan["loadouts"][0]["passives"], m, made, w.picked), (["Resonance", "Point Blank"], {"v": 5}, ["Point Blank"], {"Point Blank": node}))

    def test_only_what_reserves_spirit_is_a_buff(self):
        self.assertEqual([qb.is_buff(n) for n in ("Herald of Ash", "Berserk", "Blink", "Cast on Critical", "Ice Shot", "no such gem")],
                         [True, True, False, False, False, False])

    def test_what_the_game_no_longer_has_stops_a_search_that_would_keep_it(self):
        plan = {"loadouts": [{"items": {"Helmet": "Rarity: RARE\nX\nIron Crown\nRune: Perfect Vision Rune", "Belt": {"unique": "Headhunter"}}}]}
        with mock.patch.object(qb.obtainable, "check_xml", return_value={}):
            self.assertEqual([qb.not_in_game(Path("x"), plan, k) for k in (set(), {"Belt", "Helmet"})], [[], ["Perfect Vision Rune"]])

    def test_new_ascendancy_passives_name_what_they_replaced(self):
        nodes = {i: {"name": n, "isNotable": True} for i, n in ((1, "Whispers of the Flesh"), (2, "Sunder the Flesh"), (3, "Vitality Siphon"))}
        self.assertEqual(qb.taken(nodes, [1], [1, 3]), "now Whispers of the Flesh, Vitality Siphon")
        self.assertIn("now Sunder the Flesh. It gave up Whispers of the Flesh:", qb.taken(nodes, [1], [2]))

    def test_a_mount_needs_its_weapon(self):
        fits = lambda held, buff: qb.Work.fits_weapon(SimpleNamespace(weapons=held), buff)
        self.assertEqual([fits("two handed mace", "Rhoa Mount"), fits("bow", "Rhoa Mount"), fits("two handed mace", "Herald of Ash")], [False, True, True])

    def test_a_draft_presses_one_button(self):
        p = plan()
        skill = p["loadouts"][0]["skills"][0]
        p["loadouts"][0] |= {"skills": [skill, {"gems": ["Blink"]}, {"gems": ["Berserk"]}, {"gems": ["Ice Strike"]}, {"gems": ["Virtuous Barrier"], "from": "Essence of Virtue"}],
                             "custom": {"typed": "100% more Damage"}, "items": {"Helmet": "x", "Arm 1": "x", "Leg 2": "x"}}
        x = qb.bare(p)["loadouts"][0]
        self.assertEqual(list(x["items"]), ["Helmet"], "no money buys an arm or a leg")
        self.assertEqual([qb.skill_of(g) for g in x["skills"]], [qb.skill_of(skill), "Berserk", "Virtuous Barrier"])
        self.assertEqual(x["custom"], {})

    def test_supports_a_lending_build_left_on_what_gear_grants_go_when_nothing_moves(self):
        w = qb.Work.__new__(qb.Work)
        groups = [{"gems": ["Comet"]}, {"gems": ["Sigil of Power", "Overabundance II"], "from": "Weapon 1"}, {"gems": ["Archmage", "Clarity I"], "from": "Amulet"}]
        w.plan, w.now = {"loadouts": [{"skills": groups}]}, {"dps": 100.0, "ehp": 10.0, "mana": 5, "spirit_unreserved": 0, "mana_regen": 1}
        w.measure = lambda plans: [{**w.now, "mana": 5 if len(p["loadouts"][0]["skills"][2]["gems"]) > 1 else 4} for p in plans]
        self.assertEqual(w.drop_lent_supports(), ["Sigil of Power"])
        self.assertEqual([len(g["gems"]) for g in w.plan["loadouts"][0]["skills"]], [1, 1, 2])

    def test_the_way_to_an_ascendancy_notable(self):
        nodes = make_build.tree_data()["nodes"]
        ways = qb.routes(nodes, "Invoker")
        names = {nodes[i]["name"]: [nodes[j]["name"] for j in way] for i, way in ways.items()}
        self.assertEqual(names["I am the Thunder..."][-1], "I am the Thunder...")
        self.assertTrue(all(nodes[i]["ascendancyName"] == "Invoker" for way in ways.values() for i in way))

    def test_ascending_stops_at_eight_points_and_takes_what_helps(self):
        pob = mock.Mock()
        pob.eval = lambda add=(), remove=(): {"v": sum({1: 0, 2: 5, 4: 1, 6: 9}.get(i, 0) for i in add)}
        have, m = qb.ascend(pob, {2: [1, 2], 4: [1, 3, 4], 6: [5, 6], 9: [7, 8, 9]}, {"v": 0}, lambda m: m["v"])
        self.assertEqual((sorted(have), m["v"]), ([1, 2, 3, 4, 5, 6], 15))

    def test_ascending_tries_pairs_and_leaves_no_point_empty(self):
        pob = mock.Mock()
        worth = lambda on: 7.0 * ({2, 4} <= on)
        pob.eval = lambda add=(), remove=(): {"v": worth({1, 8, 9} - set(remove) | set(add))}
        have, m = qb.ascend(pob, {2: [1, 2], 4: [3, 4], 9: [8, 9], 11: [10, 11]}, {"v": 0}, lambda m: m["v"], drop=[1, 8, 9])
        self.assertEqual((sorted(have), m["v"]), ([1, 2, 3, 4, 8, 9], 7), "the pair, then its own two that PoB sees nothing in; never a new one worth nothing")

    def test_files_asks_which_loadout(self):
        with mock.patch.object(qb.make_build, "plan_of", return_value={"loadouts": [{"name": "Act 1"}, {"name": "Endgame"}]}), mock.patch.object(qb.subprocess, "run") as run:
            self.assertEqual(qb.files(SimpleNamespace(life=12000, build=Path("x.xml"), loadout=None), Path(".")), 2)
        run.assert_not_called()

    def test_idle_passives_go_unless_they_carry_others(self):
        graph = {0: {1, 4}, 1: {0, 2}, 2: {1, 3}, 3: {2}, 4: {0, 5}, 5: {4}}
        self.assertEqual(qb.loose(graph, 0, {1, 2, 3, 4, 5}, {1, 2, 4, 5}), {4, 5})

    def test_another_class_brings_no_tree(self):
        p = plan()
        got = qb.change_class(p, "Witch", "Lich", [])
        self.assertEqual((got["class"], got["ascendancy"], got["loadouts"][0]["passives"]), ("Witch", "Lich", qb.rewarded(["Sun Clan Relic"], 92)), "only campaign rewards")

    def test_another_class_takes_no_passives_of_one_weapon_set(self):
        p = plan()
        p["loadouts"][0]["weapon_set_1"], p["loadouts"][0]["weapon_set_2"] = [2847], [50986]
        x = qb.change_class(p, "Witch", "Lich", [])["loadouts"][0]
        self.assertEqual((x["weapon_set_1"], x["weapon_set_2"]), ([], []))
        self.assertEqual(qb.without_tree(p)["loadouts"][0]["weapon_set_2"], [])

    def test_a_new_tree_can_hold_what_is_in_the_hands(self):
        raw = "Rarity: RARE\nTry\n{}\nImplicits: 0"
        def ways(first, second, passives=(), gloves=""):
            x = {"name": NAME, "passives": list(passives), "skills": [{"gems": ["Sunder"]}], "items": {"Weapon 1": raw.format(first), "Weapon 2": raw.format(second), "Gloves": gloves}}
            return [("Weapon 2" in y["items"], y["passives"]) for p in qb.in_hand({"loadouts": [x]}) for y in p["loadouts"]]
        hammer, blood = "Massive Greathammer", "Giant's Blood"
        self.assertEqual(ways(hammer, hammer), [(True, [blood]), (False, [])])
        self.assertEqual(ways(hammer, hammer, [blood]), [(True, [blood])])
        self.assertEqual(ways(hammer, hammer, gloves="Rarity: UNIQUE\nTreefingers\nRiveted Mitts\nImplicits: 0\nGiant's Blood"), [(True, [])])
        self.assertEqual(ways("Chiming Staff", "Twig Focus"), [(False, [])])      # the passive for that pair is an ascendancy's
        self.assertEqual(ways("Wooden Club", "Wooden Club"), [(True, [])])

    def test_a_life_flask_is_worth_what_its_charges_give(self):
        flask = {"Flask 1": "Rarity: MAGIC\nUltimate Life Flask\nImplicits: 0"}
        short, long = (qb.flask_life(flask, s) for s in (10, 100))
        self.assertGreater(short, long)
        self.assertGreater(long, 0)
        self.assertEqual(qb.flask_life({"Belt": "Life Flask"}, 10), 0.0)

    def test_the_final_check_counts_no_life_the_caller_only_said(self):
        with mock.patch.dict(qb.mana_fix.EXTRA, life=600.0), mock.patch.object(qb.build_check, "check", side_effect=lambda *_, **__: qb.mana_fix.EXTRA["life"]):
            self.assertEqual(qb.checked(Path("x"), "boss"), 0.0)
            self.assertEqual(qb.mana_fix.EXTRA["life"], 600.0)
            w = SimpleNamespace(plan={}, tool=mock.Mock(return_value="1 tries\nSTILL SHORT OF: Spirit -55"), need={"life": 1, "rarity": 1}, mana="fight", boss="b", best_rolls=False, two_rings=False, from_worn=False,
                                gear_words=["--corruptions", "all"], aims=aims.Aims(), minutes=1, life_words=lambda: qb.Work.life_words(None))
            self.assertIn("because no set it tried mends Spirit -55", qb.Work.gear(w, 1))
        said = w.tool.call_args[0]
        self.assertIn("--extra-life", said)
        self.assertNotIn("--no-corrupted", said)

    def test_a_gear_step_that_ran_out_of_time_ends_nothing(self):
        """The search stopped there and wrote no build, though the tree step was still to come."""
        said = "Out of time after 12 tries, before anything better was found: no file written. Give it more --minutes."
        w = SimpleNamespace(plan={"a": 1}, need={"life": 1, "rarity": 1}, boss="b", best_rolls=False, from_worn=True, gear_words=[], aims=aims.Aims(), minutes=1, life_words=lambda: [],
                            rest=lambda: None, file=lambda: Path("nowhere.xml"), title="E")
        w.tool = lambda *a, **k: qb.Work.tool(w, *a, **k)
        with mock.patch.object(qb.make_build, "make"), mock.patch.object(qb.subprocess, "run", return_value=mock.Mock(returncode=0, stdout=said, stderr="")):
            self.assertIn("the gear stays", qb.Work.gear(w, 1))

    def test_gear_the_budget_cannot_buy_goes_also_when_it_scores_better(self):
        """A half-a-mirror search kept a set worth 12,000 div, because no set it could pay for was as good."""
        w = SimpleNamespace(plan={"a": 1}, now={}, spoilt=False, found=({"b": 1}, {"dps": 1}), need={"life": 1, "rarity": 1}, mana="fight", boss="b", best_rolls=False, two_rings=False, from_worn=False,
                            gear_words=["--budget", "1804", "--price-worn"], aims=aims.Aims(), minutes=1, life_words=lambda: [])
        w.tool = lambda *a, **k: "9 tries\nSTILL SHORT OF: life\nWORN GEAR OVER THE BUDGET: more\nOVER 2e+03 of 1804 div"
        self.assertIn("the gear stays", qb.Work.gear(w, 1))
        w.tool = lambda *a, **k: "9 tries\nSTILL SHORT OF: life\nWORN GEAR OVER THE BUDGET: more\nIn all 1.7e+03 of 1804 div"
        self.assertIn("costs more than the budget", qb.Work.gear(w, 1))
        self.assertEqual((w.plan, w.now, w.spoilt), ({"b": 1}, {"dps": 1}, True))

    def test_a_jewel_takes_the_lines_it_is_given(self):
        raw = ("Rarity: UNIQUE\nPrism of Belief\nDiamond\nLimited to: 1\nVariant: Comet\nVariant: Cometfall\nVariant: Spark\nSelected Variant: 1\nImplicits: 0\n"
               + "\n".join(f"{{variant:{n}}}{{range:0.5}}+(1-3) to Level of all {s} Skills" for n, s in enumerate(("Comet", "Cometfall", "Spark"), 1)) + "\nCorrupted")
        put = lambda said: try_out.chosen_lines("Prism of Belief", raw, said)  # noqa: E731
        self.assertEqual(put("+3 Comet").split("\n")[-2:], ["+3 to Level of all Comet Skills", "Corrupted"])
        self.assertIn("{range:0.5}+(1-3) to Level of all Spark Skills", put("spark"))
        self.assertNotIn("Comet", put("spark"))
        for said, why in (("", "no two copies"), ("Arc", "no line with 'Arc'"), ("Level of all", "3 lines"), ("Comet | Spark", "no line with 'Spark' left")):
            with self.assertRaisesRegex(try_out.BadChange, why):
                put(said)

    def test_an_item_comes_from_a_file_or_another_loadout(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "ring.txt"
            f.write_text("Rarity: RARE\nLoop", encoding="utf-8")
            pob = mock.Mock(read_item=lambda raw: {"raw": raw + "\nread\n"})
            other = {"loadouts": [{"name": "Late", "items": {"Ring 2": "its ring"}, "jewels": {"7": "its jewel"}}]}
            with mock.patch.object(try_out, "one_loadout", return_value=other) as asked, mock.patch.object(try_out.make_build, "item_raw", lambda pob, slot, raw, _: raw):
                got = [try_out.brought(s, w, pob) for s, w in (("Ring 1", f"text {f}"), ("Ring 1", f"from {f} | Late | Ring 2"), ("Jewel 7", f"from {f}"), ("Belt", "Headhunter"))]
                with self.assertRaisesRegex(try_out.BadChange, "wears nothing in 'Belt'"):
                    try_out.brought("Belt", f"from {f}", pob)
            self.assertEqual(got, ["Rarity: RARE\nLoop\nread", "its ring", "its jewel", None])
            self.assertEqual([c.args[1] for c in asked.call_args_list[:2]], ["Late", None])
            with self.assertRaisesRegex(try_out.BadChange, "no file"):
                try_out.brought("Ring 1", "text nowhere.txt", pob)

    def test_forms_and_counts_in_try_out(self):
        x = {"skills": [{"gems": ["Cyclone", "Rage III"]}], "items": {"Weapon 1": "sword"}, "jewels": {}}
        try_out.change_form(x, "Cyclone = 2")
        self.assertEqual((len(x["skills"]), x["skills"][0].pop("stat_set")), (1, 2))
        try_out.change_also(x, "Cyclone, form 3, times 2")
        try_out.change_times(x, "Cyclone = 2")
        try_out.change_item(x, "Weapon 2 = copy of Weapon 1", None)
        self.assertEqual([(g["gems"], g["stat_set"], g["count"]) for g in x["skills"]], [(["Cyclone", "Rage III"], 1, 2.0), (["Cyclone", "Rage III"], 3, 2.0)])
        self.assertEqual(x["items"]["Weapon 2"], "sword")
        with self.assertRaises(try_out.BadChange):
            try_out.change_skill(x, "+Cyclone")


    def test_an_edited_item_loses_the_games_id(self):
        x = {"skills": [], "items": {"Amulet": "Rarity: RARE\nMade Up\nGold Amulet\nUnique ID: abc\nImplicits: 0\n+10 to Spirit"}, "jewels": {}}
        try_out.change_item(x, "Amulet + +20 to maximum Life", None)
        self.assertNotIn("Unique ID", x["items"]["Amulet"])

    def test_a_support_goes_into_every_group_of_its_skill(self):
        x = {"skills": [{"gems": ["Cyclone", "Rage III"], "stat_set": 1}, {"gems": ["Cyclone", "Rage III"], "stat_set": 3}, {"gems": ["Berserk", "Rage III"]}]}
        try_out.change_gem(x, "Rage III > Brutality III")
        try_out.change_gem(x, "+Heft on Cyclone")
        self.assertEqual([g["gems"] for g in x["skills"]], [["Cyclone", "Brutality III", "Heft"]] * 2 + [["Berserk", "Rage III"]])
        try_out.change_gem(x, "-Heft")
        self.assertEqual(x["skills"][1]["gems"], ["Cyclone", "Brutality III"])

    def test_a_main_skill_an_item_gives_takes_supports_and_keeps_its_ring(self):
        groups = [{"gems": ["Spark"], "from": "Ring 2"}, {"gems": ["Spark"]}, {"gems": ["Spark"], "from": "Helmet"}, {"gems": ["Comet"]}]
        self.assertEqual(qb.twins_of(groups, "Spark"), [1, 2])
        x = {"name": NAME, "items": {"Ring 1": "a", "Ring 2": "b"}, "skills": groups}
        with mock.patch.object(qb.gear_search, "copy_slot", return_value="Ring 2"):
            qb.one_ring(x, set())
        self.assertEqual(x["items"], {"Ring 1": "a", "Ring 2": "b"})

    def test_either_worn_ring_may_be_the_one_that_is_copied(self):
        def rings(**more):
            x = {"name": NAME, "items": {"Ring 1": "a", "Ring 2": "b"}, "skills": [{"gems": ["Comet"]}], **more}
            pob = mock.MagicMock()
            pob.return_value.__enter__.return_value.item_text.return_value = {"raw": "Kalandra's Touch"}
            with mock.patch.object(qb, "Pob", pob):
                return x, qb.one_ring(x, set())
        x, other = rings()
        self.assertEqual(x["items"], {"Ring 1": "a", "Ring 2": "Kalandra's Touch"})
        self.assertEqual(other, {"Ring 1": "Kalandra's Touch", "Ring 2": "b"})
        self.assertIsNone(rings(items={"Ring 1": "a"})[1], "one ring only: nothing to choose")
        self.assertIsNone(rings(skills=[{"gems": ["Comet"]}, {"gems": ["Spark"], "from": "Ring 2"}])[1])

    def test_the_copied_ring_is_tuned_alone_and_the_better_one_stays(self):
        # the lost ring's resistances came out of the helmet and the amulet: 30.6M to 21.7M (2027-01-01)
        plan, asked = {"loadouts": [{"name": NAME, "items": {"Ring 1": "a", "Ring 2": "copy"}}]}, []
        w = SimpleNamespace(plan=plan, now=None, best=None, need={"life": 1, "rarity": 1}, boss="b", best_rolls=False, gear_words=[], life_words=lambda: [], aims=SimpleNamespace(words=lambda: []),
                            score=lambda m: m["s"], measure=lambda plans: [{"s": 1 if p["loadouts"][0]["items"]["Ring 1"] == "a" else 0} for p in plans])

        def tool(script, *words, minutes):
            asked.append(words[words.index("--slots") + 1])
            w.now = {"s": w.now["s"] * 2 + 3 * (asked[-1] == "Ring 2")}
        w.tool = tool
        self.assertIn("the one in Ring 2", qb.Work.ring(w, {"Ring 1": "copy", "Ring 2": "b"}))
        self.assertEqual(asked, ["Ring 1", "Ring 2"])
        self.assertEqual(w.best, (w.plan, {"s": 3}))
        self.assertEqual(w.plan["loadouts"][0]["items"]["Ring 2"], "b")

    def test_a_strong_buff_that_lacks_only_spirit_is_said(self):
        work = SimpleNamespace(geared=False, plan={"loadouts": [{"skills": [{"gems": ["Comet"]}]}]}, now={"power": 1.0, "spirit_unreserved": 10}, fits_weapon=lambda n: True,
                               score=lambda m: m["power"], power=lambda m: m["power"], measure=lambda plans: [{"power": 1.2, "spirit_unreserved": -30} for _ in plans])
        with mock.patch.object(qb, "is_buff", lambda n: n == "Elemental Conflux"):
            said = qb.Work.buffs(work, 1.0)
            self.assertIn("Elemental Conflux would add 22% but lacks 30 Spirit", said)
            self.assertIn("spirit_setups.py", said)
            work.measure = lambda plans: [{"power": 1.01, "spirit_unreserved": -30} for _ in plans]
            self.assertEqual(qb.Work.buffs(work, 1.0), "none worth its Spirit")

    def test_every_build_has_its_campaign_rewards(self):
        nodes = make_build.tree_data()["nodes"]
        skull = next(i for i, n in nodes.items() if isinstance(n, dict) and n.get("name") == "Gembloom Skull")
        got = qb.rewarded(["Sun Clan Relic", 4], 92)
        self.assertIn(skull, got)
        self.assertIn("Sun Clan Relic", got)
        self.assertNotIn("Kabala Clan Relic", got, "a pick already made stays")
        self.assertNotIn(4, got)
        self.assertEqual(qb.rewarded([], 40), [])
        self.assertEqual(sorted(map(str, got)), sorted(map(str, qb.rewarded(got, 92))))

    def test_a_setting_nothing_supplies_is_looked_for_once(self):
        x = {"name": NAME, "config": {"usePowerCharges": True, "enemyDistance": 20, "buffOnslaught": True, "purpleFlameStacks": 3}}
        # without 3 flames PoB takes 10 of them: a setting below what it assumes stays (2026-12-30)
        w = mock.Mock(title=NAME, plan={"loadouts": [x]}, now={"dps": 1}, measure=lambda plans: [{"dps": 1 if "purpleFlameStacks" in p["loadouts"][0]["config"] else 9} for p in plans])
        with mock.patch.object(qb, "supplied", return_value=(["usepowercharges", "purpleflamestacks"], {"multiplierChannelling": 2})) as asked, mock.patch.object(qb.make_build, "make"):
            said = qb.Work.settings(w, 0)
        self.assertIn("turned off usePowerCharges", said)
        self.assertIn("set multiplierChannelling to 2", said)
        self.assertEqual(asked.call_count, 1, "each look opens PoB for ten seconds")
        self.assertEqual(w.plan["loadouts"][0]["config"], {"enemyDistance": 20, "buffOnslaught": True, "purpleFlameStacks": 3, "multiplierChannelling": 2})

    def test_a_setting_above_what_the_build_holds_is_lowered(self):
        """Avatar of Fire was taken while Trinity still counted three elements (2027-01-01)."""
        x = {"name": NAME, "config": {"configResonanceCount": 300}}
        w = mock.Mock(title=NAME, plan={"loadouts": [x]}, now={"dps": 9}, measure=lambda plans: [{"dps": 1} for _ in plans])
        with mock.patch.object(qb, "supplied", return_value=(["configresonancecount"], {"configResonanceCount": 100})), mock.patch.object(qb.make_build, "make"):
            self.assertNotIn("turned off", qb.Work.settings(w, 0))
        self.assertEqual(w.plan["loadouts"][0]["config"], {"configResonanceCount": 100})

    def test_a_warning_can_turn_a_setting_off_too(self):
        found = [{"id": "condition:conditionenemychilled@x", "level": "warn", "unsupplied": True}, {"id": "condition:conditionenemyshocked@x", "level": "warn"},
                 {"id": "condition:unset-multiplierchannelling@x", "level": "warn", "set": {"multiplierChannelling": 2}}, {"id": "mana@x", "level": "fail"}]
        with mock.patch.object(qb.build_check, "conditions", return_value=found):
            self.assertEqual(qb.supplied(Path("x.xml"), NAME), (["conditionenemychilled"], {"multiplierChannelling": 2}))

    def test_a_setting_of_a_skill_the_build_has_stays(self):
        self.assertTrue(qb.has_skill({"skills": [{"gems": [{"name": "Sigil of Power"}]}]}, "sigilOfPowerStages"))
        self.assertTrue(qb.has_skill({"items": {"Weapon 1": "Chiming Staff\nGrants Skill: Level 20 Sigil of Power\n"}}, "sigilOfPowerStages"))
        self.assertFalse(qb.has_skill({"skills": [{"gems": ["Spark"]}]}, "sigilOfPowerStages"))

    def test_a_passive_the_hands_need_is_not_idle(self):
        held = {"id": 7, "name": "Instruments of Power", "stats": ["You can equip a Focus while wielding a Staff"]}
        pob = mock.Mock(**{"inert.return_value": {"nodes": [{"id": 7}, {"id": 8}]},
                           "view.return_value": {"nodes": [held], "items": [{"slot": "Weapon 1", "name": "A", "type": "Staff"}, {"slot": "Weapon 2", "name": "B", "type": "Focus"}]}})
        w = mock.Mock(title=NAME, plan={"loadouts": [{"jewels": {}}]}, aims=aims.Aims(), minutes=1, crew=mock.Mock(pobs=[pob]))
        w.tree.return_value, w.optimise.return_value = {7, 8}, ""
        nodes = {7: {"isNotable": True, "name": "Instruments of Power"}, 8: {"name": "Nothing"}}
        with mock.patch.object(qb.make_build, "tree_data", return_value={"nodes": nodes}), mock.patch.object(qb.make_build, "make"), mock.patch.object(qb.tree_path, "stats", return_value=[]):
            qb.Work.new_tree(w, 1)
        w.give_back.assert_called_once_with({8})


class Hidden(unittest.TestCase):
    def test_uniques_pob_cannot_read_are_named(self):
        with qb.Pob() as pob:
            bow, spell = (dict(qb.skill_brief.unread(pob, n)) for n in ("Lightning Arrow", "Fireball"))
        self.assertIn("Lioneye's Glare", list(bow)[:5])   # its repeats doubled this skill, and a search never finds them
        self.assertNotIn("Lioneye's Glare", spell)
        self.assertIn("Sire of Shards", spell)


class Whole(unittest.TestCase):
    def test_every_step_keeps_what_the_build_needs(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            start, out = folder / "start.xml", folder / "out.xml"
            make_build.make(plan(), start)
            a = SimpleNamespace(life=12000, build=start, out=out, loadout=None, minutes=0.3, keep=[], ban=[], goal="", hold=[], aims=None, keep_passive=[], keep_supports=False, from_worn=False, boss="full-juice-city", best_rolls=False, two_rings=False, extra_life=None, corruptions=None, budget=None, quick=False)
            said = io.StringIO()
            with contextlib.redirect_stdout(said), \
                    mock.patch.object(qb, "FIRST", (("buffs", 0), ("ascendancy", 0), ("supports", 0))), mock.patch.object(qb, "ROUND", (("new tree", 8),)):
                self.assertEqual(qb.search(a, folder), 0)
            before, after = (qb.Work(folder, make_build.plan_of(f)) for f in (start, out))
            try:
                self.assertGreater(after.now["dps"], before.now["dps"])
                self.assertGreaterEqual(after.now["spirit_unreserved"], 0)
            finally:
                before.rest()
                after.rest()
            self.assertIn("Wrote", said.getvalue())
            self.assertFalse(list(folder.glob("* - so far.xml")))
            with self.assertRaises(qb.CantBuild):
                qb.search(a, folder)  # never over a file

    def test_an_enabler_stays_only_when_the_whole_build_is_better_for_it(self):
        """Each gets gear and tree of its own on a copy: a loser leaves the build as it was, a winner is what the search ends with, unless its share is a guess."""
        with tempfile.TemporaryDirectory() as tmp:
            for gives, row, stays in ((0.8, {"basis": "game text"}, False), (1.3, {"basis": "game text"}, True), (1.3, None, False)):
                p = mock.Mock(state={"id": "s", "name": "Surrounded", "who": "player"}, slots=set(), gems=[], back=[], keeps=["item: Helmet"], shares={"boss": (0.9, row)}, unproven="" if row else "a guess", deep=True, adds=0.1, skill="", rows=[],
                              at=lambda scene, on, off, part: {**on, "dps": part * on["dps"]})
                p.name = "Hat"
                rank = mock.MagicMock()
                rank.__enter__.return_value = mock.Mock(run=lambda: [p], worth_trying=lambda found: found, put_on=lambda plan, p: {**plan, "hat": True})
                plain, m = plan(), {"dps": 100.0, "ehp": 10.0}
                w = SimpleNamespace(plan=plain, now=m, best=(plain, m), title="x (lvl 95)", skill="s", need={}, aims=qb.aims.Aims(), rest=lambda: None, over=lambda: 0, score=lambda m: m["dps"],
                                    file=lambda: Path(tmp) / f"{gives}.xml", measure=lambda plans: [{**m, "dps": 100.0 * gives}] * len(plans), gear=lambda share: "", new_tree=lambda share: "")
                w.whole_fight, w.measured = lambda plan, p: w.measure([plan])[0], [{**m, "dps": 100.0 * gives}] * 2
                with mock.patch.object(qb.packages, "Rank", return_value=rank), mock.patch.object(qb.packages, "save") as save, mock.patch.object(qb.packages, "save_look"), mock.patch.object(qb.make_build, "make") as made, mock.patch.object(qb.packages, "missing", return_value=""), mock.patch.object(qb.gear_search, "lacks", return_value=[]):
                    qb.Work.packages(w, 2, Path("out.xml"))
                self.assertEqual("hat" in w.plan, stays)
                self.assertEqual("hat" in w.best[0], stays)
                self.assertEqual("item: Helmet" in w.aims.said.get("keep", []), stays, "a later step keeps what won, and is free of what lost")
                self.assertIs(save.call_args[0][6], stays)
                self.assertEqual([c[0][1].name for c in made.call_args_list if "unproven" in c[0][1].name], [] if row else ["out - unproven, Hat.xml"])
                if not row:
                    self.assertIn("UNPROVEN (a guess): it wins from 80% of the fight on", w.tried[0])

    def test_mana_that_costs_too_much_damage_is_not_bought(self):
        for left, kept in ((0.5, True), (0.9, False)):
            with self.subTest(left=left), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                start, out = folder / "start.xml", folder / "out.xml"
                make_build.make(plan(), start)
                a = SimpleNamespace(life=12000, build=start, out=out, loadout=None, minutes=0.3, keep=[], ban=[], goal="", hold=[], aims=None, keep_passive=[], keep_supports=False, from_worn=False, boss="full-juice-city", best_rolls=False, two_rings=False, extra_life=None, corruptions=None, budget=None, quick=False)

                def steps(w, which):
                    if w.mana == "careful":   # gear whose mana lasts, at this much of the damage
                        w.now = {**w.now, "dps": w.now["dps"] * left}
                said, dry = io.StringIO(), {"loadouts": [], "findings": [{"id": "mana", "level": "fail", "reason": None}]}
                with contextlib.redirect_stdout(said), mock.patch.object(qb.Work, "steps", steps), mock.patch.object(qb, "checked", return_value=dry), mock.patch.object(qb.build_check, "show"):
                    qb.search(a, folder)
                self.assertEqual("the build stays as it was" in said.getvalue(), kept)

    def test_a_stopped_search_leaves_its_best_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            start, out = folder / "start.xml", folder / "out.xml"
            make_build.make(plan(), start)
            a = SimpleNamespace(life=12000, build=start, out=out, loadout=None, minutes=0.3, keep=[], ban=[], goal="", hold=[], aims=None, keep_passive=[], keep_supports=False, from_worn=False, boss="full-juice-city", best_rolls=False, two_rings=False, extra_life=None, corruptions=None, budget=None, quick=True)
            with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(qb, "QUICK", (("buffs", 0), ("supports", 0), ("settings", 0))), \
                    mock.patch.object(qb.Work, "settings", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                qb.search(a, folder)
            self.assertTrue((folder / "out - so far.xml").exists())
            self.assertFalse(out.exists())


class Beside(unittest.TestCase):
    def test_a_second_skill_leaves_the_first_as_it_is(self):
        p, said = plan(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            start, out = folder / "start.xml", folder / "out.xml"
            make_build.make(p, start)
            few = {"Controlled Destruction": "ControlledDestruction", "Elemental Focus": "ElementalFocus"}
            a = SimpleNamespace(life=12000, build=start, out=out, loadout=None, skills=["Fireball"], goal="([SKILL].hit_dps + [SKILL].dot_dps) * max([SKILL].radius, 1)")
            with contextlib.redirect_stdout(said), mock.patch.object(qb.skill_test.mana_fix, "support_gems", lambda *_: few):
                self.assertEqual(qb.beside(a, folder), 0)
            was, now = (make_build.plan_of(f)["loadouts"][0]["skills"] for f in (start, out))
        self.assertEqual([qb.skill_of(g) for g in now], [*(qb.skill_of(g) for g in was), "Fireball"])
        self.assertEqual(now[0]["gems"], was[0]["gems"])
        self.assertIn("packs a second", said.getvalue())
        self.assertGreater(len(now[-1]["gems"]), 1)


class Weaker(unittest.TestCase):
    def test_a_search_that_lost_damage_says_so(self):
        self.assertIn("44% less damage", qb.weaker(19_400_000, 10_800_000))
        self.assertEqual(qb.weaker(100, 99), "")


if __name__ == "__main__":
    unittest.main()
