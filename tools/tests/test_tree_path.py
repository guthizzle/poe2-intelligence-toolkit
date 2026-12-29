#!/usr/bin/env python3
"""Tests what tree_path.py reads from the pinned tree: an alternate ascendancy's passives, and what a radius jewel reaches. Needs no PoB process."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import tree_path as tp  # noqa: E402

SQUARE = {"constants": {"orbitRadii": {1: 0}, "orbitAnglesByOrbit": {1: {1: 0}}},   # a line: start, small, socket, small, notable; a keystone far off with a notable beside it
          "groups": {n: {"x": x, "y": 0} for n, x in enumerate((0, 300, 600, 900, 1200, 9000, 9300), 1)},
          "nodes": {1: {"name": "Witch", "group": 1, "classesStart": ["Witch"], "connections": [{"id": 2}]},
                    2: {"name": "Mana", "group": 2, "connections": [{"id": 3}]}, 3: {"name": "Jewel Socket", "group": 3, "isJewelSocket": True, "connections": [{"id": 4}]},
                    4: {"name": "Mana", "group": 4, "connections": [{"id": 5}]}, 5: {"name": "Far Thought", "group": 5, "isNotable": True, "connections": [{"id": 6}]},
                    6: {"name": "Vaal Pact", "group": 6, "isKeystone": True, "connections": [{"id": 7}]}, 7: {"name": "Lone Thought", "group": 7, "isNotable": True, "connections": [{"id": 6}]}}}


class JewelReach(unittest.TestCase):
    def test_a_socket_lists_what_it_reaches_and_what_that_costs(self):
        row, = tp.jewel_reach(SQUARE, {2}, 1)
        self.assertEqual((row["id"], row["points"], row["small"], row["small_taken"], row["all_points"]), (3, 1, 2, 1, 3))
        self.assertEqual(row["notables"], [{"id": 5, "name": "Far Thought", "taken": False, "points": 2}])
        self.assertEqual(tp.jewel_reach(SQUARE, {2, 3, 4, 5}, 1)[0]["all_points"], 0)

    def test_around_a_keystone_every_passive_costs_its_own_point_only(self):
        row, = tp.jewel_reach(SQUARE, {2}, 1, keystones=True)
        self.assertEqual((row["name"], row["points"], row["all_points"], [n["points"] for n in row["notables"]]), ("Vaal Pact", 0, 1, [1]))

    def test_what_from_nothing_gave_is_no_starting_point_for_a_way(self):
        self.assertEqual(tp.jewel_reach(SQUARE, {2, 5}, 1)[0]["points"], 1)
        self.assertEqual(tp.jewel_reach(SQUARE, {2, 7}, 1)[0]["points"], 1)
        self.assertEqual(tp.jewel_reach(SQUARE, {5}, 1)[0]["points"], 2)

    def test_the_radius_is_the_one_the_jewel_says(self):
        self.assertEqual([len(tp.in_radius(SQUARE, 1, r)) for r in tp.RADIUS], [2, 3, 3, 4])


@unittest.skipUnless(tp.TREE.exists(), "needs python tools/pob_sync.py")
class AlternateAscendancy(unittest.TestCase):
    def test_an_abyssal_lich_has_the_shared_passives_and_its_own_in_place_of_some(self):
        nodes = tp.load_tree()
        lich, abyssal = ({n["name"] for n in tp.ascendancy_nodes(nodes, a).values() if n.get("isNotable")} for a in ("Lich", "Abyssal Lich"))
        self.assertLessEqual({"Eternal Life", "Soulless Form"}, lich & abyssal)
        self.assertIn("Umbral Well", abyssal - lich)
        self.assertIn("Necromantic Conduit", lich - abyssal)
        self.assertEqual(tp.ascendancy_nodes(nodes, None), {})


if __name__ == "__main__":
    unittest.main()
