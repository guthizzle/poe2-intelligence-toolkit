#!/usr/bin/env python3
"""Tests atlas_trees.py with a made-up tree: the nodes from client tables, the order of points, what farms.json may say, the tab's data and pictures.

  python tools/tests/test_atlas_trees.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import atlas_trees as A  # noqa: E402

DESCRIBED = '''no_description hidden_stat
description
\t1 map_spirits_+%
\t2
\t\t1|# "{0}% more [Spirit|Spirits]"
\t\t#|-1 "{0}% fewer Spirits" negate 1
\tlang "German"
\t1
\t\t# "{0}% mehr Geister"
description
\t1 map_tenths
\t1
\t\t# "Lasts {0} seconds" divide_by_one_hundred 1
'''


def passive(gid: int, name: str, tree: str = "", **more) -> dict:
    return {"PassiveSkillGraphId": str(gid), "Name": name, "AtlasSubTree": tree, "Requirement": "", "IsRootOfAtlasTree": False, "IsKeystone": False, "IsNotable": False,
            "IsFree": False, "Icon_DDSFile": "Art/Icon.dds", **more}


PASSIVES = [passive(1, "Start", IsRootOfAtlasTree=True), passive(2, "Small"), passive(3, "Goal", IsNotable=True), passive(4, "Locked", Requirement="7"), passive(5, "Choice", IsNotable=True),
            passive(6, "Bad deal"), passive(8, "Gift", IsFree=True), passive(50, "Choice: Left"), passive(51, "Choice: Right"), passive(20, "League start", "3", IsRootOfAtlasTree=True)]
SUBTREES = [{"rownum": "3", "Id": "Breach", "IllustrationX": "10", "IllustrationY": "-20", "UI_Image": "Art/AtlasScreen/BreachActive", "UI_Background": "Art/AtlasScreen/BreachBG"}]
GRAPH = ({"1": (0.4, 0), "2": (100, 0), "3": (200, 0), "4": (0, 100), "5": (0, 200), "6": (100, 100), "8": (5, 5), "20": (900, 0)},
         {("1", "2"), ("2", "3"), ("1", "4"), ("4", "5"), ("3", "5"), ("2", "6"), ("1", "8")})
TEXTS = {"1": {}, "2": {"stats": ["map spirits +% 20", "hidden stat 1", "[Hit|Hits] <b>hard</b>"]}, "3": {"stats": ["Good"]}, "4": {"stats": ["map tenths 250"]},
         "5": {"stats": ["Pick one"], "variantEffects": [{"effect": 50, "stats": ["Left thing"]}, {"effect": 51, "stats": ["never described 3"]}]}, "6": {"stats": ["Worse"]}, "8": {}, "20": {}}


def made() -> dict[str, dict]:
    said = A.descriptions([DESCRIBED, 'description\n\t1 hidden_stat\n\t1\n\t\t# "{0} seen"\n'])
    return {n["id"]: n for n in A.nodes(PASSIVES, SUBTREES, GRAPH, TEXTS, lambda row: ("AtlasNeed", f"Requires boss {row}"), said)}


def farm(**plan) -> list[dict]:
    return [{"id": "f", "name": "Farm", "why": "", "tablets": "", "maps": "", "master": "", "plans": [{"tree": "Core", "goals": ["Goal"], "basis": "", "pick": {"Choice": "Right"}, **plan}]}]


class Table(unittest.TestCase):
    def test_nodes(self):
        n = made()
        self.assertEqual((n["1"]["kind"], n["3"]["kind"], n["2"]["kind"], n["20"]["tree"], n["8"]["free"]), ("start", "notable", "small", "Breach", True))
        self.assertEqual(n["4"]["needs"], "Requires boss 7")
        self.assertEqual(n["2"]["links"], ["1", "3", "6"])
        self.assertEqual([o["name"] for o in n["5"]["options"]], ["Left", "Right"])

    def test_the_games_words_stand_for_a_bare_stat(self):
        n = made()
        self.assertEqual(n["2"]["text"], ["20% more Spirits", "Hits hard"], "the first file to name a stat counts, also when it says to show nothing")
        self.assertEqual(n["4"]["text"], ["Lasts 2.5 seconds"])
        self.assertEqual(A.plain("Within the [City|Citadel]<br/>A 5% chance todrop  it"), "Within the Citadel\nA 5% chance to drop it")
        self.assertEqual(n["5"]["options"][1]["text"], [], "a stat the game has no words for isn't shown")

    def test_a_table_that_does_not_fit_the_client_stops(self):
        with self.assertRaisesRegex(SystemExit, "number their texts differently"):
            A.nodes(PASSIVES, SUBTREES, GRAPH, TEXTS, lambda row: ("Other", ""), {})
        with self.assertRaisesRegex(SystemExit, "node 3 is in the client's tree"):
            A.nodes(PASSIVES, SUBTREES, GRAPH, {k: v for k, v in TEXTS.items() if k != "3"}, lambda row: ("AtlasNeed", ""), {})


class Order(unittest.TestCase):
    def test_shortest_way_then_open_nodes_then_locked_ones(self):
        ids, main = A.order(made(), "Core", ["Goal"])
        self.assertEqual((ids[:2], main), (["2", "3"], 2))
        self.assertEqual(ids[-1], "4", "what needs a boss comes last")
        self.assertEqual(sorted(ids), ["2", "3", "4", "5", "6"], "neither the start nor a free node costs a point")

    def test_skipped_nodes_are_never_taken(self):
        ids, _ = A.order(made(), "Core", ["Goal"], ["Bad deal"])
        self.assertNotIn("6", ids)

    def test_wrong_names_and_open_choices_stop(self):
        for change, said in (({"goals": ["Nothing"]}, "doesn't have: Nothing"), ({"pick": {}}, "no pick for Choice"), ({"pick": {"Choice": "Up"}}, "which offers"), ({"skip": ["Small"], "goals": ["Goal", "Bad deal"]}, "nothing leads to Bad deal")):
            with self.assertRaisesRegex(SystemExit, said):
                A.planned(made(), farm(**change))

    def test_every_node_on_the_way_is_joined_to_one_before_it(self):
        n = made()
        ids, _ = A.order(n, "Core", ["Choice"])
        have = {"1"}
        for g in ids:
            self.assertTrue(have & set(n[g]["links"]), g)
            have.add(g)


class Tab(unittest.TestCase):
    def test_page_data(self):
        d = A.page_data(made(), SUBTREES, farm())
        self.assertEqual(d["trees"]["Breach"], {"start": "20", "art": [910, -20, A.LEAGUE_WIDE]})
        self.assertEqual(d["farms"][0]["trees"][0]["pick"], {"5": 1})
        self.assertEqual(d["nodes"]["5"]["o"], [["Left", "Left thing"], ["Right"]])
        self.assertEqual(len(d["links"]), 7, "each link once")
        self.assertIsNone(A.planned(made(), farm(pick={"Choice": None}))[0]["trees"][0]["pick"].get("5"))

    def test_the_farms_file(self):
        farms = A.farms()
        self.assertEqual(len({f["id"] for f in farms}), len(farms))
        for f in farms:
            self.assertTrue(all(f[k] for k in ("name", "short", "why", "tablets", "maps", "master")), f["id"])
            self.assertTrue(all(p["basis"] and len(set(p["goals"])) == len(p["goals"]) for p in f["plans"]), f["id"])
            self.assertFalse(any("skip" in p and not p.get("skip_why") for p in f["plans"]), "say why a node is left out")
        if (A.datasets.DATA / A.TREE).exists():   # where the real table is, every name has to be in it
            A.planned(A.table(), farms)

    def test_where_the_pictures_are(self):
        files = A.art_files(made(), SUBTREES)
        self.assertTrue(files["bg Breach"].endswith("atlasscreen/breachbg.dds"))
        self.assertEqual(files["icon"], "art/icon.dds")

    if find_spec("PIL"):   # packing them needs pillow, which the tool asks for only then
        def test_pictures(self):
            from PIL import Image
            with tempfile.TemporaryDirectory() as tmp:
                files = A.art_files(made(), SUBTREES)
                for f in files.values():   # the reader goes by what is in a file, not by its name
                    Image.new("RGBA", (64, 64), (200, 80, 40, 255)).save(Path(tmp) / Path(f).name, "PNG")
                data = A.pack(Path(tmp), files, Path(tmp) / "out")
                self.assertLessEqual({"icon", "icon grey", "small halo", "notable active", "start Core", "start Breach"}, set(data["at"]))
                self.assertEqual(json.loads((Path(tmp) / "out" / "icons.json").read_text())["at"], data["at"])
                self.assertTrue((Path(tmp) / "out" / "bg-breach.webp").exists() and (Path(tmp) / "out" / "tile.webp").exists())


if __name__ == "__main__":
    unittest.main()
