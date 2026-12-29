#!/usr/bin/env python3
"""The data commands (tools/get.py) on made-up tables: what is kept, rebuilt or refused, and how the client's tables are read. No network.

  python tools/tests/test_get.py
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import client_tables  # noqa: E402
import datasets  # noqa: E402
import get  # noqa: E402
import keywords_build  # noqa: E402
import monsters  # noqa: E402
import setup_toolkit  # noqa: E402
from harness.components import data_fetch  # noqa: E402

PINS = {"aa": "1" * 12, "bb": "2" * 12}


def table(folder: Path, name: str, *rows: dict) -> None:
    with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as fh:
        out = csv.DictWriter(fh, list(rows[0]))
        out.writeheader()
        out.writerows(rows)


class Keeping(unittest.TestCase):
    """One made-up kind, "things", built from pins aa and bb, and "names", which reads it."""
    def setUp(self):
        self.data = Path(self.enterContext(tempfile.TemporaryDirectory())) / "data"
        (self.data / "things").mkdir(parents=True)
        (self.data / "names").mkdir()
        self.built = []

        def build(name, sources):
            def run(tmp):
                self.built.append(name)
                (self.data / name / "t.tsv").write_text(f"a\n{len(self.built)}\n", encoding="utf-8")
                datasets.stamp(self.data / name, [f"{s}@{datasets.pins()[s]}" for s in sources])
            return run
        self.kinds = {"things": get.Kind("", build("things", ("aa", "bb")), ("things",), "things/t.tsv", ("aa", "bb")),
                      "names": get.Kind("", build("names", ("aa",)), ("names",), "names/t.tsv", ("aa",), ("things",))}
        for target, name, value in ((get, "KINDS", self.kinds), (datasets, "DATA", self.data), (get, "fetch_pob", lambda: None),
                                    (datasets, "pins", lambda: dict(PINS)), (get, "in_git", lambda n: False)):
            self.enterContext(mock.patch.object(target, name, value))

    def go(self, *names, **how):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            failed = get.fetch_all(list(names), **how)
        return failed, said.getvalue()

    def test_builds_what_is_missing_once(self):
        self.assertEqual(get.state("things"), "missing")
        self.assertEqual(self.go("things")[0], 0)
        self.assertEqual(get.state("things"), "current")
        self.go("things")
        self.assertEqual(self.built, ["things"])
        self.go("things", again=True)
        self.assertEqual(self.built, ["things"] * 2)

    def test_a_moved_pin_and_a_damaged_file_are_rebuilt(self):
        self.go("things")
        with mock.patch.object(datasets, "pins", lambda: {**PINS, "bb": "3" * 12}):
            self.assertEqual(get.state("things"), "behind")
            self.go("things")
            self.assertEqual(get.state("things"), "current")
        self.go("things")
        (self.data / "things" / "t.tsv").write_text("by hand", encoding="utf-8")
        self.assertEqual(get.state("things"), "damaged")

    def test_a_fuller_table_is_kept_until_replace(self):
        (self.data / "things" / "t.tsv").write_text("mine", encoding="utf-8")
        datasets.stamp(self.data / "things", ["raw/own-capture.tsv", "aa@" + "1" * 12])
        self.assertIn("kept    things", self.go("things", again=True)[1])
        self.assertEqual((self.data / "things" / "t.tsv").read_text(encoding="utf-8"), "mine")
        self.assertIn("built   things", self.go("things", replace=True)[1])

    def test_a_kind_is_built_again_when_what_it_reads_changed(self):
        self.go("names")
        self.assertEqual(self.built, ["things", "names"])
        self.go("things", "names", again=False)
        self.assertEqual(len(self.built), 2)
        (self.data / "things" / "t.tsv").unlink()
        self.go("names")
        self.assertEqual(self.built, ["things", "names"] * 2)

    def test_one_failure_is_named_and_stops_only_what_needs_it(self):
        def broken(tmp):
            raise SystemExit("no such host")
        self.kinds["things"] = get.Kind("", broken, ("things",), "things/t.tsv", ("aa", "bb"))
        self.kinds["other"] = get.Kind("", lambda tmp: self.kinds["names"].build(tmp), ("names",), "names/t.tsv", ("aa",))
        failed, said = self.go("things", "names", "other")
        self.assertEqual(failed, 2)
        self.assertIn("FAILED  things: no such host", said)
        self.assertIn("FAILED  names: needs things", said)
        self.assertIn("built   other", said)


class ClientTables(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_monsters(self):
        res = {"rownum": 0, "Id": "None", **{f"c{n}": "[0]" for n in range(32)}}
        cold = {**res, "rownum": 1, "Id": "Cold", "c8": "[30]", "c14": "[15,90]", "c15": "[0,76]"}
        table(self.dir, "MonsterResistances", res, cold)
        table(self.dir, "MonsterTypes", {"Id": "Ape", "Armour": 5, "Evasion": "", "EnergyShieldFromLife": 7, "MonsterResistances": "[0,1]"})
        table(self.dir, "MonsterVarieties", {"Id": "M/Ape", "Name": "Big  Ape", "MonsterType": 0, "LifeMultiplier": 120, "DamageMultiplier": 90,
                                             "AttackSpeed": 1500, "MaximumAttackDistance": 9, "MovementSpeed": 37})
        rows, steps = (monsters.read(p) for p in monsters.from_export(self.dir, self.dir))
        self.assertEqual(list(rows[0].values()), ["M/Ape", "Big Ape", "Ape", "120", "90", "1500", "9", "37", "5", "0", "7", "Cold"])
        self.assertEqual([tuple(s.values()) for s in steps],
                         [("Cold", "cold", "normal", "0", "30"), ("Cold", "cold", "unique", "0", "15"), ("Cold", "cold", "unique", "76", "90")])
        del res["c31"]
        table(self.dir, "MonsterResistances", res)
        with self.assertRaises(SystemExit):
            monsters.from_export(self.dir, self.dir)

    def test_keywords_read_as_the_player_sees_them(self):
        table(self.dir, "KeywordPopups", {"Id": "Test", "Term": "Test", "Definition": "x"}, {"Id": "Empty", "Term": "Str", "Definition": ""},
              {"Id": "A", "Term": "Chill", "Definition": r'[Slow|Slows] a \"target\".\r\n\r\nBy [Cold].'},
              {"Id": "B", "Term": "Moon Rune", "Definition": "<<Icon>><rgb(1,2,3)>{Moon Rune}\\r\\n<font:'f'>{<italic>{Gains:}}"})
        rows = keywords_build.build(keywords_build.from_export(self.dir))
        self.assertEqual([(r["term"], r["text"]) for r in rows], [("Chill", 'Slows a "target".\nBy Cold.'), ("Moon Rune", "Moon Rune\nGains:")])

    def test_atlas_leaves_out_what_is_not_in_the_game(self):
        node = {"Name": "N", "AtlasSubTree": "", "IsKeystone": "", "IsNotable": "", "VariantType": "", "Stats": "[1]", **{f"Stat{n}Value": n for n in range(1, 8)}}
        table(self.dir, "AtlasPassiveSkillSubTrees", {"rownum": 0, "Id": "Breach"})
        table(self.dir, "Stats", {"Id": "s0"}, {"Id": "s1"})
        table(self.dir, "PassiveSkills", {**node, "Id": "RedX", "IsKeystone": 1, "VariantType": 3}, {**node, "Id": "RedXMultichoice1A_"},
              {**node, "Id": "AtlasBreach1", "AtlasSubTree": 0, "IsNotable": 1}, {**node, "Id": "AtlasBreachStart", "AtlasSubTree": 0, "Name": ""},
              {**node, "Id": "AtlasGenericSmall1"}, {**node, "Id": "WhiteOld", "Name": "[DNT-UNUSED] ?"}, {**node, "Id": "strength1"})
        self.assertEqual(client_tables.atlas_nodes(self.dir), [
            ["Core", "Red", "RedX", "N", "keystone/choice", "s1=1"], ["Core", "Red", "RedXMultichoice1A_", "N", "small/choice-option", "s1=1"],
            ["Breach", "", "AtlasBreach1", "N", "notable", "s1=1"]])


class StraightFromTheExport(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(client_tables, "DATA", self.dir))
        self.enterContext(mock.patch.object(client_tables.datasets, "stamp", lambda *a: None))
        table(self.dir, "Stats", *({"Id": i, "Semantic": 1, "IsLocal": "", "IsWeaponLocal": "", "IsVirtual": 1, "CannotGrantToMinion": ""} for i in ("speed_+%", "has_haste")))

    def rows(self, file):
        return [json.loads(x) for x in (self.dir / file).read_text(encoding="utf-8").splitlines()]

    def test_a_buff_names_its_stats(self):
        table(self.dir, "BuffDefinitions", {"Id": "haste", "Name": "Haste", "Description": "[Speed|Faster]", "Invisible": "", "CancelOnDeath": 1, "MergeMode": 13, "BuffLimit": 0, "BuffCategory": 1,
                                            "Implementation": "", "IsSkillBuff": "", "Current_Stat": "", "Maximum_Stat": 0, "Stats": "[0]", "Stats2": "[]", "GrantedFlags": "[]", "ConditionStats": "[1]"})
        client_tables.build_straight("buffs", self.dir)
        row, = self.rows("buffs/buffs.jsonl")
        self.assertEqual((row["text"], row["merge_mode"], row["most"], row["count_stat"], row["most_stat"], row["stats"]), ("Faster", 13, None, None, "speed_+%", {"gives": ["speed_+%"], "on you": ["has_haste"]}))
        client_tables.build_straight("client_stats", self.dir)
        self.assertEqual(client_tables.read_tsv(self.dir / "client-stats/stats.tsv")[1], {"id": "has_haste", "semantic": "1", "local": "0", "weapon_local": "0", "virtual": "1", "not_for_minions": "0"})

    def test_a_dialogue_line_says_which_flags_open_it(self):
        line = {"rownum": 0, "NPCKey": 0, "DialogueOption": "Trade", "Script": "", "[rid]_28": "[1]", "[rid]_44": "[]", "[rid]_60": "[0]"}
        table(self.dir, "QuestFlags", {"Id": "Met"}, {"Id": "NEVER_SET"})
        table(self.dir, "NPCs", {"Id": "npc/ann", "Name": "Ann", "QuestFlags": 0})
        table(self.dir, "NPCTalk", line)
        client_tables.build_straight("dialogue", self.dir)
        self.assertEqual(self.rows("npc-dialogue/lines.jsonl"), [{"id": 0, "npc": "npc/ann", "text": "Trade", "script": "", "flags": {"needs": ["NEVER_SET"], "sets": ["Met"]}}])
        table(self.dir, "NPCTalk", {**line, "[rid]_28": "[]", "[rid]_44": "[1]"})
        with self.assertRaises(SystemExit):   # the columns moved: better no table than a wrong one
            client_tables.build_straight("dialogue", self.dir)


class SpecialModifiers(unittest.TestCase):
    def test_the_first_tag_a_base_has_decides(self):
        mods = {"caster": {"spawn_weights": [{"tag": "ring", "weight": 0}, {"tag": "genesis_tree_caster", "weight": 1}]},
                "rune": {"spawn_weights": [{"tag": "soul", "weight": 0}]}}
        bases = {"r": {"item_class": "Ring", "tags": ["ring"]}, "b": {"item_class": "Belt", "tags": ["belt"]}}
        rows = get.special_rows({"breach_caster": ["r", "b"], "soul": ["b"]}, bases, mods)
        self.assertEqual([(r["list"], r["mods"], r["bases"]) for r in rows], [("breach_caster", ["caster"], ["b"]), ("soul", ["rune"], ["b"])])


class Names(unittest.TestCase):
    def test_every_list_of_kinds_agrees(self):
        self.assertEqual(data_fetch.KINDS, [*get.KINDS, "all", *get.OTHERS])
        checked = {f.removeprefix("data/") for f, _ in setup_toolkit.TABLES.values()}
        self.assertEqual([k for k, v in get.KINDS.items() if v.shows not in checked], [])

    def test_a_command_can_be_named_like_a_function(self):
        self.assertEqual([get._named(n) for n in ("get_monsters()", "get_monsters", "monsters", "tree-changes")],
                         ["monsters", "monsters", "monsters", "tree_changes"])
        with mock.patch.object(get, "fetch", lambda *a: a):
            self.assertEqual(get.get_monsters(again=True), ("monsters", True, False))


class AgentTool(unittest.TestCase):
    def setUp(self):
        self.logs = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(data_fetch, "LOGS", self.logs))
        self.enterContext(mock.patch.object(data_fetch, "WAIT", 0.5))

    def start(self, said):
        return mock.patch.object(data_fetch, "start", side_effect=lambda kind, again, log: log.write_text(said, encoding="utf-8"))

    def test_done_failed_and_still_running(self):
        with self.start("built   things\nEXIT 0\n"):
            self.assertEqual(data_fetch.fetch_data("prices").data, {"kind": "prices", "state": "done", "said": "built   things"})
        with self.start("FAILED  prices: no such host\nEXIT 1\n"), self.assertRaisesRegex(data_fetch.Problem, "no such host"):
            data_fetch.fetch_data("prices")
        with self.start("so far") as starts:
            self.assertEqual(data_fetch.fetch_data("prices").data["state"], "running")
            data_fetch.fetch_data("prices")
            (self.logs / "prices.log").write_text("built   prices\nEXIT 0\n", encoding="utf-8")
            self.assertEqual(data_fetch.fetch_data("prices").data["said"], "built   prices")
        self.assertEqual(starts.call_count, 1, "a running or just finished fetch was started twice")


if __name__ == "__main__":
    unittest.main()
