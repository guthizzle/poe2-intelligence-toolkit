#!/usr/bin/env python3
"""Tests that PoB numbers belong to the build and loadout asked for (pob_headless.py, juice_boss.py), on a made-up build.

  python tools/pob_headless.py setup && python tools/tests/test_pob.py
"""
import contextlib
import io
import os
import re
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import juice_boss  # noqa: E402
import make_build  # noqa: E402
import own_data  # noqa: E402
import packages  # noqa: E402
import pob_headless  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

BUILD = HERE / "made-up-build.xml"
SPARK = {"group": 1, "index": 1, "name": "Spark"}


def out_of(*args: str) -> str:
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        juice_boss.main(list(args))
    return said.getvalue()


class LevelInTitle(unittest.TestCase):
    def test_titles(self):
        for title, level in {"Midgame (lvl 86)": 86, "Acts 1-2 (lvl 25)": 25, "Level 90 bossing": 90, "Ladder base": None, "D Lv52 Act 4: start defences": 52,
                             "Twink, level 5 supports": None, "Twink, level 5 supports (lvl 40)": 40}.items():
            self.assertEqual(level_in(title), level, title)


class Answers(unittest.TestCase):
    def test_what_cannot_have_changed_is_asked_once_and_a_change_asks_again(self):
        with Pob() as pob:
            pob.load(BUILD)
            real, asked = pob._answer, []
            pob._answer = lambda cmd: asked.append(cmd["cmd"]) or real(cmd)
            first = pob.parts()
            first.clear()                                        # a caller may change what it got
            pob.eval()
            self.assertTrue(pob.parts())
            self.assertEqual(asked.count("parts"), 1)
            pob.load(BUILD)
            pob.parts()
            self.assertEqual(asked.count("parts"), 2)

    def test_many_changes_side_by_side_are_the_same_as_one_by_one(self):
        with Pob() as pob:
            pob.load(HERE.parent.parent / "examples/lightning-arrow-deadeye.xml")
            changes = [{"remove": [n["id"]]} for n in pob.view()["nodes"]][:50]     # enough of them for a second PoB
            self.assertEqual(len(changes), 50)
            one_by_one = [pob.eval(**c)["dps"] for c in changes]
        self.assertGreater(len(set(one_by_one)), 5)
        with Pob() as pob:
            pob.load(HERE.parent.parent / "examples/lightning-arrow-deadeye.xml")
            self.assertEqual([m["dps"] for m in pob.eval_all(changes)], one_by_one)
            slot = next(i["slot"] for i in pob.view()["items"] if i["slot"].startswith("Ring"))
            bare, odd = pob.swap_all([{"items": [{"slot": slot, "raw": ""}]}, {"items": [{"slot": "No such slot", "raw": "x"}]}])
            self.assertEqual(bare["dps"], pob.swap(items=[{"slot": slot, "raw": ""}])["dps"])
            self.assertIsInstance(odd, PobError, "one that can't be done doesn't stop the others")


class SlamLeech(unittest.TestCase):
    def test_a_slam_shows_its_leech_a_second(self):
        """PoB shows a slam as an average hit and gives it no leech gain a second; it used to read as none."""
        mace = "Rarity: RARE\nTest\nFelled Greatclub\nImplicits: 0\nLeech 8% of Physical Attack Damage as Life\n"
        with Pob() as pob:
            pob.load(HERE.parent.parent / "examples/lightning-arrow-deadeye.xml")
            m = pob.swap(gems=[{"group": 1, "index": 1, "name": "Sunder"}], items=[{"slot": "Weapon 1", "raw": mace}, {"slot": "Weapon 2", "raw": ""}])
        self.assertGreater(m["dps"], 0)
        self.assertGreater(m["life_leech"], 0)


class TwoGreatclubs(unittest.TestCase):
    """The second greatclub used to fall out when the loadout before it couldn't hold two."""

    def test_switching_loadouts_keeps_the_off_hand_the_passive_allows(self):
        club = "Rarity: RARE\nTest\nFelled Greatclub\nImplicits: 0\n"
        worn = '<Slot name="Weapon 1" itemId="1"/><Slot name="Weapon 2" itemId="2"/>'
        titles = ("Acts 1-2 (lvl 25)", "Endgame (lvl 90)", "Bossing")
        text = BUILD.read_text(encoding="utf-8").replace('<ItemSet id="1" title="Default"/>', "".join(
            [f'<Item id="{n}">{club}</Item>' for n in (1, 2)]
            + [f'<ItemSet id="{n}" title="{t}">{worn if n > 1 else ""}</ItemSet>' for n, t in enumerate(titles, 1)]))
        text = text.replace('<Input name="enemyLightningResist" number="35"/>', '<Input name="enemyLightningResist" number="35"/>'
                            '<Input name="customMods" string="You can wield Two-Handed Axes, Maces and Swords in one hand"/>')
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            path = Path(folder) / "clubs.xml"
            path.write_text(text, encoding="utf-8")
            pob.load(path)
            for title, hands in ((titles[0], []), (titles[1], ["Weapon 1", "Weapon 2"]), (titles[2], ["Weapon 1"]), (titles[1], ["Weapon 1", "Weapon 2"])):
                with self.subTest(title):
                    pob.loadout(title)
                    self.assertEqual(sorted(i["slot"] for i in pob.view()["items"]), hands)


