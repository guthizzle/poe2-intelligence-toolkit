#!/usr/bin/env python3
"""Tests for the quick skill test (skill_test.py) on a made-up build. Needs PoB: tools/pob_headless.py setup."""
import contextlib
import copy
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import make_build  # noqa: E402
import skill_test as st  # noqa: E402
from pob_headless import Pob  # noqa: E402

NAME = "Endgame (lvl 92)"
SUPPORTS = {"Controlled Destruction": "ControlledDestruction", "Armour Implosion": "ArmourImplosion", "Elemental Focus": "ElementalFocus"}
UNIQUES = [("The Bringer of Rain", "Helmet", "Helmets"), ("Headhunter", "Belt", "Belts"), ("Prism of Belief", "Ring 1", "Rings")]


class Enablers(unittest.TestCase):
    """A skill that is only good with its enabler was dropped for its plain number."""

    def draft(self, **more):
        return mock.Mock(**{"best": {"dps": 100.0, "mana_cost_ps": 0}, "base": {"dps": 1.0}, "linked": {"dps": 1.0}, "donor": (Path("x.xml"), "x (lvl 95)"), "enabler": "", "enabled": 0.0} | more)

    def test_the_best_enabler_comes_from_packages(self):
        for code, out, err, want in ((0, '{"said": "a hat +30% damage", "gain": 0.3}', "", ("a hat +30% damage", 130.0)), (0, '{"said": "none of 60 adds damage here", "gain": 0}', "", ("none of 60 adds damage here", 0.0)),
                                     (1, "", "no table of states", ("couldn't be tried: no table of states", 0.0))):
            with self.subTest(out=out), mock.patch.object(st.make_build, "make"), mock.patch.object(st.subprocess, "run", return_value=mock.Mock(returncode=code, stdout=out, stderr=err)):
                d = self.draft()
                st.enable(d, Path("."))
                self.assertEqual((d.enabler, round(d.enabled, 6)), want)

    def test_the_table_ranks_by_it(self):
        with mock.patch.object(st, "paid_for", return_value=(0, 1)):
            rows = st.table([("Plain", self.draft(best={"dps": 120.0})), ("Hidden", self.draft(enabler="a hat", enabled=150.0))]).splitlines()
        self.assertTrue(rows[2].startswith("| Hidden") and "150: a hat" in rows[2])
        self.assertIn("not tried", rows[3])


