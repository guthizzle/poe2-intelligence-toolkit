#!/usr/bin/env python3
"""Tests for get_build: on made-up PoB files. Real ones: test_real_builds.py; PoB running: test_live_builds.py.
Run: python harness/tests/test_builds.py"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import core  # noqa: E402
from harness.components import builds  # noqa: E402
import builds as saved  # noqa: E402
import pob_headless  # noqa: E402
import records  # noqa: E402
from own_data import needs  # noqa: E402

TOOL = builds.TOOLS[0]

ITEM = """<Item id="1">
Rarity: RARE
Test Veil
Vile Robe
Prefix: {range:0.5}SomeMod
Quality: 20
Sockets: S
Rune: Iron Rune
Rune: None
Implicits: 1
{enchant}{rune}10% increased Armour
{tags:life}{prefix}{range:0.25}+(10-20) to maximum Life
{crafted}5% increased Cast Speed
Corrupted
</Item><Item id="2">
Rarity: UNIQUE
Old Hat
Tribal Mask
Variant: Old
Variant: New
Selected Variant: 2
Implicits: 0
{variant:1}+1 to Strength
{variant:2}+2 to Strength
(3-5)% increased Mana
</Item><Item id="3">
Rarity: MAGIC
Big Life Flask of Things
Implicits: 0
</Item>"""


def pob(titles=("Low (lvl 20)", "High (lvl 90)"), active=(2, 2, 2), dps="1234.567", tree="1_0", extra_tree="", items=ITEM):
    """A made-up build with one tree, skill set and item set per title. active: skill set, item set, tree."""
    t = [f'title="{x}"' if x else "" for x in titles]
    skills = "".join(
        f'<SkillSet id="{n}" {x}><Skill enabled="true" includeInFullDPS="true"><Gem nameSpec="Spark" level="{n}" quality="20"/>'
        '<Gem nameSpec="Pierce III" gemId="Metadata/Items/Gems/SupportGemPierce" level="1" quality="0"/></Skill>'
        '<Skill enabled="false"><Gem nameSpec="Blink" level="3" quality="0"/></Skill>'
        '<Skill enabled="true" source="Default Attack"><Gem nameSpec="Punch"/></Skill></SkillSet>' for n, x in enumerate(t, 1))
    sets = "".join(f'<ItemSet id="{n}" {x}><Slot name="Helmet" itemId="{2 if n == 1 else 1}"/><Slot name="Ring 1" itemId="0"/>'
                   '</ItemSet>' for n, x in enumerate(t, 1))
    specs = "".join(f'<Spec {x} treeVersion="{tree}" classId="7" ascendClassId="1" nodes="5,6,7"><Sockets>'
                    '<Socket nodeId="5" itemId="3"/><Socket nodeId="99" itemId="2"/></Sockets></Spec>' for x in t)
    stat = f'<PlayerStat stat="FullDPS" value="{dps}"/>' if dps is not None else ""
    return (f'<?xml version="1.0" encoding="UTF-8"?><PathOfBuilding2><Build className="Sorceress" ascendClassName="Stormweaver" '
            f'level="90">{stat}<PlayerStat stat="Life" value="1500"/><PlayerStat stat="EnergyShield" value="0"/></Build>'
            f'<Skills activeSkillSet="{active[0]}">{skills}</Skills><Items activeItemSet="{active[1]}">{items}{sets}</Items>'
            f'<Tree activeSpec="{active[2]}">{specs}{extra_tree}</Tree></PathOfBuilding2>')


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(tmp.name)
        self.root = self.top / "poe2"
        self.pc = self.top / "pc"
        self.paths = {}
        for patch in (mock.patch.dict(os.environ, {"POE2_PROJECT_FILES": f"{self.root}/", "POE2_DATA_DIR": str(self.root)}),
                      mock.patch.object(builds, "local_paths", lambda: self.paths)):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(records.forget)

    def put(self, where, text=None):
        path = self.root / where if not isinstance(where, Path) else where
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(pob() if text is None else text, encoding="utf-8")
        return path

    def ask(self, name=None, **args):
        out = core.call(TOOL, {**({"name": name} if name else {}), "numbers_from": "saved", **args}, log=False)
        self.assertNotIn(str(self.top), json.dumps(out), "a folder on this machine leaked")
        return out

    def ok(self, *a, **k):
        out = self.ask(*a, **k)
        self.assertEqual(out["status"], "ok", out["error"])
        return out

    def codes(self, out):
        return {w["code"] for w in out["warnings"]}


class Finding(Case):
    def test_no_folders(self):
        out = self.ok()
        self.assertEqual(out["data"]["builds"], [])
        self.assertIn("doesn't mean", out["data"]["note"])
        self.assertIn("source_unavailable", self.codes(out))
        self.assertTrue(out["sources"])
        self.assertEqual(self.ask("anything")["status"], "unavailable")
        self.assertEqual(self.ask(part="gear")["status"], "invalid")

    def test_list(self):
        self.put("builds/Witch/Toad One/Toad One - dev.xml")
        self.put("builds/Witch/Toad One/deep/not listed.xml")
        self.put("lich-mana/Lich - dev.xml")
        saved.save_entry({"id": "toad-one", "name": "Toad One", "files": [{"path": "builds/Witch/Toad One/Toad One - dev.xml"}]})
        saved._save("build-status", saved.row("BS", build="toad-one", status="picked", why="It clears."))
        got = self.ok()["data"]["builds"]
        self.assertEqual(got, [{"name": "Toad One", "class": "Witch", "state": "picked. It clears.", "files": ["Toad One - dev.xml"]},
                               {"name": "Mana Stacking Lich", "class": "Witch", "files": ["Lich - dev.xml"]}])

    def test_names(self):
        self.put("builds/Witch/Toad One/Toad One - dev.xml")
        self.put("builds/Monk/Toad One Again/x.xml")
        self.put("builds/Shadow/Pair/first.xml")
        self.put("builds/Shadow/Pair/second.xml")
        self.assertEqual(self.ok("toad-one")["data"]["name"], "Toad One")  # exact beats part
        self.assertEqual(self.ok("toads monk")["data"]["name"], "Toad One Again")
        self.assertEqual(self.ask("toad")["error"]["choices"], ["Toad One Again", "Toad One"])
        out = self.ask("pair")
        self.assertEqual((out["status"], out["error"]["choices"]), ("ambiguous", ["first.xml", "second.xml"]))
        out = self.ok("second.xml")
        self.assertEqual(self.ok(**out["more"]["next"]["args"])["data"]["file"], "second.xml")
        for name in ("zzz", "-1", "你好", "toad zzz"):
            out = self.ask(name)
            self.assertEqual(out["status"], "not_found")
            self.assertIn("source_unavailable", self.codes(out))  # their PC's folder was not looked in

    @needs("own projects")
    def test_a_sub_project_is_pointed_to(self):
        self.put("builds/Witch/Toad One/a.xml")
        self.assertEqual(self.ask("chayula poison monk")["error"]["retry"]["args"],
                         {"ref": "projects/chayula-poison-monk/README"})

    def test_pob_folder_on_the_pc(self):
        self.paths["pob_builds_dir"] = str(self.pc)
        self.put(self.pc / "Loose.xml")
        self.put(self.pc / "1.0" / "Witch" / "Toad One - dev.xml")
        self.put(self.pc / "0.5" / "Witch" / "Twice.xml")
        self.put(self.pc / "1.0" / "Witch" / "Twice.xml")
        self.put(self.pc / "a" / "b" / "c" / "d" / "Too deep.xml")
        self.assertEqual({b["name"] for b in self.ok()["data"]["builds"]}, {"Loose", "Toad One", "Twice"})
        out = self.ok("toad one")
        self.assertEqual((out["sources"][0]["path"], out["data"]["files"]), ("1.0/Witch/Toad One - dev.xml", ["Toad One - dev.xml"]))
        choices = self.ask("twice")["error"]["choices"]
        self.assertEqual(choices, ["0.5/Witch/Twice.xml", "1.0/Witch/Twice.xml"])
        out = self.ok(choices[1])
        self.assertEqual(self.ok(**out["more"]["next"]["args"])["sources"][0]["path"], choices[1])

    def test_paths_stay_inside(self):
        good = self.put("builds/Witch/Toad One/a.xml")
        outside = self.put(self.top / "secret.xml")
        self.assertEqual(self.ok(str(good))["data"]["name"], "Toad One")
        self.assertEqual(self.ok("builds\\Witch\\Toad One\\a.xml")["data"]["name"], "Toad One")
        for bad in (str(outside), "../secret.xml", "builds/../../secret.xml", "/etc/passwd", "../../etc/passwd"):
            self.assertEqual(self.ask(bad)["status"], "invalid", bad)
        self.assertEqual(self.ask("builds/none.xml")["status"], "not_found")
        self.assertEqual(self.ask("builds/" + "x" * 5000 + ".xml")["status"], "not_found")
        if os.name != "nt":
            self.assertEqual(self.ask("C:/Users/someone/a.xml")["status"], "unavailable")
        try:
            (good.parent / "link.xml").symlink_to(outside)
        except OSError:
            self.skipTest("no links on this machine")
        self.assertEqual(self.ask("link.xml")["status"], "invalid")
        self.assertEqual(self.ask("builds/Witch/Toad One/link.xml")["status"], "invalid")


class Reading(Case):
    def build(self, text=None):
        return self.put("builds/Sorceress/Test Build/Test Build - dev.xml", text)

    def test_saved_numbers_belong_to_the_active_loadout(self):
        self.build()
        out = self.ok("test build")
        d = out["data"]
        self.assertEqual((d["loadout"], d["level"], d["ascendancy"]), ("High (lvl 90)", 90, "Stormweaver"))
        self.assertEqual((d["numbers"]["full_dps"], d["numbers"]["life"], d["numbers"]["es"]), (1234.57, 1500, 0))
        self.assertIn("saved in the build file", d["numbers"]["source"])
        self.assertNotIn("mana", d["numbers"])  # not in the file: left out, not 0
        self.assertLessEqual({"pob_not_game"}, self.codes(out))
        out = self.ok("test build", loadout="low")
        self.assertEqual((out["data"]["numbers"], out["data"]["level"]), (None, 20))
        self.assertLessEqual({"pob_not_game", "numbers_missing"}, self.codes(out))

    def test_full_dps_of_zero_is_missing(self):
        for dps in (None, "0", "nan", "x"):
            self.build(pob(dps=dps))
            out = self.ok("test build")
            self.assertIsNone(out["data"]["numbers"]["full_dps"], dps)
            self.assertIn("numbers_missing", self.codes(out))

    def test_mixed_sets_when_saved(self):
        for active in ((1, 2, 2), (2, 1, 2), (2, 2, 1)):
            self.build(pob(active=active))
            d = self.ok("test build")["data"]
            self.assertEqual((d["loadout"], d["numbers"]["full_dps"]), (builds.AS_SAVED, 1234.57))
            for title in ("low", "high"):
                self.assertIsNone(self.ok("test build", loadout=title)["data"]["numbers"])

    def test_loadouts(self):
        self.build(pob(titles=("",), active=(1, 1, 1)))
        self.assertEqual(self.ok("test build")["data"]["loadouts"], [builds.AS_SAVED])
        self.build(pob(titles=("Snap {1}", "Comet {2}")))
        self.assertEqual(self.ok("test build", loadout="snap")["data"]["skills"][0]["skill"], "Spark 1/20")
        self.build(pob(extra_tree='<Spec title="Alone" treeVersion="1_0" nodes="1"/>'))
        self.assertEqual(self.ok("test build")["data"]["loadouts"], ["Low (lvl 20)", "High (lvl 90)"])  # a tree with no gear
        self.assertEqual(self.ask("test build", loadout="lvl")["status"], "ambiguous")
        out = self.ask("test build", loadout="zzz")
        self.assertEqual((out["status"], out["error"]["choices"]), ("invalid", ["Low (lvl 20)", "High (lvl 90)"]))

    def test_old_tree_is_stale(self):
        self.build(pob(tree="0_5"))
        out = self.ok("test build")
        self.assertTrue(out["trust"]["stale"])
        self.assertEqual(out["sources"][0]["game_version"], "0.5")
        self.assertIn("stale", self.codes(out))

    def test_skills_and_gear(self):
        self.build()
        d = self.ok("test build")["data"]
        self.assertEqual(d["skills"], [{"skill": "Spark 2/20", "supports": ["Pierce III"], "full_dps": True},
                                       {"skill": "Blink 3/0", "supports": [], "full_dps": False, "off": True}])
        self.assertEqual(d["gear"], {"Helmet": "Test Veil, Vile Robe", "Jewel in node 5": "Big Life Flask of Things"})
        d = self.ok("test build", part="gear")["data"]
        self.assertEqual(d["jewels_in_sockets_not_taken"], 1)
        self.assertEqual(d["gear"][0], {
            "slot": "Helmet", "name": "Test Veil", "rarity": "rare", "base": "Vile Robe", "quality": "20", "sockets": "S",
            "runes": ["Iron Rune"], "implicits": ["(enchant) (rune) 10% increased Armour"],
            "mods": ["+(10-20) to maximum Life [roll: 0.25]", "(crafted) 5% increased Cast Speed"], "state": ["Corrupted"]})
        old = self.ok("test build", part="gear", loadout="low")["data"]["gear"][0]
        self.assertEqual(old["mods"], ["+2 to Strength", "(3-5)% increased Mana [roll: not saved]"])
        self.build(pob(items=ITEM.replace('id="1"', 'id="77"')))
        self.assertIn("partial_data", self.codes(self.ok("test build", part="gear")))

    def test_without_pob_the_checks_are_said_to_be_skipped(self):
        self.build()
        import obtainable
        import tree_path
        with mock.patch.object(obtainable, "POB", self.top / "none"), mock.patch.object(tree_path, "TREE", self.top / "none"):
            out = self.ok("test build")
            self.assertEqual(out["data"]["check_1_0"], {"done": False})
            self.assertIn("was skipped", next(w["text"] for w in out["warnings"] if w["code"] == "pob_unavailable"))
            out = self.ok("test build", part="tree")
            self.assertEqual(out["data"]["tree"]["node_ids"], ["5", "6", "7"])
            self.assertIn("pob_unavailable", self.codes(out))

    def test_with_pob_only_this_loadouts_faults_are_reported(self):
        self.build()
        import obtainable
        hits = {("FAIL", "gem", "Spark", "gone"): {"High (lvl 90)"}, ("FAIL", "gem", "Snap", "gone"): {"Low (lvl 20)"}}
        with mock.patch.object(obtainable, "POB", self.top), mock.patch.object(obtainable, "check_file", return_value=hits):
            out = self.ok("test build")
        self.assertEqual((out["data"]["check_1_0"]["done"], out["data"]["check_1_0"]["fail"]), (True, ["gem Spark: gone"]))
        self.assertIn("not_obtainable", self.codes(out))

    def test_hostile_files(self):
        bomb = '<!DOCTYPE a [<!ENTITY x "xx"><!ENTITY y "&x;&x;">]>'
        for text in (pob().replace("<PathOfBuilding2>", bomb + "<PathOfBuilding2>"), "<PathOfBuilding2>", "", "<html/>",
                     "<PathOfBuilding2/>", pob().replace("PathOfBuilding2>", "PathOfBuilding>")):
            self.build(text)
            out = self.ask("test build")
            self.assertEqual((out["status"], out["error"]["code"]), ("error", "bad_file"), text[:40])
        self.build().write_bytes(pob().replace("UTF-8", "UTF-16").encode("utf-16"))
        self.assertEqual(self.ask("test build")["error"]["code"], "bad_file")
        self.build()
        with mock.patch.object(builds, "MAX_BYTES", 100):
            self.assertEqual(self.ask("test build")["error"]["code"], "bad_file")
        self.build("<PathOfBuilding2><Build/></PathOfBuilding2>")  # next to nothing in it, but readable
        for part in ("summary", "skills", "gear", "tree"):
            self.assertIsNone(self.ok("test build", part=part)["data"].get("numbers"))


class FakePob:
    """Path of Building's answers, without it."""
    commit, sources = "abc123", [{"name": "Snap", "dps": 1.0, "count": 1}, {"name": "Comet", "dps": 9.0, "count": 3}]
    titles, fail, level = ["Low (lvl 20)", "High (lvl 90)", "No level"], None, 62

    def __init__(self, timeout):
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def got(self, dps, level):
        base = dict.fromkeys(builds.LIVE.values(), 5) | {"dps": dps}
        return {"base": base, "context": {"class": "Witch", "ascendancy": "", "level": level}}

    def load(self, path):
        if self.fail:
            raise self.fail
        return self.got(1, self.level)

    def loadouts(self):
        return self.titles

    def loadout(self, name, level=None):
        level = level or pob_headless.level_in(name)
        return self.got(10, level or self.level) | {"level_from": "title" if level else "kept"}

    def view(self):
        return {"sources": self.sources}

    def parts(self):
        return []