class BadFiles(unittest.TestCase):
    """Each used to load as a level 1 Ranger with 0.365 DPS."""

    @classmethod
    def setUpClass(cls):
        cls.pob, cls.dir = Pob(), tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        cls.addClassCleanup(cls.pob.close)

    def refuse(self, text: str, reason: str):
        self.pob.load(BUILD)
        path = Path(self.dir.name) / "bad.xml"
        path.write_text(text, encoding="utf-8")
        with self.assertRaisesRegex(PobError, "bad.xml: .*" + reason):
            self.pob.load(path)
        with self.assertRaisesRegex(PobError, "no build loaded"):  # and the build before it doesn't answer in its place
            self.pob.eval()

    def test_each_is_refused_with_its_reason(self):
        good = BUILD.read_text(encoding="utf-8")
        for text, reason in [("", "empty"), (good[:len(good) // 2], "cut off"), ("not a build at all \x01", "not a Path of Building file"),
                             ("<a><b></a>", "not a readable build file"), ("<html></html>", "root is <html>"),
                             (good.replace("PathOfBuilding2", "PathOfBuilding"), "Path of Exile 1"),
                             ("<PathOfBuilding2><Tree/></PathOfBuilding2>", "no <Build>"),
                             (good.replace(' level="25" className="Sorceress"', ""), "no class or no level")]:
            with self.subTest(reason):
                self.refuse(text, reason)

    def test_a_class_or_level_that_does_not_match_is_refused(self):
        good = BUILD.read_text(encoding="utf-8")
        self.refuse(good.replace('className="Sorceress"', 'className="Monk"'), "level 25 Sorceress, but the file says level 25 Monk")
        self.refuse(good.replace('Build level="25"', 'Build level="250"'), "level 100 Sorceress, but the file says level 250")

    def test_a_missing_file(self):
        with self.assertRaisesRegex(PobError, "nowhere.xml"):
            self.pob.load("nowhere.xml")


class Loadouts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pob = Pob()
        cls.addClassCleanup(cls.pob.close)

    def setUp(self):
        self.pob.load(BUILD)

    def test_the_level_comes_from_the_title(self):
        r = self.pob.loadout("Endgame (lvl 90)")
        self.assertEqual((r["context"]["level"], r["level_from"]), (90, "title"))
        self.assertEqual(r["base"], self.pob.loadout("Endgame (lvl 90)", level=90)["base"])
        self.assertEqual(self.pob.loadout("Endgame (lvl 90)", level=80)["context"]["level"], 80)

    def test_no_level_in_the_title_keeps_the_level_and_says_so(self):
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            r = self.pob.loadout("Bossing")
        self.assertEqual((r["context"]["level"], r["level_from"]), (25, "kept"))
        self.assertIn("stays at level 25", said.getvalue())

    def two_skills(self):
        """The made-up build with a second skill that isn't the main one, and Spark ticked for Full DPS."""
        text = BUILD.read_text(encoding="utf-8")
        nova = re.sub(r'<Skill .*?</Skill>', lambda m: m[0] + m[0].replace("Spark", "Ice Nova").replace('includeInFullDPS="true"', 'includeInFullDPS="nil"'), text, flags=re.S)
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "two.xml"
            file.write_text(nova, encoding="utf-8")
            self.pob.load(file)

    def test_a_shown_skill_is_put_back_with_the_next_loadout(self):
        self.two_skills()
        self.pob.loadout("Endgame (lvl 90)")
        self.assertEqual(self.pob.show("Ice Nova")["context"]["main_skill"], "Ice Nova")
        self.assertEqual(self.pob.loadout("Endgame (lvl 90)")["context"]["main_skill"], "Spark")

    def test_the_saved_plan_says_which_skill_a_loadout_is_about(self):
        self.two_skills()
        for cycle, ticked, want in (("keep Despair, Ice Nova*3", True, "Ice Nova"), ("Ice Nova, Spark", True, "Spark"), ("Ice Nova", False, "Spark"), ("Nothing", True, "Spark")):
            with self.subTest(cycle, ticked=ticked), mock.patch("fight_rows.plan_of", return_value={"cycle": cycle}):
                view = {**self.pob.view(), "sources": [{"name": "Spark"}] if ticked else []}
                with mock.patch.object(self.pob, "view", return_value=view):
                    self.assertEqual(self.pob.loadout("Endgame (lvl 90)")["context"]["main_skill"], want)

    def test_a_same_gem_swap_changes_nothing(self):
        base = self.pob.loadout("Endgame (lvl 90)")["base"]
        self.assertEqual(self.pob.swap(gems=[SPARK]), base)
        self.assertNotEqual(self.pob.swap(gems=[{**SPARK, "level": 1}])["dps"], base["dps"])
        self.assertEqual(self.pob.swap(), base)

    def test_a_weapon_the_skill_cannot_use_leaves_its_weapon_set_as_it_was(self):
        with Pob() as pob:
            pob.load(Path(__file__).resolve().parents[2] / "examples" / "lightning-arrow-deadeye.xml")
            own = pob.describe()["items"]
            pob.apply(items=[{"slot": f"{s} Swap", "raw": own[s]} for s in ("Weapon 1", "Weapon 2")])
            better = {"slot": "Weapon 1", "raw": own["Weapon 1"] + "\n100% increased Physical Damage"}
            wand = {"slot": "Weapon 1", "raw": pob.item_text(unique="Adonia's Ego")["raw"]}
            base = pob.apply(items=[better])["dps"]
            pob.swap(items=[wand])
            self.assertEqual(pob.swap()["dps"], base)
            pob.apply(items=[wand])
            self.assertEqual(pob.apply(items=[better])["dps"], base)

    def test_the_weapons_of_both_sets_ask_for_their_attributes(self):
        """PoB asks only for the set the main skill is used with: a crossbow in the other set could no longer be held, unsaid."""
        with Pob() as pob:
            pob.load(Path(__file__).resolve().parents[2] / "examples" / "lightning-arrow-deadeye.xml")
            self.assertLess(pob.swap()["req_str"], 89)
            pob.apply(items=[{"slot": "Weapon 1 Swap", "raw": "Rarity: NORMAL\nSiege Crossbow"}])
            self.assertEqual(pob.swap()["req_str"], 89)

    def test_a_count_on_the_gem_counts_like_one_on_its_group(self):
        """Path of Building writes either; a fight read only the group's, so 18 mini grenades paid as one."""
        text = (Path(__file__).resolve().parents[2] / "examples" / "lightning-arrow-deadeye.xml").read_text(encoding="utf-8")
        text = re.sub(r' (groupCount|count)="[^"]*"', "", text)
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            path = Path(folder) / "counted.xml"
            path.write_text(re.sub(r'(<Gem )([^>]*nameSpec="Lightning Arrow")', r'\1count="18" \2', text, count=1), encoding="utf-8")
            pob.load(path)
            self.assertEqual([p["count"] for p in pob.parts(["Lightning Arrow"])], [18])

    def test_a_weapon_that_was_tried_leaves_every_skill_group_its_number(self):
        """The bow's own attack came back behind the groups after it, so the next gem change hit the wrong skill."""
        with Pob() as pob:
            pob.load(Path(__file__).resolve().parents[2] / "examples" / "lightning-arrow-deadeye.xml")
            pob.apply(items=[{"slot": "Amulet", "raw": pob.describe()["items"]["Amulet"] + "\nGrants Skill: Level 10 Despair"}])
            names = lambda ask: [g["gems"][0]["name"] for g in pob._ask({"cmd": "describe", "ask": ask})["groups"]]      # noqa: E731  asked anew each time
            self.assertEqual(names(1), ["Lightning Arrow", "Bow Shot", "Despair"])
            with contextlib.suppress(PobError):     # it takes the main skill away
                pob.swap(items=[{"slot": "Weapon 1", "raw": pob.item_text(unique="Ervig's Cane")["raw"]}])
            self.assertEqual(names(2), ["Lightning Arrow", "Bow Shot", "Despair"])

    @own_data.needs("conditions")
    def test_an_enabler_goes_on_a_rare_that_is_worn(self):
        """A rune goes in the last socket and a modifier in place of the one missed least; a rare that can't have it stays out."""
        gloves = "Rarity: RARE\nPlain\nSecured Wraps\nItem Level: 82\nSockets: S\nRune: None\nImplicits: 0\n+30 to Intelligence\n+30% to Fire Resistance\n+30% to Cold Resistance"
        helmet = gloves.replace("Secured Wraps", "Cryptic Crown")
        r = packages.Rank.__new__(packages.Rank)
        r.texts, r.level, r.view, r.was = {"Gloves": gloves, "Helmet": helmet}, 95, {"nodes": []}, self.pob.loadout("Endgame (lvl 90)")["base"]
        r.bases = {b["name"]: b for b in packages.db.where(packages.gear_search.ROOT / "data/item-bases/bases.jsonl")}
        rows = {x["thing"]: x for x in packages.things("enabler")}
        (slot, raw, where, kept), = r.on_a_rare(self.pob, rows["Carved Cunning"])
        self.assertEqual((slot, where, kept), ("Helmet", "in the socket of nothing", ("rune: Helmet",)))
        self.assertIn("Rune: Carved Cunning", raw)
        (slot, raw, where, kept), = r.on_a_rare(self.pob, rows["AbyssModGlovesKurgalSuffixArcaneSurgeOnCriticalHit"])
        self.assertEqual(slot, "Gloves")
        self.assertIn("Arcane Surge when you deal a Critical Hit", raw)
        self.assertIn("in place of +30", where)      # all three suffixes are taken
        self.assertEqual(r.on_a_rare(self.pob, rows["MaceImplicitLocalCrushOnHit1"]), [])

    def test_another_gem_keeps_level_and_quality(self):
        self.pob.loadout("Bossing", level=90)
        frost = {**SPARK, "name": "Ice Nova"}
        self.assertEqual(self.pob.swap(gems=[frost]), self.pob.swap(gems=[{**frost, "level": 20, "quality": 20}]))
        self.assertNotEqual(self.pob.swap(gems=[frost])["dps"], self.pob.swap(gems=[{**frost, "level": 1}])["dps"])

    def test_an_unknown_passive_is_an_error(self):
        for call in (lambda: self.pob.eval(add=[999999999]), lambda: self.pob.swap(remove=[999999999])):
            with self.assertRaisesRegex(PobError, "no passive with id 999999999"):
                call()


class Corrected(unittest.TestCase):
    """What server.lua sets right in PoB."""
    @classmethod
    def setUpClass(cls):
        cls.pob = Pob()
        cls.addClassCleanup(cls.pob.close)
        cls.pob.load(BUILD)
        cls.pob.loadout("Endgame (lvl 90)")

    def test_queen_of_the_forest_gives_speed_for_evasion(self):
        line = "Increases Movement Speed by 25%, plus 1% per 600 Evasion Rating, up to a maximum of 75%"
        speed = lambda lines: self.pob.with_settings({"customMods": lines})["move"]  # noqa: E731
        plain, much = speed(line), speed(line + "\n+90000 to Evasion Rating")
        self.assertGreaterEqual(plain, 1.25)
        self.assertGreater(much, plain)
        self.assertAlmostEqual(much, 1.75)
        self.assertAlmostEqual(speed(line + "\n+90000 to Evasion Rating\n40% increased Movement Speed"), 1.75, msg="its other Movement Speed doesn't apply")

    def test_a_crit_chance_that_cannot_be_rerolled_is_neither_inevitable_nor_lucky(self):
        crit = lambda lines: self.pob.with_settings({"customMods": lines})["crit"]  # noqa: E731
        fixed, plain = "\nYour Critical Hit Chance cannot be Rerolled", crit("+5% to Critical Hit Chance")
        for more in ("Inevitable Critical Hits", "Your Critical Hit Chance is Lucky"):
            self.assertGreater(crit("+5% to Critical Hit Chance\n" + more), plain, more)
            self.assertAlmostEqual(crit("+5% to Critical Hit Chance\n" + more + fixed), plain, msg=more)

    def test_overwhelming_presence_lowers_the_thresholds(self):
        raw, got = BUILD.read_text(encoding="utf-8"), []
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            for n, more in enumerate(("", '<Gem nameSpec="Overwhelming Presence" level="20" quality="0" enabled="true" enableGlobal1="true" enableGlobal2="true" count="1"/>')):
                file = Path(folder) / f"{n}.xml"
                file.write_text(re.sub(r'<Gem nameSpec="Spark"[^>]*/>', lambda m: m[0] + more, raw), encoding="utf-8")
                pob.load(file)
                pob.loadout("Endgame (lvl 90)")
                got.append(pob.ailments(["Spark"])["skills"][0]["threshold"])
        self.assertLess(got[1], got[0] * 0.85)

    def test_a_skill_with_its_own_attack_time_ignores_the_weapons_speed(self):
        sword = {"slot": "Weapon 1", "raw": "Rarity: RARE\nTry\nGreatsword\nImplicits: 0\n"}
        cutter = {**SPARK, "name": "Worldcutter"}
        with contextlib.redirect_stderr(io.StringIO()):
            slow, fast = (self.pob.swap(gems=[cutter], items=[{**sword, "raw": sword["raw"] + more}, {"slot": "Weapon 2", "raw": ""}])["speed"]
                          for more in ("", "25% increased Attack Speed"))
        self.assertGreater(slow, 0)
        self.assertLess(slow, 0.8)
        self.assertGreater(fast, 0)

    def test_queen_of_the_forest_is_the_only_movement_speed(self):
        queen = "Rarity: UNIQUE\nQueen of the Forest\nSmuggler Coat\nImplicits: 0\n{}Increases Movement Speed by 25%, plus 1% per 600 Evasion Rating, up to a maximum of 75%\nOther Modifiers to Movement Speed except for Sprinting do not apply\n"
        boots = {"slot": "Boots", "raw": "Rarity: RARE\nTry\nRawhide Boots\nImplicits: 0\n35% increased Movement Speed\n"}
        got = [self.pob.swap(items=[boots, {"slot": "Body Armour", "raw": queen.format(more)}])["move"] for more in ("", "+60000 to Evasion Rating\n")]
        self.assertLess(got[0], 1.6)
        self.assertGreaterEqual(got[0], 1.25)
        self.assertAlmostEqual(got[1], 1.75, places=3)

    def test_runic_ward_holds_only_what_it_is_beside_prevented_life_loss(self):
        """PoB cut a hit to what life could take, so the ward lost 1 a hit and a build outlived 50 times more."""
        coat = {"slot": "Body Armour", "raw": "Rarity: RARE\nTry\nSmuggler Coat\nImplicits: 0\n{}"}
        ward, lost = "+500 to Runic Ward\n", "25% of Life Loss from Hits is prevented, then that much Life is lost over 4 seconds instead\n"
        plain, warded, slow, both = (self.pob.swap(items=[{**coat, "raw": coat["raw"].format(x)}])["ehp"] for x in ("", ward, lost, ward + lost))
        self.assertGreater(warded, plain)
        self.assertGreater(slow, plain)
        self.assertGreater(both, max(slow, warded))
        self.assertLess(both, slow + 1.5 * (warded - plain))

    def test_effective_life_is_the_worse_of_before_and_after_the_first_hit(self):
        """Careful Consideration: twice the evasion until something hits, less than nothing afterwards. Escape Strategy is the other way round."""
        coat = {"slot": "Body Armour", "raw": "Rarity: RARE\nTry\nSmuggler Coat\nImplicits: 0\n+3000 to Evasion Rating\n{}"}
        careful, escape = "100% increased Evasion Rating if you haven't been Hit Recently\n30% reduced Evasion Rating if you have been Hit Recently\n", "100% increased Evasion Rating if you have been Hit Recently\n"
        plain, first, later = (self.pob.swap(items=[{**coat, "raw": coat["raw"].format(x)}]) for x in ("", careful, escape))
        self.assertEqual(plain["ehp_unhit"], plain["ehp_hit"])
        self.assertGreater(first["ehp_unhit"], plain["ehp"] * 1.02)
        self.assertLess(first["ehp_hit"], plain["ehp"])
        self.assertEqual(first["ehp"], first["ehp_hit"])
        self.assertGreater(later["ehp_hit"], plain["ehp"])
        self.assertAlmostEqual(later["ehp"], plain["ehp"], delta=1)
        self.assertAlmostEqual(self.pob.swap()["ehp"], self.pob.eval()["ehp"], delta=1)

    def test_what_needs_no_recent_crit_counts_for_nothing_on_a_build_that_always_crits(self):
        ring = {"slot": "Ring 1", "raw": "Rarity: RARE\nTry\nRuby Ring\nImplicits: 0\n40% increased Critical Damage Bonus if you haven't dealt a Critical Hit Recently\n"}
        bare = {**ring, "raw": ring["raw"].rsplit("40%", 1)[0] + "+1 to maximum Life\n"}
        with Pob() as pob:
            pob.load(BUILD)
            gain = lambda: pob.swap(items=[ring])["crit_multi"] / pob.swap(items=[bare])["crit_multi"]  # noqa: E731
            self.assertGreater(gain(), 1.001)
            sure = {"slot": "Ring 2", "raw": "Rarity: RARE\nTry\nRuby Ring\nImplicits: 0\n+100% to Critical Hit Chance\n5000% increased Critical Hit Chance\n"}
            self.assertGreater(pob.apply(items=[sure])["crit"], 60)
            self.assertAlmostEqual(gain(), 1)

    def test_an_items_level_holds_the_skill_it_grants(self):
        staff = "Rarity: RARE\nTry\nChiming Staff\n{}Implicits: 1\nGrants Skill: Level 20 Sigil of Power\n"
        got = [self.pob.read_item(staff.format(x))["skills"][0]["level"] for x in ("", "Item Level: 82\n", "Item Level: 47\n")]
        self.assertEqual(got, [19, 18, 12])

    def test_flame_breath_pays_once_a_use_not_once_a_hit(self):
        """A search called a build short of 5,000 mana a second that pays 43 (2027-01-02)."""
        with tempfile.TemporaryDirectory() as d:
            make_build.make({"class": "Druid", "ascendancy": "Shaman", "loadouts": [{"name": "Endgame (lvl 90)", "skills": [{"gems": ["Flame Breath"], "full_dps": True}], "items": {"Weapon 1": {"base": "Changeling Talisman", "mods": []}}}]}, Path(d) / "x.xml")
            with Pob() as pob:
                pob.load(Path(d) / "x.xml")
                m, row = pob.eval({}), pob.costs()[0]
        self.assertGreater(row["cooldown"], 4)
        self.assertGreater(m["speed"], 2)
        self.assertAlmostEqual(m["mana_cost_ps"], m["mana_cost"] / max(row["cooldown"], 5), places=1)

    def test_eviscerate_pays_once_a_use_not_once_a_strike(self):
        """Three Frenzy Charges give nine Strikes a use, with one sword and with two."""
        gem = ('<Skill enabled="true" mainActiveSkill="1" slot=""><Gem nameSpec="Eviscerate" gemId="Metadata/Items/Gems/SkillGemEviscerate" '
               'skillId="EvisceratePlayer" variantId="Eviscerate" level="10" quality="0" enabled="true" count="1"/></Skill>')
        charges = r'\1<Input name="useFrenzyCharges" boolean="true"/><Input name="overrideFrenzyCharges" number="3"/>'
        text = re.sub(r"(<ConfigSet [^>]*>)", charges, BUILD.read_text(encoding="utf-8"))
        at = [m.end() for m in re.finditer("</Skill>", text)][1]
        rare = "Rarity: RARE\nTry\n{}\nImplicits: 0\n"
        with Pob() as pob, tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "eviscerate.xml"
            file.write_text(text[:at] + gem + text[at:], encoding="utf-8")
            pob.load(file)
            pob.loadout("Endgame (lvl 90)")
            for main, off in (("Greatsword", None), ("Shortsword", "Shortsword")):
                pob.apply(items=[{"slot": "Weapon 1", "raw": rare.format(main)}, {"slot": "Weapon 2", "raw": rare.format(off) if off else ""}])
                row = next(c for c in pob.costs() if c["name"] == "Eviscerate")
                self.assertAlmostEqual(row["mana_ps"], row["mana"] * row["speed"] / 9, places=3)
                self.assertEqual(row["strikes"], 9)
                self.assertAlmostEqual(row["use_time"], 9 / row["speed"], places=3)

    def test_the_main_skill_stays_the_one_an_item_grants(self):
        """PoB numbers its skill groups anew when the granting item changes; later answers used to be about another skill."""
        wand = "Rarity: NORMAL\nWithered Wand\nItem Level: 80\nImplicits: 1\nGrants Skill: Level {} Chaos Bolt"
        with Pob() as pob:
            pob.load(BUILD)
            pob.loadout("Endgame (lvl 90)")
            main = lambda: [(g["index"], g["gems"][0]["name"]) for g in pob.describe()["groups"] if g["main"]]  # noqa: E731
            pob.apply(items=[{"slot": "Weapon 1", "raw": wand.format(15)}])
            pob.show("Chaos Bolt")
            self.assertEqual(main(), [(2, "Chaos Bolt")])
            pob.swap(items=[{"slot": "Weapon 1", "raw": wand.format(5)}])
            self.assertEqual(main(), [(2, "Chaos Bolt")])
            for ask in (pob.swap, pob.apply):
                with self.assertRaisesRegex(PobError, "takes the main skill Chaos Bolt out"):
                    ask(items=[{"slot": "Weapon 1", "raw": ""}])
                self.assertEqual(main(), [(2, "Chaos Bolt")])

    def with_groups(self, *groups: tuple[str, ...]):
        """The made-up build's endgame loadout with these socket groups added to it."""
        text = BUILD.read_text(encoding="utf-8")
        gem = '<Gem nameSpec="{}" level="10" quality="0" enabled="true" enableGlobal1="true" enableGlobal2="true" count="1"/>'
        more = "".join('<Skill enabled="true" includeInFullDPS="true" mainActiveSkill="1" slot="">' + "".join(map(gem.format, g)) + "</Skill>" for g in groups)
        at = [m.end() for m in re.finditer("</Skill>", text)][1]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "more.xml").write_text(text[:at] + more + text[at:], encoding="utf-8")
            self.pob.load(Path(d) / "more.xml")
        self.addCleanup(lambda: (self.pob.load(BUILD), self.pob.loadout("Endgame (lvl 90)")))
        return self.pob.loadout("Endgame (lvl 90)")["base"]

    def test_necrotic_poison_of_one_weapon_has_no_limit(self):
        """Splinter of Lorrata's words since 1.0, which PoB can't read."""
        raw = "Rarity: UNIQUE\nSplinter of Lorrata\nHardwood Spear\nImplicits: 0\nPoison inflicted with this weapon is Necrotic"
        self.addCleanup(lambda: (self.pob.load(BUILD), self.pob.loadout("Endgame (lvl 90)")))
        self.pob.apply(items=[{"slot": "Weapon 1", "raw": raw}])
        self.assertFalse([u for u in self.pob.unread() if "Necrotic" in u["line"]])

    def test_a_cost_in_percent_of_life_is_paid(self):
        """Exsanguinate costs 5% of maximum life, which PoB shows as a percentage and never charges."""
        # PoB finds this one by its id, not by its name alone
        base = self.with_groups(('Exsanguinate" gemId="Metadata/Items/Gems/SkillGemExsanguinate" skillId="ExsanguinatePlayer" variantId="Exsanguinate',))
        row = next(c for c in self.pob.costs() if c["name"] == "Exsanguinate")
        paid = next(p["cost"] for p in row["prices"] if p["resource"] == "Life")
        self.assertAlmostEqual(paid / base["life"], 0.05, delta=0.012)
        self.assertGreater(row["life_ps"], paid * 0.5)
        # and such a skill counts as one that costs life, for lines that ask for that
        self.pob.show("Exsanguinate")
        dps = lambda line: self.pob.with_settings({"customMods": line})["dps"]  # noqa: E731
        self.assertGreater(dps("50% increased Damage with Spells that cost Life"), dps("") * 1.02)

    def test_a_skill_without_an_area_still_counts_as_one(self):
        """0 would make every goal that weighs area nothing: small minion passives all read as worth 0."""
        with contextlib.redirect_stderr(io.StringIO()):
            self.with_groups(("Skeletal Storm Mage",))
            seen = self.pob.show("Skeletal Storm Mage Minion")["base"]
        self.assertGreater(seen["area"], 0)
        self.assertIn("minion_ehp", seen)

    def test_umbral_souls_give_what_they_give_since_1_0(self):
        well = "Skeletal Minions you would create instead grant you Umbral Souls for each Minion you would have created\n+500 to maximum Energy Shield"
        with contextlib.redirect_stderr(io.StringIO()):
            got = {}
            for minion in ("Cleric", "Frost Mage", "Storm Mage"):
                self.with_groups((f"Skeletal {minion}",))
                got[minion] = self.pob.with_settings({"customMods": well})
        self.assertGreater(got["Cleric"]["es"], got["Storm Mage"]["es"])            # 15% energy shield, once recharge
        self.assertEqual(got["Frost Mage"]["es"], got["Storm Mage"]["es"])          # once energy shield
        self.assertGreater(got["Frost Mage"]["dps"], got["Storm Mage"]["dps"])      # 10% of damage as extra cold

    def test_the_planner_tells_an_item_as_it_is_sold_and_names_its_catalyst(self):
        raw = "Rarity: RARE\nTry\nGold Amulet\nCatalyst: Carapace\nCatalystQuality: 20\nImplicits: 0\n{tags:defences,evasion}40% increased Evasion Rating"
        text = BUILD.read_text(encoding="utf-8").replace('<ItemSet id="1" title="Default"/>', f'<Item id="1">{raw}</Item><ItemSet id="1" title="Default"><Slot name="Amulet" itemId="1"/></ItemSet>')
        self.addCleanup(lambda: (self.pob.load(BUILD), self.pob.loadout("Endgame (lvl 90)")))
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stderr(io.StringIO()):
            (Path(d) / "worn.xml").write_text(text, encoding="utf-8")
            self.pob.load(Path(d) / "worn.xml")
            self.pob.loadout("Endgame (lvl 90)")
            text = next(e for e in self.pob.planner("Endgame (lvl 90)")["plan"]["inventory_slots"] if e["inventory_id"] == "Amulet1")["additional_text"]
            worn = str(self.pob.view()["items"])
        self.assertIn("{40% increased Evasion Rating}", text)
        self.assertIn("Then use Carapace Catalysts on it, to 20% quality", text)
        self.assertIn("48% increased Evasion Rating", worn, "Path of Building still counts it")

    def test_an_aftershock_is_as_wide_as_its_own_line_says(self):
        """PoB also read the Jagged Ground's 1.8 m into it, and which one won changed from start to start."""
        with contextlib.redirect_stderr(io.StringIO()):
            self.with_groups(("Earthquake",), ('Earthquake" level="10" quality="0" enabled="true" count="1"><StatSetIndex grantedEffect="EarthquakePlayer" index="2"/>'
                                                 '</Gem><Gem nameSpec="Rage I',))
            self.pob.apply(items=[{"slot": "Weapon 1", "raw": "Rarity: RARE\nTry\nWooden Club\nImplicits: 0"}])
            impact, aftershock = (c["detail"]["radius"] for c in self.pob.costs() if c["name"] == "Earthquake")
        self.assertGreater(aftershock, impact * 1.1)

    def test_it_says_which_skills_hit_with_both_weapons(self):
        club = lambda slot: {"slot": slot, "raw": "Rarity: RARE\nTry\nWooden Club\nImplicits: 0"}  # noqa: E731
        with contextlib.redirect_stderr(io.StringIO()):
            self.with_groups(("Boneshatter",))
            told = []
            for items in ([club("Weapon 1"), {"slot": "Weapon 2", "raw": ""}], [club("Weapon 1"), club("Weapon 2")]):
                self.pob.apply(items=items)
                told.append({s["name"]: s["both_weapons"] for s in self.pob.view()["sources"]}.get("Boneshatter"))
        self.assertEqual(told, [False, True])

    def test_a_perfect_strike_takes_a_whole_attack(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.with_groups(("Perfect Strike",))
            self.pob.apply(items=[{"slot": "Weapon 1", "raw": "Rarity: RARE\nTry\nWooden Club\nImplicits: 0"}, {"slot": "Weapon 2", "raw": ""}])
            row = next(r for r in self.pob.parts(["Perfect Strike"]))
            used = next(c for c in self.pob.costs() if c["name"] == "Perfect Strike")
        self.assertGreater(row["hits_ps"], 0)
        self.assertLessEqual(row["hits_ps"], 1 / used["cast"] + 1e-6)

    def test_a_crossbow_pays_for_every_shot(self):
        bow = {"slot": "Weapon 1", "raw": "Rarity: RARE\nTry\nMakeshift Crossbow\nImplicits: 0"}
        with contextlib.redirect_stderr(io.StringIO()):
            self.with_groups(("Fragmentation Rounds",))
            self.pob.apply(items=[bow, {"slot": "Weapon 2", "raw": ""}])
            row = next(c for c in self.pob.costs() if c["name"] == "Fragmentation Rounds")
        self.assertGreater(row["mana"] * row["speed"], 0)
        self.assertAlmostEqual(row["mana_ps"], row["mana"] * row["speed"], places=3)

    def one_shot(self, skill, kind, *supports, part=""):
        """(its row of parts, or that part's, its row of costs) with this weapon and these supports."""
        with contextlib.redirect_stderr(io.StringIO()):
            self.with_groups((skill, *supports))
            self.pob.apply(items=[{"slot": "Weapon 1", "raw": f"Rarity: RARE\nTry\n{kind}\nImplicits: 0"}, {"slot": "Weapon 2", "raw": ""}])
            return next(r for r in self.pob.parts([skill], every=True) if (r["part"] == part if part else r["picked"])), next(c for c in self.pob.costs() if c["name"] == skill)

    def test_only_some_arrows_of_a_rain_find_one_boss(self):
        """PoB let an arrow hit every 0.12 s, more than twice what a boss 1 m wide from its middle can catch."""
        row, cost = self.one_shot("Rain of Arrows", "Crude Bow")
        self.assertTrue(0 < row["hits_ps"] < 1 / 0.12 / 2, row["hits_ps"])
        self.assertLess(cost["mana_ps"], cost["mana"] * cost["speed"])      # the next rain waits for this one
        wide, _ = self.one_shot("Rain of Arrows", "Crude Bow", "Concentrated Area")
        self.assertGreater(wide["hits_ps"], row["hits_ps"])                 # the same arrows on less ground

    def test_explosive_spears_go_off_no_faster_than_their_limit_allows(self):
        """A draft read 3.6 explosions a second where 3 lodged Spears of 2.5 s each allow 1.2 (1 January 2027)."""
        held, _ = self.one_shot("Explosive Spear", "Hardwood Spear", part="Explosion")
        self.assertGreater(held["limit"], 0)
        self.assertAlmostEqual(held["detonation"], 2.5)
        self.assertAlmostEqual(held["hits_ps"], held["limit"] / 2.5, places=3)
        short, _ = self.one_shot("Explosive Spear", "Hardwood Spear", "Short Fuse II", part="Explosion")
        self.assertGreater(short["hits_ps"], held["hits_ps"])
        now, _ = self.one_shot("Explosive Spear", "Hardwood Spear", part="Frenzy-Charged")
        self.assertGreater(now["hits_ps"], held["hits_ps"])

    def test_sixteen_shards_lie_at_once_and_must_arm(self):
        """PoB counted a shard for every bolt it could fire, and a rearmed one for nothing."""
        plain, _ = self.one_shot("Ice Shards", "Makeshift Crossbow", part="Shard")
        held, _ = self.one_shot("Ice Shards", "Makeshift Crossbow", "Controlled Hazard", part="Shard")
        self.assertTrue(0 < plain["hits_ps"] <= 16 / 1.5 + 1e-6, plain["hits_ps"])
        self.assertTrue(0 < held["hits_ps"] <= 16 / 3 + 1e-6, held["hits_ps"])
        self.assertEqual((plain["detonation"], held["detonation"]), (1.5, 3))
        self.assertGreater(held["plain"], plain["plain"] * 2)               # it grew while it lay there

    def test_an_additional_grenade_follows_the_first(self):
        raw = "Rarity: RARE\nTry\nMakeshift Crossbow\nImplicits: 0"
        both = {}
        with contextlib.redirect_stderr(io.StringIO()):
            self.with_groups(("Cluster Grenade",))
            for n, line in ((1, ""), (2, "\nGrenade Skills Fire an additional Projectile")):
                self.pob.apply(items=[{"slot": "Weapon 1", "raw": raw + line}, {"slot": "Weapon 2", "raw": ""}])
                both[n] = {r["part"]: r for r in self.pob.parts(["Cluster Grenade"], every=True)}
        for part in ("Primary Grenade", "Mini Grenades"):   # the small ones too: a second grenade throws its own 18
            one, two = both[1][part], both[2][part]
            self.assertEqual((one["in_turn"], two["in_turn"]), (1, 2))
            self.assertAlmostEqual(two["cast"], one["cast"] * 1.35, delta=one["cast"] * 0.01)
            self.assertAlmostEqual(two["mult"], one["mult"] * 2)
            self.assertAlmostEqual(two["cooldown"], one["cooldown"] * 2, delta=0.07)   # each spends a use
            self.assertEqual(two["mana"], one["mana"])   # paid once

    def test_a_skill_entered_twice_has_its_supports_once(self):
        line = "+1000 to maximum Mana if you have at least 3 Red Support Gems Socketed"
        fire = ("Fireball", "Heft", "Rage I")
        with contextlib.redirect_stderr(io.StringIO()):
            mana = []
            for groups in ([fire], [fire, fire], [fire, ("Fireball", "Heft")]):
                self.with_groups(*groups)
                mana.append(self.pob.with_settings({"customMods": line})["mana"])
        self.assertEqual(mana[0], mana[1])       # the copy adds none
        self.assertGreater(mana[2], mana[1])     # another skill does


class FullChannel(unittest.TestCase):
    def counted_at(self, skill, most):
        """A held skill is counted at all its stages unless the file says how many."""
        raw = BUILD.read_text(encoding="utf-8")
        got = {}
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            for stages in ("", "1", most):
                gem = ' '.join([f'<Gem nameSpec="{skill}" level="20" quality="0" enabled="true" enableGlobal1="true" enableGlobal2="true" count="1"',
                                f'skillStageCount="{stages}"' if stages else "", "/>"])
                file = Path(folder) / f"stages{stages}.xml"
                file.write_text(re.sub(r'<Gem nameSpec="Spark"[^>]*/>', gem, raw), encoding="utf-8")
                pob.load(file)
                got[stages] = pob.loadout("Endgame (lvl 90)")["base"]
        self.assertGreater(got[""]["dps"], 0)
        self.assertAlmostEqual(got[""]["dps"], got[most]["dps"], delta=got[most]["dps"] * 0.001)
        self.assertNotAlmostEqual(got[""]["dps"], got["1"]["dps"], delta=1)
        self.assertGreater(got[""]["crit_multi"], 1)

    def test_flameblast(self):
        self.counted_at("Flameblast", "10")   # one stage is quicker, ten hit harder

    def test_bonestorm(self):
        self.counted_at("Bonestorm", "20")   # one spike pays the whole shortest channel


class OnePoison(unittest.TestCase):
    def test_a_faster_poison_shows_its_rate_its_damage_and_its_shorter_life(self):
        """PoB shows only its own stack of Poisons; Lethal Venom and the like need the numbers of one."""
        helmet = "Rarity: RARE\nTest\nHewn Mask\nImplicits: 0\nAdds 50 to 50 Chaos Damage to Attacks\n"
        with Pob() as pob:
            pob.load(HERE.parent.parent / "examples/lightning-arrow-deadeye.xml")
            none = pob.swap(items=[{"slot": "Helmet", "raw": helmet}])
            plain = pob.swap(items=[{"slot": "Helmet", "raw": helmet + "100% chance to Poison on Hit\n"}])
            fast = pob.swap(items=[{"slot": "Helmet", "raw": helmet + "100% chance to Poison on Hit\nDamaging Ailments deal damage 50% faster\n"}])
        self.assertEqual(none["poison_chance"], 0)
        self.assertEqual(plain["poison_chance"], 100)
        self.assertGreater(plain["poison_one"], 0)
        self.assertAlmostEqual(fast["poison_rate"] - plain["poison_rate"], 0.5, places=2)
        gain = fast["poison_rate"] / plain["poison_rate"]
        self.assertAlmostEqual(fast["poison_one"] / plain["poison_one"], gain, delta=0.02)
        self.assertAlmostEqual(plain["poison_s"] / fast["poison_s"], gain, delta=0.02)

    def test_ignite_is_shown_before_the_cap_on_damage_over_time(self):
        """dot_dps stops at PoB's cap for all damage over time together, so it can't show what Ignite adds beside a huge Poison."""
        helmet = "Rarity: RARE\nTest\nHewn Mask\nImplicits: 0\nAdds 9000000 to 9000000 Chaos Damage to Attacks\n100% chance to Poison on Hit\nAdds 5000 to 5000 Fire Damage to Attacks\n"
        with Pob() as pob:
            pob.load(HERE.parent.parent / "examples/lightning-arrow-deadeye.xml")
            one = pob.swap(items=[{"slot": "Helmet", "raw": helmet}])
            two = pob.swap(items=[{"slot": "Helmet", "raw": helmet + "100% increased Ignite Magnitude\n"}])
        self.assertEqual(one["dot_dps"], two["dot_dps"])
        self.assertGreater(two["ignite_dps"], one["ignite_dps"] * 1.2)


class LegacyOfGold(unittest.TestCase):
    """PoB adds up item rarity before Mageblood's Legacies; Legacy of Gold is 45% (keyword/legacy-of-gold)."""

    def gain(self, typed: str) -> float:
        """What Legacy of Gold adds over Legacy of Jade, in a build with these lines typed in by hand."""
        belt = "Rarity: UNIQUE\nMageblood\nUtility Belt\nImplicits: 0\nLegacy of %s\n"
        text = (HERE.parent.parent / "examples/lightning-arrow-deadeye.xml").read_text(encoding="utf-8")
        block = f'<CustomModifierBlock enabled="true" title="Test">\n{typed}\n</CustomModifierBlock></ConfigSet>'
        with tempfile.TemporaryDirectory() as tmp, Pob() as pob:
            path = Path(tmp) / "typed.xml"
            path.write_text(text.replace("</ConfigSet>", block), encoding="utf-8")
            pob.load(path)
            jade, gold = (pob.swap(items=[{"slot": "Belt", "raw": belt % x}])["rarity"] for x in ("Jade", "Gold"))
        return gold - jade

    def test_its_rarity_is_counted(self):
        self.assertAlmostEqual(self.gain(""), 45, places=3)

    def test_a_build_with_that_rarity_typed_in_does_not_get_it_twice(self):
        self.assertAlmostEqual(self.gain("45% increased Rarity of Items found"), 0, places=3)


class Trouble(unittest.TestCase):
    def setUp(self):
        self.pob = Pob()
        self.addCleanup(self.pob.close)
        self.pob.load(BUILD)

    @unittest.skipUnless(hasattr(signal, "SIGSTOP"), "needs a signal Windows lacks")
    def test_a_stuck_call_ends_with_an_error(self):
        os.kill(self.pob.p.pid, signal.SIGSTOP)
        self.pob.timeout = 0.5
        with self.assertRaisesRegex(PobError, "did not answer 'describe' within 0.5 s"):
            self.pob.describe()
        with self.assertRaisesRegex(PobError, "PoB exited"):
            self.pob.describe()

    def test_pobs_own_error_is_shown(self):
        self.pob._stderr.write(b"luajit: something broke\n")
        self.pob.p.kill()
        with self.assertRaisesRegex(PobError, "exited during 'describe': luajit: something broke"):
            self.pob.describe()


class OneCalculation(unittest.TestCase):
    def test_it_shows_what_pobs_two_calculations_show(self):
        """Full DPS takes over the main skill's calculation instead of making it again (tools/pob/server.lua, once_only)."""
        def numbers(plain: str) -> list[dict]:
            with mock.patch.dict(os.environ, {"POE2_POB_WAIT": "0", "POE2_POB_PLAIN": plain}), Pob() as pob:
                pob.load(BUILD)
                near = [n["id"] for n in pob.view()["nodes"] if not n.get("granted")][:6]
                return [pob.eval(), *(pob.eval(remove=[i]) for i in near)]
        for one, two in zip(numbers("0"), numbers("1")):
            self.assertEqual(one.keys(), two.keys())
            for k, v in one.items():
                (self.assertAlmostEqual if isinstance(v, float) else self.assertEqual)(v, two[k], msg=k)


class Waiting(unittest.TestCase):
    """On Linux one PoB waits, and each Pob is a copy of it."""

    def numbers(self) -> dict:
        with Pob() as pob:
            return pob.load(BUILD)["base"]

    def test_a_copy_gives_the_same_numbers_as_a_pob_of_its_own(self):
        copied = self.numbers()
        with mock.patch.dict(os.environ, {"POE2_POB_WAIT": "0"}):
            with Pob() as pob:
                self.assertNotIsInstance(pob.p, pob_headless.Copied)
            self.assertEqual(self.numbers(), copied)

    @unittest.skipUnless(sys.platform == "linux", "only there")
    def test_copies_dont_touch_each_other_and_end_when_closed(self):
        with Pob() as a, Pob() as b:
            self.assertIsInstance(b.p, pob_headless.Copied)
            before = a.load(BUILD)["base"]
            b.load(BUILD)
            b.loadout("Endgame (lvl 90)", 90)
            self.assertEqual(a.eval(), before)
            pid = b.p.pid
        until = time.monotonic() + 5
        with contextlib.suppress(ProcessLookupError):
            while time.monotonic() < until:
                os.kill(pid, 0)
                time.sleep(0.02)
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    @unittest.skipUnless(sys.platform == "linux", "only there")
    def test_a_twin_has_the_same_build_open_and_shares_the_work(self):
        with Pob() as a:
            a.load(BUILD)
            a.loadout("Endgame (lvl 90)", 90)
            b = a.twin()
            with b:
                self.assertEqual(b.eval(), a.eval())
                self.assertEqual(a.costs([b]), a.costs())
                key = lambda r: sorted((n["id"], n["name"], sorted(n["unread"] or [])) for n in r["nodes"])
                self.assertEqual(key(a.inert([b])), key(a.inert()))
                b.load(BUILD)
                self.assertNotEqual(b.eval(), a.eval())
        with mock.patch.dict(os.environ, {"POE2_POB_WAIT": "0"}), Pob() as own:
            with self.assertRaises(PobError):
                own.twin()

    @unittest.skipUnless(sys.platform == "linux", "only there")
    def test_a_changed_pob_has_a_place_of_its_own_and_none_can_wait_in_anothers_folder(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(tempfile, "gettempdir", lambda: tmp):
            home = Path(tmp) / "pob"
            (home / "src").mkdir(parents=True)
            (home / "src" / "a.lua").write_text("x = 1")
            first = pob_headless._waiting_place(home, "abc")
            (home / "src" / "a.lua").write_text("x = 12")
            self.assertNotEqual(pob_headless._waiting_place(home, "abc"), first)
            first.parent.chmod(0o777)
            self.assertIsNone(pob_headless._waiting_place(home, "abc"))


class BossCheck(unittest.TestCase):
    def dps(self, loadout: str, level: int) -> int:
        with Pob() as pob:
            pob.load(BUILD)
            return round(pob.loadout(loadout, level)["base"]["dps"])

    def test_it_uses_live_numbers_of_the_loadout(self):
        said = out_of("ttk", "--pob", str(BUILD), "--element", "lightning")
        self.assertIn(f"PoB DPS {self.dps('Acts 1-2 (lvl 25)', 25):,} ", said)
        self.assertNotIn("9,999,999", said)
        self.assertIn("the loadout active in the file, level 25", said)
        said = out_of("ttk", "--pob", str(BUILD), "--element", "lightning", "--loadout", "Endgame (lvl 90)")
        self.assertIn(f"PoB DPS {self.dps('Endgame (lvl 90)', 90):,} ", said)

    def test_it_reads_only_that_loadouts_settings(self):
        a = ("ttk", "--pob", str(BUILD), "--element", "lightning")
        self.assertIn("vs PoB's 0%", out_of(*a))
        self.assertIn("vs PoB's 35%", out_of(*a, "--loadout", "Endgame (lvl 90)"))

    def test_saved_numbers_only_on_request_and_labelled(self):
        said = out_of("ttk", "--pob", str(BUILD), "--saved")
        self.assertIn("9,999,999", said)
        self.assertTrue(said.startswith("SAVED numbers"))

    def test_an_unknown_loadout_is_refused_with_the_names(self):
        with self.assertRaisesRegex(SystemExit, "no loadout 'Nope'; it has .*Endgame"):
            out_of("ttk", "--pob", str(BUILD), "--loadout", "Nope")


if __name__ == "__main__":
    unittest.main()