class Hands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pob = Pob()
        cls.addClassCleanup(cls.pob.close)

    def slots(self, name, slot, kind, **hands):
        return [(c["slot"], bool(c["raw"])) for c in st.put_on(self.pob, name, slot, kind, {"Weapon 1": "", "Weapon 2": "", **hands})]

    def test_supports_that_eat_flask_charges_are_never_taken_for_granted(self):
        self.assertEqual([n for n in ("Ambrosia II", "Concoct I", "Heft", "Elemental Penetration") if st.obtainable.fed_by(n)], ["Ambrosia II", "Concoct I"])
        self.assertEqual([st.obtainable.fed_by(n) for n in ("Garukhan's Resolve", "Zerphi's Infamy", "Rageforged II")], ["12 Combo before each use", "50 Glory before each use", "Rage with every use"])

    def test_a_skill_inside_a_totem_keeps_its_totem(self):
        self.assertEqual([st.held(g) for g in (["Sunder"], ["Sunder", "Heft"], [{"name": "Sunder"}, "Ancestral Warrior Totem", "Heft"])], [1, 1, 2])
        self.assertIn("--inside", st.alone("Ancestral Warrior Totem", None))
        self.assertEqual([st.alone("Sunder", None), st.alone("Sunder", "Ancestral Warrior Totem")], ["", ""])
        self.assertIn("Heft", st.alone("Sunder", "Heft"))

    def test_only_what_can_be_worn_together(self):
        self.assertEqual(self.slots("The Bringer of Rain", "Helmet", "Helmets", **{"Body Armour": "Body Armour"}), [("Helmet", True), ("Body Armour", False)])
        self.assertEqual(self.slots("Headhunter", "Belt", "Belts"), [("Belt", True)])
        two = {"Weapon 1": "Staff"}
        self.assertEqual(self.slots("Headhunter", "Weapon 2", "Foci", **two), [])          # no hand free
        self.assertEqual(self.slots("Headhunter", "Weapon 2", "Quivers", **two), [])       # quivers go with bows
        self.assertEqual(len(self.slots("Headhunter", "Weapon 2", "Quivers", **{"Weapon 1": "Bow"})), 1)
        self.assertEqual(self.slots("Headhunter", "Weapon 1", "Staves", **{"Weapon 2": "Focus"}), [("Weapon 1", True), ("Weapon 2", False)])


    def test_a_level_picks_the_gem_level_the_uniques_and_the_loadouts(self):
        self.assertEqual([st.gem_level_at("Viper Strike", n) for n in (1, 45, 52, 100)], [1, 11, 13, 20])
        early, every = st.uniques(20), st.uniques()
        self.assertTrue(0 < len(early) < len(every))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "a.xml"
            file.write_text('<PathOfBuilding2><Tree><Spec title="Act 3 (lvl 40)"/><Spec title="Endgame (lvl 95)"/><Spec title="No level"/></Tree></PathOfBuilding2>', encoding="utf-8")
            with mock.patch("harness.components.builds.places", return_value=[None]), mock.patch("harness.components.builds.all_files", return_value=[mock.Mock(path=file)]):
                self.assertEqual([st.donors(at) for at in (45, 0)], [[(file, "Act 3 (lvl 40)")], [(file, "Endgame (lvl 95)")]])

    def test_a_quiver_goes_when_the_bow_does(self):
        bow = {"Weapon 1": "Bow", "Weapon 2": "Quiver"}
        self.assertEqual(self.slots("Headhunter", "Weapon 1", "Spears", **bow), [("Weapon 1", True), ("Weapon 2", False)])
        self.assertEqual(self.slots("Headhunter", "Weapon 1", "Bows", **bow), [("Weapon 1", True)])

    def test_a_second_weapon_for_a_skill_that_uses_two(self):
        def try_out(skill, base, other=""):
            raw = "Rarity: RARE\nTry\n{}\nImplicits: 0"
            items = {"Weapon 1": raw.format(base), **({"Weapon 2": raw.format(other)} if other else {})}
            got = st.second_weapon({"loadouts": [{"items": items, "passives": [], "skills": []}]}, skill)
            return got and (got[0]["loadouts"][0]["items"]["Weapon 2"] == items["Weapon 1"], got[0]["loadouts"][0]["passives"], got[1])
        self.assertEqual(try_out("Boneshatter", "Massive Greathammer"), (True, ["Giant's Blood"], "Giant's Blood"))
        self.assertEqual(try_out("Boneshatter", "Wooden Club"), (True, [], ""))
        self.assertIsNone(try_out("Boneshatter", "Wooden Club", "Wooden Club"))     # two already
        self.assertIsNone(try_out("Spark", "Wooden Club"))                           # its text says nothing of two weapons
        self.assertIsNone(try_out("Boneshatter", "Chiming Staff"))                   # no hand can hold two