class LiveNumbers(Case):
    def live(self, text=None, **patch):
        self.put("builds/Sorceress/Test Build/Test Build - dev.xml", text)
        fake = type("Pob", (FakePob,), patch)

        def ask(**args):
            with mock.patch("pob_headless.Pob", fake), mock.patch("fights.facts", return_value={}), mock.patch("fights.leaves_out", return_value=["the Mirage"]):
                return self.ok("test build", numbers_from="live", **args)
        return ask

    def test_the_chosen_loadout_is_worked_out_at_its_own_level(self):
        d = self.live()(loadout="low")["data"]
        self.assertEqual((d["numbers"]["full_dps"], d["numbers"]["for_this_loadout"]), (10, True))
        self.assertEqual((d["level"], d["class"], d["ascendancy"]), (20, "Witch", None))
        self.assertEqual(d["numbers"]["full_dps_from"], [{"skill": "Comet", "dps": 9, "count": 3}, {"skill": "Snap", "dps": 1}])
        self.assertIn("abc123", d["numbers"]["source"])
        self.assertEqual(d["numbers"]["full_dps_leaves_out"], ["the Mirage"])

    def test_a_loadout_without_a_level_says_which_was_used(self):
        out = self.live(pob(titles=("No level", "High (lvl 90)")))(loadout="no level")
        self.assertIn("level 62", next(w["text"] for w in out["warnings"] if w["code"] == "partial_data"))

    def test_nothing_ticked_is_no_full_dps(self):
        out = self.live(sources=[])()  # PoB then gives the main skill's own damage in the same place
        self.assertIsNone(out["data"]["numbers"]["full_dps"])
        self.assertIn("numbers_missing", self.codes(out))

    def test_when_pob_fails_the_saved_numbers_come_with_a_warning(self):
        for patch in ({"fail": pob_headless.PobError("PoB exited")}, {"fail": BrokenPipeError()}, {"titles": ["Other"]}):
            out = self.live(**patch)()
            self.assertEqual(out["data"]["numbers"]["full_dps"], 1234.57)
            self.assertIsNone(out["data"]["numbers"]["for_this_loadout"])
            self.assertIn("No live numbers", next(w["text"] for w in out["warnings"] if w["code"] == "pob_unavailable"))
            self.assertIsNone(self.live(**patch)(loadout="low")["data"]["numbers"])

    def test_saved_never_starts_pob(self):
        with mock.patch("pob_headless.Pob", side_effect=AssertionError):
            self.put("builds/Sorceress/Test Build/Test Build - dev.xml")
            self.assertEqual(self.ok("test build")["data"]["numbers"]["full_dps"], 1234.57)


