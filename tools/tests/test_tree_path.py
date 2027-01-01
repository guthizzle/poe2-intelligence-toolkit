#!/usr/bin/env python3
"""Tests what tree_path.py reads from the pinned tree: an alternate ascendancy's passives, and what a radius jewel reaches. Needs no PoB process."""
import copy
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


class SocketCounts(unittest.TestCase):
    def setUp(self):
        self.tree = copy.deepcopy(SQUARE)
        n = self.tree["nodes"]
        self.tree["groups"] |= {8: {"x": 700, "y": 0}, 9: {"x": 800, "y": 0}, 10: {"x": 500, "y": 0}, 11: {"x": 600 + 1300, "y": 0}}
        n[8] = {"name": "Lonely Gift", "group": 8, "isNotable": True, "connections": []}                      # only an anoint gives it
        n[9] = {"name": "Unseen", "group": 9, "isNotable": True, "connections": [{"id": 4}], "unlockConstraint": {"nodes": [tp.UNSEEN_PATH]}}
        n[10] = {"name": "Attribute", "group": 10, "isAttribute": True, "connections": [{"id": 3}]}
        n[11] = {"name": "Linked from afar", "group": 11, "isNotable": True, "connections": []}               # the link stands under the other end
        n[5]["connections"].append({"id": 11})

    def counted(self, **how):
        row, = tp.socket_counts(self.tree, **how)
        return row["notables"], row["small"]

    def test_both_counts_and_whom_they_are_for(self):
        self.assertEqual(self.counted(), (["Far Thought"], 2), "no attribute passive, no anoint, nothing of the Oracle's")
        self.assertEqual(self.counted(oracle=True), (["Far Thought", "Unseen"], 2))
        self.assertEqual(tp.socket_counts(self.tree)[0]["anoint"], ["Lonely Gift"])

    def test_a_passive_whose_link_stands_under_the_other_end_counts(self):
        """A fifth of the notables around the sockets were left out for that until 2027-01-01."""
        self.assertEqual(self.counted(radius="small", wider=True)[0], ["Far Thought"])
        self.assertEqual(self.counted(radius="large", wider=True)[0], ["Far Thought", "Linked from afar"])

    def test_an_anointed_passive_is_in_the_radius(self):
        self.assertNotIn(8, tp.in_radius(self.tree, 3))
        self.assertIn(8, tp.in_radius(self.tree, 3, at=tp.field(self.tree, {8})))

    def test_around_a_keystone(self):
        row, = tp.socket_counts(self.tree, "very large", keystones=True)
        self.assertEqual((row["name"], row["notables"]), ("Vaal Pact", ["Lone Thought"]))


class WholeClusters(unittest.TestCase):
    """0 is the start, 10 and 20 are notables. 1-2-10 is a way to one, 3-4 a side branch, 5-6 close a ring from 2 to 10, 7-8-20 the way to the other."""
    LINKS = [(0, 1), (1, 2), (2, 10), (1, 3), (3, 4), (2, 5), (5, 6), (6, 10), (0, 7), (7, 8), (8, 20)]
    NODES = {i: {"name": f"P{i}", "isNotable": i in (10, 20), **({"classesStart": ["Witch"]} if not i else {})} for i in (0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 20)}

    @classmethod
    def setUpClass(cls):
        cls.GRAPH = {i: {b if a == i else a for a, b in cls.LINKS if i in (a, b)} for i in cls.NODES}

    def dead(self, *tree, **more):
        return tp.small_dead_ends(self.NODES, self.GRAPH, 0, set(tree), **more)

    def test_a_small_passive_has_to_lead_somewhere(self):
        self.assertEqual(self.dead(1, 2, 10), set())
        self.assertEqual(self.dead(1, 2, 10, 3, 4), {3, 4})
        self.assertEqual(self.dead(1, 2, 10, 3, 4, wanted={3}), {4})
        self.assertEqual(self.dead(1, 2), {1, 2})

    def test_both_sides_of_a_ring_lead_to_its_notable_but_half_a_side_does_not(self):
        self.assertEqual(self.dead(1, 2, 10, 5, 6), set())
        self.assertEqual(self.dead(1, 2, 10, 5), {5})
        self.assertEqual(self.dead(1, 2, 10, 6), {6})

    def test_a_cluster_a_later_stage_finishes_is_only_begun(self):
        ways = lambda tree, *later, **more: tp.on_the_way(self.NODES, self.GRAPH, 0, set(tree), [set(t) for t in later], **more)  # noqa: E731
        self.assertEqual(ways({1}, {1, 2, 10}), (set(), [({1}, 10)]))
        self.assertEqual(ways({1}, {1, 2}, {1, 2, 10}), (set(), [({1}, 10)]))
        self.assertEqual(ways({1}, {7}, {1, 2, 10}), ({1}, []), "given back in between")
        both = {1, 2, 10, 7, 8, 20}
        self.assertEqual(ways({1, 2, 7}, both), ({7}, [({1, 2}, 10)]), "one at a time")
        self.assertEqual(ways({1, 2, 7}, both, branches=2)[0], set())


@unittest.skipUnless(tp.here(), "needs python tools/pob_sync.py")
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