class Fitting(unittest.TestCase):
    RAW = "Rarity: RARE\nTry\n{}\nImplicits: 0"

    def test_the_weapon_a_skill_needs(self):
        self.assertEqual([st.weapons_for(s) for s in ("Viper Strike", "Fireball", "Raise Zombie")], [["Dagger"], [], ["Sceptre"]])
        self.assertIn("Warstaff", st.weapons_for("Hollow Resonance"))

    def test_a_skill_goes_with_the_item_that_gave_it(self):
        plan = {"loadouts": [{"items": {"Weapon 1": "a", "Weapon 2": "buckler"}, "skills": [{"gems": ["Toxic Domain"]}, {"gems": ["Parry"], "from": "Weapon 2"}, {"gems": ["Berserk"]}]}]}
        x = st.wear(plan, [{"slot": "Weapon 1", "raw": "bow"}, {"slot": "Weapon 2", "raw": ""}])["loadouts"][0]
        self.assertEqual((x["items"], [g["gems"][0] for g in x["skills"]]), ({"Weapon 1": "bow"}, ["Toxic Domain", "Berserk"]))
        self.assertEqual(len(plan["loadouts"][0]["skills"]), 3, "the plan it came from stays")

    def test_a_weapon_is_lent_with_what_the_other_hand_held(self):
        def plan(level, first, second):
            return {"loadouts": [{"name": f"E (lvl {level})", "items": {"Weapon 1": self.RAW.format(first), "Weapon 2": self.RAW.format(second)}}]}
        got = st.lent_weapons([plan(90, "Hardwood Spear", "Leather Buckler"), plan(95, "Massive Greathammer", "Massive Greathammer")], ["Spear", "Two Hand Mace"])
        self.assertEqual({k: [bool(c["raw"]) for c in v] for k, v in got.items()}, {"Spear": [True, True], "Two Hand Mace": [True, False]})

    def test_a_weapon_in_the_second_set_comes_into_the_first(self):
        bow, club = self.RAW.format("Crude Bow"), self.RAW.format("Wooden Club")
        plan = {"loadouts": [{"name": "E (lvl 90)", "items": {"Weapon 1": bow, "Weapon 1 Swap": club, "Boots": "b"}, "weapon_set_1": [1], "weapon_set_2": [2, 3], "active_weapon_set": 2,
                              "skills": [{"gems": ["Rolling Slam"], "weapon_set": 2}, {"gems": ["Mace Strike"], "from": "Weapon 1 Swap"}, {"gems": ["Bow Shot"], "from": "Weapon 1 attack"}]}]}
        x = st.turned_round(plan, ["One Hand Mace"])["loadouts"][0]
        self.assertEqual(x["items"], {"Weapon 1": club, "Weapon 1 Swap": bow, "Boots": "b"})
        self.assertEqual((x["weapon_set_1"], x["weapon_set_2"], "active_weapon_set" in x), ([2, 3], [1], False))
        self.assertEqual([(g.get("weapon_set"), g.get("from")) for g in x["skills"]], [(1, None), (None, "Weapon 1"), (None, "Weapon 1 Swap attack")])
        for kinds in (["Bow"], ["Spear"], []):
            self.assertIs(st.turned_round(plan, kinds), plan)
        self.assertEqual(st.lent_weapons([plan], ["One Hand Mace"])["One Hand Mace"][0]["raw"], club)

    def test_builds_that_cant_hold_its_weapon_are_not_tried(self):
        """A first draft took over four minutes, most of it in loadouts of the same file and in builds without the weapon the skill needs."""
        worn = lambda **items: {"loadouts": [{"items": {k.replace("_", " "): f"Rarity: RARE\nX\n{v}\nImplicits: 0" for k, v in items.items()}}]}  # noqa: E731
        self.assertTrue(st.can_hold(worn(Weapon_1="Greatsword"), []))
        self.assertTrue(st.can_hold(worn(), ["Spear"]), "a passive can make bare hands count")
        self.assertFalse(st.can_hold(worn(Weapon_1="Greatsword"), ["Warstaff"]))
        self.assertTrue(st.can_hold(worn(Weapon_1="Greatsword", Weapon_1_Swap="Dreaming Quarterstaff"), ["Warstaff"]))

        asked, dps = [], {("a", "early"): 9, ("a", "late"): 8, ("b", "early"): 99, ("b", "late"): 0, ("c", "late"): 7}
        draft = lambda d, a, *rest: asked.append((d, a.one_part)) or mock.Mock(donor=d, base={"dps": dps[d]}, file=None, one_part=True)  # noqa: E731
        crew = mock.Mock(each=lambda do, jobs: [do(None, j) for j in jobs])
        with mock.patch.multiple(st, Crew=lambda: crew, donors=lambda at: list(dps), ready=lambda *_: ({}, {}), Draft=draft):
            st.run(mock.Mock(donor=None, at=0, ranking=False, skill="Arc"), Path("."))
        self.assertEqual(asked, [(("c", "late"), False), (("a", "late"), True), (("b", "late"), True), (("a", "early"), True)],
                         "the last loadout of each file, then the others of those that did well")

    def test_a_skill_an_ascendancy_grants_brings_its_passive(self):
        self.assertEqual(st.giver_of("Hollow Resonance"), ("Hollow Resonance Technique", "Martial Artist"))
        self.assertIsNone(st.giver_of("Fireball"))
        plan = copy.deepcopy(make_build.EXAMPLE)
        plan["loadouts"][0] |= {"name": NAME, "custom": {}, "config": {}}
        got = st.with_giver(plan, st.giver_of("Hollow Resonance"))
        self.assertEqual((got["class"], got["ascendancy"]), ("Monk", "Martial Artist"))
        x = st.drafted(got, "Hollow Resonance", 1, 20, 20)["loadouts"][0]
        self.assertEqual(x["skills"][0]["from"], "Hollow Resonance Technique")
        self.assertIn("Hollow Resonance Technique", x["passives"])

    def test_a_rough_ranking_takes_one_build_of_each_kind_and_puts_the_best_first(self):
        kinds = {"a": ("Titan", "Massive Greathammer"), "b": ("Titan", "Massive Greathammer"), "c": ("Invoker", "Chiming Staff")}
        plan_of = lambda f, t: {"class": "X", "ascendancy": kinds[f][0], "loadouts": [{"items": {"Weapon 1": self.RAW.format(kinds[f][1])}}]}  # noqa: E731
        asked = []
        def draft(d, a, *rest):
            asked.append((a.skill, d[0]))
            return mock.Mock(donor=d, base={"dps": {"Arc": 5, "Spark": 9}[a.skill] + (d[0] == "c"), "mana_cost_ps": 0}, one_part=True, hands="", **{"open.return_value": {"dps": 1, "mana_cost_ps": 0}})
        crew = mock.Mock(each=lambda do, jobs: [do(None, j) for j in jobs])
        with mock.patch.multiple(st, Crew=lambda: crew, donors=lambda at: [(f, "E (lvl 95)") for f in "abc"], ready=lambda crew, a, lend, folder: ({d: plan_of(*d) for d in lend}, {}), Draft=draft, careful=lambda d, s: []), \
                mock.patch.object(st.make_build, "plan_of", plan_of), contextlib.redirect_stdout(io.StringIO()):
            said = st.rough(mock.Mock(at=0, inside=None, donor=None), ["Arc", "Spark", "No Such Skill"])
        self.assertEqual({f for _, f in asked}, {"b", "c"}, "two Titans with a mace are much alike")
        rows = [line.split(" | ")[:2] for line in said.splitlines()[2:4]]
        self.assertEqual(rows, [["| Spark", "10"], ["| Arc", "6"]])
        self.assertIn("No Such Skill", said)
        asked.clear()
        with mock.patch.multiple(st, Crew=lambda: crew, ready=lambda crew, a, lend, folder: ({d: plan_of(*d) for d in lend}, {}), Draft=draft, careful=lambda d, s: []), \
                mock.patch.object(st.make_build, "plan_of", plan_of), contextlib.redirect_stdout(io.StringIO()):
            self.assertIn("its own skill reads far lower", st.rough(mock.Mock(at=0, inside=None, donor="a", loadout="E (lvl 95)"), ["Arc"]))
        self.assertEqual(asked, [("Arc", "a")], "a named build lends its gear alone")

    def test_stages_go_on_the_gem(self):
        plan = {"loadouts": [{"custom": {}, "config": {}, "skills": [{"gems": ["Cyclone"], "full_dps": True}]}]}
        self.assertEqual(st.drafted(plan, "Worldcutter", 1, 20, 20, stages=3)["loadouts"][0]["skills"][0]["gems"][0]["stages"], 3)
        self.assertEqual([bool(st.staged(*x)) for x in (("Worldcutter", 0), ("Worldcutter", 3), ("Fireball", 0))], [True, False, False])

    def test_only_gear_tree_and_lasting_buffs_are_lent_and_the_boss_is_ours(self):
        """T-skill-test-honest-numbers-from-a-donor-build: a donor's typed -45% enemy resistances made every spell read 2 to 3 times too high."""
        plan = {"loadouts": [{"custom": {"x": "90% more Damage"}, "config": {"enemyColdResist": -45, "conditionEnemyShocked": True, "multiplierWitheredStackCount": 10, "customMods": "x", "enemyIsBoss": "None",
                                                                           "questAct 4": "+5% to Fire Resistance", "resistancePenalty": -30},
                              "skills": [{"gems": ["Spark"], "full_dps": True}, {"gems": ["Archmage"]}, {"gems": [{"name": "Mana Tempest"}]}, {"gems": ["Sigil of Power"], "from": "Weapon 1"}]}]}
        x = st.drafted(plan, "Arc", 1, 20, 20)["loadouts"][0]
        self.assertEqual([st.name_of_group(g) for g in x["skills"]], ["Arc", "Archmage", "Sigil of Power"])
        self.assertEqual(x["custom"], {})
        self.assertEqual(x["config"], {"questAct 4": "+5% to Fire Resistance", "resistancePenalty": -30, **st.BOSS, "conditionCastSpellRecently": True})
        self.assertEqual(st.BOSS["enemyIsBoss"], "Pinnacle")

    def test_what_a_skill_needs_is_said(self):
        for skill, word in (("Hammer of the Gods", "20 Glory"), ("Lightning Warp", "Cull"), ("Eviscerate", "1 Frenzy Charge"), ("Detonate Dead", "corpses")):
            self.assertIn(word, " ".join(st.catches(skill)), skill)
        self.assertEqual([st.catches(s) for s in ("Arc", "Sunder", "Contagion")], [[], [], []])

    def test_a_set_that_counts_only_at_times_is_named_and_not_counted(self):
        row = {"name": "X", "crit": 0, "crit_hit": 0, "hits_ps": 1, "dot_dps": 0, "set": 1}
        sets = [{**row, "part": "Impact", "plain": 10, "picked": True}, {**row, "part": "Vs Frozen", "plain": 90, "picked": False}, {**row, "part": "Explosion", "plain": 40, "picked": False}]
        pob = mock.Mock(parts=lambda *_, **__: sets)
        self.assertEqual(st.stronger_set(pob, "X")["part"], "Explosion")
        self.assertEqual(st.other_sets(pob, "X"), [("Vs Frozen", 90), ("Explosion", 40)])

    def test_a_trap_is_used_no_more_often_than_its_cooldown_lets_it(self):
        """PoB counts a trap at its throwing speed, 4.6 a second with a cooldown of 4 seconds."""
        row = {"picked": True, "mult": 1, "hits_ps": 4.6, "cooldown": 4.0}
        self.assertAlmostEqual(st.cooled([row]), 0.25 / 4.6)
        self.assertEqual([st.cooled(x) for x in ([], [{**row, "cooldown": 0}], [{**row, "hits_ps": 0.25}])], [1.0] * 3)

    def test_a_stat_set_goes_to_the_part_that_has_it(self):
        """Siege Cascade's ammunition has one stat set and its bolts two: the explosion was asked of the ammunition, so PoB never counted it."""
        self.assertEqual(st.make_build.skill_id("Siege Cascade", 1, 2), "SiegeCascadePlayer")
        self.assertEqual(st.make_build.skill_id("Siege Cascade", 1), "SiegeCascadeAmmoPlayer")
        self.assertEqual(st.make_build.skill_id("Sunder", 1, 2), "SunderPlayer")

    def test_a_skill_behind_a_choice_or_without_a_giver(self):
        """The Concoctions came out at one plain punch each, whatever the skill."""
        self.assertEqual(st.giver_of("Fulminating Concoction"), ("Fulminating Concoction", "Pathfinder"))
        plan = {"class": "Ranger", "ascendancy": "Pathfinder", "loadouts": [{"custom": {}, "config": {}, "skills": [{"gems": ["Spark"]}], "items": {"Weapon 1": "a bow", "Weapon 2": "a quiver", "Belt": "b"}}]}
        self.assertEqual(list(st.drafted(plan, "Fulminating Concoction", 1, 20, 20)["loadouts"][0]["items"]), ["Belt"])
        draft = mock.Mock()
        for counted, gone in ((["Punch"], True), (["Solar Orb"], False), (["Punch", "Solar Orb"], False), ([], False)):
            pob = mock.Mock(parts=lambda *_, **__: [{"name": n, "counted": True} for n in counted])
            self.assertEqual(st.not_there(pob, draft, "Solar Orb"), gone, counted)

    def test_supports_that_stop_what_the_build_runs_on(self):
        """Falling Thunder's Cast on Elemental Ailment got no shocks once the search had picked Elemental Focus, and PoB still counted its trigger."""
        beside = [{"gems": ["Falling Thunder", "Rage"]}, {"gems": ["Cast on Elemental Ailment", "Spark"]}]
        stopped = st.stopped_by("Falling Thunder", beside)
        self.assertEqual([stopped(n) for n in ("Elemental Focus", "Charge Inhibitor", "Controlled Destruction", "Rapid Attacks I")], [True, True, False, False])
        self.assertFalse(st.stopped_by("Arc", [{"gems": ["Arc"]}])("Elemental Focus"))
        self.assertTrue(st.stopped_by("Arc", [{"gems": ["Arc"]}, {"gems": [{"name": "Cast on Critical"}]}])("Controlled Destruction"))

    def test_a_rare_is_made_up_when_no_build_holds_the_weapon(self):
        plan = copy.deepcopy(make_build.EXAMPLE)
        plan["loadouts"][0] |= {"name": NAME, "custom": {}, "config": {}}
        crew = st.Crew()
        try:
            with tempfile.TemporaryDirectory() as tmp, mock.patch.object(st, "BASES", 2):
                raw = st.made_weapon(crew, st.drafted(plan, "Whirling Slash", 1, 20, 20), Path(tmp) / "w.xml", "Spear")
        finally:
            crew.close()
        self.assertEqual(st.weapon_kind(raw), "Spear")
        self.assertGreaterEqual(len(raw.split("Implicits:")[1].splitlines()), 4)


