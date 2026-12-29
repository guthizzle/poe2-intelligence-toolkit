#!/usr/bin/env python3
"""Tests for blind picks (tools/blind_pick.py) on made-up numbers. Needs no PoB. Run: python tools/tests/test_blind_pick.py"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import blind_pick as bp  # noqa: E402
import records  # noqa: E402
import situations  # noqa: E402

STATS = {"dps": 1000.0, "ehp": 40000.0, "phys_max_hit": 3000, "fire_res": 75, "cold_res": 75, "lightning_res": 75, "chaos_res": 0, "move": 1.3, "area": 1.0,
         "stun_threshold": 1000, "mana_unreserved": 500, "mana_cost_ps": 100, "life_cost_ps": 0, "mana_regen": 50, "rarity": 100}
BUILD = """<PathOfBuilding2><Build level="95"><PlayerStat stat="FullDPS" value="1"/></Build><Notes>made by the new search</Notes>
<Tree activeSpec="2"><Spec title="Old try" nodes="1"/><Spec title="New search (lvl 95)" nodes="1,2"><URL>x</URL></Spec></Tree>
<Skills activeSkillSet="7"><SkillSet id="3" title="Old try"/><SkillSet id="7" title="New search (lvl 95)"/></Skills>
<Items activeItemSet="1"><Item id="4">worn</Item><Item id="5">left over from the new search</Item><ItemSet id="1" title="New search (lvl 95)"><Slot name="Belt" itemId="4"/></ItemSet></Items>
<Config activeConfigSet="1"><ConfigSet id="1" title="New search (lvl 95)"/></Config></PathOfBuilding2>"""


def measured(skills: dict | None = None, hit: float = 100.0, attribute: int = 10, lines: dict | None = None, checks=(), unread=(), where: dict | None = None, **stats) -> dict:
    """A made-up measurement; `where` changes numbers in one situation."""
    base = STATS | stats
    out = {name: dict(base) for name in ("as saved", *situations.SITUATIONS)}
    for name, changed in (where or {}).items():
        out[name] |= changed
    return out | {"main": "Slam", "hit": hit, "skills": skills or {}, "attribute_passives": attribute, "passives": [1], "lines": lines or {}, "melee": True,
                  "checks": list(checks), "unread": list(unread)}


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        (self.dir / "mine").mkdir()
        patch = mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir / "mine")})
        patch.start()
        self.addCleanup(patch.stop)
        records.forget()
        self.addCleanup(records.forget)

    def round(self, start: dict | None, *found: dict, job: str = "kill bosses", **more) -> dict:
        """Pack made-up builds. The first of `found` is made by tool@new, the second by tool@old."""
        by_name = dict(zip(("tool@new", "tool@old"), found)) | ({"start": start} if start else {})
        files = {}
        for name in by_name:
            files[name] = self.dir / f"{name}.xml"
            files[name].write_text(name, encoding="utf-8")

        def look(path, check):
            return copy.deepcopy(by_name[path.read_text(encoding="utf-8")])
        with mock.patch.object(bp, "copy_build", lambda src, loadout, title, dst: dst.write_bytes(src.read_bytes())), mock.patch.object(bp, "look", look):
            return bp.pack(job, files.get("start"), [(n, files[n], None) for n in by_name if n != "start"], **more)


class Hiding(Folder):
    def test_a_copy_keeps_one_loadout_and_no_trace_of_its_maker(self):
        out = bp.bare(BUILD, "Endgame (lvl 95)")
        self.assertNotIn("earch", out.replace("PathOfBuilding2", ""))
        self.assertNotIn("Old try", out)
        self.assertNotIn("PlayerStat", out)
        self.assertEqual(out.count('title="Endgame (lvl 95)"'), 4)
        self.assertIn('nodes="1,2"', out)
        self.assertIn("worn", out)

    def test_nothing_the_judge_reads_names_a_maker(self):
        row = self.round(measured(), measured(dps=1100, ehp=39000), measured(dps=1050, ehp=39500))
        self.assertEqual(row["state"], "waiting")
        seen = bp.sheet(bp.read(row["id"])) + (bp.folder(row["id"]) / "pack.json").read_text(encoding="utf-8") + bp.key_file(row["id"]).read_text(encoding="utf-8")
        self.assertNotIn("tool@", seen)
        self.assertEqual(sorted(p.name for p in bp.folder(row["id"]).iterdir()), ["A.xml", "B.xml", "pack.json", "start.xml"])
        self.assertEqual({p.stat().st_mtime for p in bp.folder(row["id"]).iterdir()}, {0})

    def test_the_labels_are_shuffled(self):
        found = set()
        for _ in range(20):
            row = self.round(measured(), measured(dps=1100, ehp=39000), measured(dps=1050, ehp=39500))
            found.add(bp.opened(row["id"])["A"])
        self.assertEqual(found, {"tool@new", "tool@old"})

    def test_a_job_that_names_a_candidate_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "gives the key away"):
            self.round(measured(), measured(), measured(), job="see whether tool got better")
        self.assertFalse(bp.folder().exists())

    def test_files_that_are_no_builds_are_packed_without_numbers(self):
        for n in "xy":
            (self.dir / f"{n}.md").write_text(n, encoding="utf-8")
        row = bp.pack("explain a craft", None, [("one", self.dir / "x.md", None), ("two", self.dir / "y.md", None)])
        self.assertEqual(row["state"], "waiting")
        self.assertIn(row["id"], bp.sheet(row))

    def test_a_failed_round_leaves_nothing_behind(self):
        with mock.patch.object(bp, "settled", side_effect=ValueError):   # after the copies are made, before the round is saved
            with self.assertRaises(ValueError):
                self.round(measured(), measured(), measured())
        self.assertEqual(bp.rounds(), [])


class Warned(unittest.TestCase):
    def kinds(self, new: dict, was: dict | None = None, **more) -> list[str]:
        return [k for k, _ in bp.warnings(new, was or measured(), **more)]

    def test_the_faults_of_the_first_blind_checks_are_found(self):
        self.assertEqual(self.kinds(measured()), [])
        self.assertEqual(self.kinds(measured(skills={"Bosskiller": 700}), measured(skills={"Bosskiller": 900})), ["other-skill"])
        self.assertEqual(self.kinds(measured(), measured(skills={"Bosskiller": 900})), ["other-skill"])
        self.assertEqual(self.kinds(measured(dps=1100, where={"standing still": {"dps": 910}})), ["situation"])
        self.assertEqual(self.kinds(measured(dps=1100, hit=96)), ["weaker-hit"])
        self.assertEqual(self.kinds(measured(ehp=39687), life_goal=40000), ["life"])
        self.assertEqual(self.kinds(measured(ehp=37000)), ["life"])
        self.assertEqual(self.kinds(measured(fire_res=70)), ["resistance"])
        self.assertEqual(self.kinds(measured(mana_cost_ps=120)), ["mana"])
        self.assertEqual(self.kinds(measured(attribute=20)), ["long-way"])
        self.assertEqual(self.kinds(measured(unread=["Odd (5): what"])), ["unread"])

    def test_passives_pob_overrates_are_named(self):
        for line in ("20% increased Damage with Hits against targets on targets within 2 metres", "10% of Damage is taken from Mana before Life", "50% chance to Knock Back Bleeding Enemies with Hits"):
            self.assertEqual(self.kinds(measured(lines={"7": ["Some Passive", line]})), ["overrated"], line)
            self.assertEqual(self.kinds(measured(lines={"7": ["Some Passive", line]}), measured(lines={"7": ["Some Passive", line]})), [])

    def test_only_faults_the_current_build_lacks_count(self):
        idle, wrong = {"id": "idle-passive:3", "level": "info", "what": "Banner Duration: changes nothing"}, {"id": "mana:out", "level": "fail", "what": "runs dry"}
        self.assertEqual(self.kinds(measured(checks=[idle, wrong])), ["idle", "build-check"])
        self.assertEqual(self.kinds(measured(checks=[idle, wrong]), measured(checks=[idle, wrong])), [])

    def test_every_kind_is_explained(self):
        self.assertLessEqual({"other-skill", "situation", "weaker-hit", "life", "resistance", "mana", "long-way", "overrated", "unread", "build-check", "idle"}, set(bp.FAULTS))


class Settled(Folder):
    def test_better_at_everything_needs_no_judge(self):
        row = self.round(measured(), measured(dps=1100, hit=110), measured(dps=1050, hit=105))
        self.assertEqual(row["state"], "settled")
        won = next(v for v in row["versions"] if v["label"] == row["pick"])
        self.assertEqual(won["source"], "tool@new")
        self.assertFalse(bp.key_file(row["id"]).exists())

    def test_the_same_numbers_need_no_judge(self):
        self.assertEqual(self.round(measured(), measured(dps=1005), measured())["pick"], "start")

    def test_a_warning_or_a_trade_needs_one(self):
        self.assertEqual(self.round(measured(), measured(dps=1100, hit=110, unread=["Odd (5): what"]), measured())["state"], "waiting")
        self.assertEqual(self.round(measured(), measured(dps=1100, hit=110, move=1.2), measured())["state"], "waiting")

    def test_a_resistance_below_zero_is_compared_in_points(self):
        self.assertEqual(self.round(measured(chaos_res=-30), measured(chaos_res=-20), measured(chaos_res=-30))["state"], "settled")
        self.assertEqual(self.round(measured(chaos_res=-30), measured(chaos_res=-40, dps=1100, hit=110), measured(chaos_res=-30))["state"], "waiting")


class Picked(Folder):
    def packed(self) -> tuple[dict, str]:
        row = self.round(measured(), measured(dps=1100, ehp=39000), measured(dps=1050, ehp=39500))
        return row, next(x for x, s in bp.opened(row["id"]).items() if s == "tool@old")

    def test_a_pick_opens_the_key_and_stays(self):
        row, old = self.packed()
        done = bp.pick(row["id"], old.lower(), "tougher", "likely", "nothing", [f"{old} breaks-play: one more button"])
        self.assertEqual({v["label"]: v["source"] for v in done["versions"]}[old], "tool@old")
        self.assertTrue(done["blind"])
        self.assertFalse(bp.key_file(row["id"]).exists())
        with self.assertRaisesRegex(SystemExit, "picked already"):
            bp.pick(row["id"], "start", "changed my mind", "sure", "nothing")

    def test_a_wrong_fault_is_taken_back_and_the_pick_stays(self):
        row, old = self.packed()
        with self.assertRaisesRegex(SystemExit, "isn't picked yet"):
            bp.amend(row["id"], f"{old} idle", "it works")
        bp.pick(row["id"], old, "tougher", "likely", "nothing", [f"{old} idle: Cheap Spells", f"{old} idle: Old Gem"])
        with self.assertRaisesRegex(SystemExit, "fits 2 faults.*Cheap Spells"):
            bp.amend(row["id"], f"{old} idle", "it works")
        bp.amend(row["id"], f"{old} idle: cheap", "it lowers three costs")
        text = bp.sheet(bp.read(row["id"]))
        self.assertRegex(text, r"idle \(taken back\): Cheap Spells \(taken back \d{4}-\d\d-\d\d, was by judge: it lowers three costs\)")
        self.assertEqual(bp.read(row["id"])["pick"], old)
        self.assertRegex(bp.score("tool"), r"idle \| 0 \| 1 ")
        self.assertEqual(records.lost(), [])

    def test_a_wrong_answer_opens_nothing(self):
        row, old = self.packed()
        for choice, faults in (("Z", []), (old, ["A nonsense: x"]), (old, ["no colon"])):
            with self.assertRaises(SystemExit):
                bp.pick(row["id"], choice, "why", "sure", "nothing", faults)
        self.assertEqual(bp.read(row["id"])["state"], "waiting")
        self.assertTrue(bp.key_file(row["id"]).exists())

    def test_the_count_comes_from_the_database_and_keeps_what_was_known_apart(self):
        for knew in ("nothing", "nothing", "saw version B before"):
            row, old = self.packed()
            bp.pick(row["id"], old, "tougher", "likely", knew, [f"{old} idle: a gem"])
        self.round(measured(), measured(dps=1100, hit=110), measured(dps=1050, hit=105))
        text = bp.score("tool")
        self.assertRegex(text, r"tool@old \| 4 \| 2 \| 1 \| 0 \| 0")
        self.assertRegex(text, r"tool@new \| 4 \| 0 \| 0 \| 1 \| 0")
        self.assertIn("more than once: idle", text)
        self.assertIn("No blind pick", bp.score("another"))
        con = records.connect("blind-picks")
        self.assertEqual(con.execute("select count(*) from blind_version where picked = 1 and source = 'tool@old'").fetchone()[0], 3)
        self.assertEqual(records.lost(), [])

    def test_a_round_that_waits_is_in_the_database_without_its_makers(self):
        self.packed()
        con = records.connect("blind-picks")
        self.assertEqual({s for s, in con.execute("select source from blind_version")}, {None})


if __name__ == "__main__":
    unittest.main()