class GalleryPage(Case):
    def setUp(self):
        super().setUp()
        self.file = self.put("builds/Monk/Pair One/a.xml", pob(dps="5"))
        self.put("builds/Monk/Pair Two/b.xml", pob(dps="6"))
        st = {"dps": 100.0, "ehp": 2, "life": 3, "es": 0, "rarity": 9}
        version = lambda t, name, dps: {"title": t, "name": name, "cls": "Monk", "asc": "Invoker", "lvl": 33, "st": st | {"dps": dps},  # noqa: E731
                                        "notes": [], "pts": 12, "pas": [[0, 5, 0, 0], [1, 6, 2, 1]]}
        titles = ("Low (lvl 20)", "High (lvl 90)")
        page = {"nodes": [{"n": "Big", "k": "k"}, {"n": "Good", "k": "n"}], "build": {
            "id": "pair", "main": 0, "buttons": "One", "catch": "All curses up.",
            "v": [version(t, f"{who}: {t}", dps + n) | {"pob": pob} for who, dps, pob in (("A", 100, "a.xml"), ("B", 200, "b.xml")) for n, t in enumerate(titles)]}}
        saved.save_entry({"id": "pair", "name": "Pair", "files": [{"path": "builds/Monk/Pair One/a.xml", "label": "A"}, {"path": "builds/Monk/Pair Two/b.xml", "label": "B"}]})
        self.page = self.put("build-gallery/data/builds/pair.json", json.dumps(page))
        self.when(self.page, 100)

    def when(self, path, later):
        at = self.file.stat().st_mtime + later
        os.utime(path, (at, at))

    def test_numbers_for_every_loadout_of_the_right_file(self):
        d = self.ok("pair one")["data"]
        self.assertEqual((d["loadout"], d["numbers"]["full_dps"], d["buttons"]["text"]), ("Low (lvl 20)", 100, "One"))
        self.assertEqual(d["numbers"]["notes"], ["All curses up."])
        self.assertIn("builds page", d["numbers"]["source"])
        self.assertEqual(self.ok("pair one", loadout="high")["data"]["numbers"]["full_dps"], 101)
        d = self.ok("pair two")["data"]  # the main version is in the other file
        self.assertEqual((d["loadout"], d["numbers"]["full_dps"]), ("High (lvl 90)", 201))
        self.assertEqual(self.ok("pair two", loadout="B: Low (lvl 20)")["data"]["numbers"]["full_dps"], 200)

    def test_tree_names(self):
        t = self.ok("pair one", part="tree")["data"]["tree"]
        self.assertEqual((t["points"], t["keystones"], t["notables"]), (12, ["Big"], ["Good (weapon set 2) (granted, no point)"]))

    def test_page_older_than_the_file(self):
        self.when(self.page, -100)
        out = self.ok("pair one", loadout="high")
        self.assertEqual(out["data"]["numbers"]["full_dps"], 5)  # the file's own
        self.assertIn("file_changed_since", self.codes(out))
        self.assertIsNone(self.ok("pair one", loadout="low")["data"]["numbers"])

    def test_broken_page(self):
        self.page.write_text("<html>", encoding="utf-8")
        out = self.ok("pair one")
        self.assertEqual(out["data"]["numbers"]["full_dps"], 5)
        self.assertIn("source_unavailable", self.codes(out))


if __name__ == "__main__":
    unittest.main()