class Whole(unittest.TestCase):
    def test_a_skill_in_borrowed_gear(self):
        plan = copy.deepcopy(make_build.EXAMPLE)
        plan["loadouts"][0] |= {"name": NAME, "custom": {"typed by hand": "500% more Damage"}}
        with tempfile.TemporaryDirectory() as tmp:
            donor, kept, out = Path(tmp) / "donor.xml", Path(tmp) / "kept.xml", io.StringIO()
            make_build.make(plan, donor)
            argv = ["skill_test.py", "Fireball", "--donor", str(donor), "--loadout", NAME, "--keep", str(kept)]
            with mock.patch.object(sys, "argv", argv), mock.patch.object(st, "uniques", lambda at=0: UNIQUES), \
                    mock.patch.object(st.mana_fix, "support_gems", lambda *_: SUPPORTS), contextlib.redirect_stdout(out):
                self.assertEqual(st.main(), 0)
            said = out.getvalue()
            made = make_build.plan_of(kept)["loadouts"][0]
            argv, two = ["skill_test.py", "Mudball", "Fireball", "Spark", "--donor", str(donor), "--loadout", NAME], io.StringIO()
            with mock.patch.object(sys, "argv", argv), mock.patch.object(st, "uniques", lambda at=0: []), mock.patch.object(st.mana_fix, "support_gems", lambda *_: SUPPORTS), \
                    contextlib.redirect_stdout(two), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(st.main(), 2)
        self.assertEqual([g["name"] for g in made["skills"][0]["gems"]][:1], ["Fireball"])
        self.assertEqual({g["name"] for g in made["skills"][0]["gems"][1:]}, {"Controlled Destruction", "Elemental Focus"})
        self.assertNotIn("Spark", [g["gems"][0]["name"] for g in made["skills"]], "the donor's own skill has to go")
        self.assertEqual(made["custom"], {}, "a hand-typed modifier belongs to the donor's skill")
        self.assertRegex(said, r"quick test of \d+ tries .*Not optimised")
        self.assertIn("no reason to drop it", said)
        rows = [r.split("|")[1].strip() for r in two.getvalue().split("| Skill |")[1].splitlines() if r.startswith("| ")]
        self.assertEqual((set(rows[:2]), rows[2]), ({"Fireball", "Spark"}, "Mudball"))

    def test_a_skill_that_isnt_in_the_game_is_refused(self):
        with mock.patch.object(sys, "argv", ["skill_test.py", "Mudball"]), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(st.main(), 2)

class Mana(unittest.TestCase):
    def test_what_the_mana_pays_for(self):
        with mock.patch.object(st.mana_fix, "mana_net", lambda m: m["net"]):
            self.assertEqual(st.paid_for({"net": 5, "mana_cost_ps": 50}), (0.0, 1.0))
            lasts, share = st.paid_for({"net": -80.0, "mana_cost_ps": 100.0, "mana": 600.0})
        self.assertEqual((lasts, share), (7.5, 0.4))      # 20 a second come back and 600 over 30 s are 20 more

    def test_a_support_with_a_skill_of_its_own_needs_the_right_weapon(self):
        self.assertNotIn("Caltrops", st.takes("Ice Shot"))
        self.assertEqual(st.takes("Not a skill"), set())


if __name__ == "__main__":
    unittest.main()
