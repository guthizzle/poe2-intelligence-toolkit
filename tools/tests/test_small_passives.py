#!/usr/bin/env python3
"""Tests which small passives count as worth their point on their own beside whole clusters (small_passives.py). Needs no PoB."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import small_passives as sp  # noqa: E402
import tree_path as tp  # noqa: E402


class Judge(unittest.TestCase):
    """0 is the start. 1-2-10 is a cluster taken, 3-4 hang on it, 7 is an attribute passive before the cluster 8-20."""
    NODES = {i: {"name": f"P{i}", "isNotable": i in (10, 20), "isAttribute": i == 7, **({"classesStart": ["Witch"]} if not i else {})} for i in (0, 1, 2, 3, 4, 7, 8, 10, 20)}
    GRAPH = {0: {1, 7}, 1: {0, 2}, 2: {1, 3, 10}, 3: {2, 4}, 4: {3}, 7: {0, 8}, 8: {7, 20}, 10: {2}, 20: {8}}
    WORTH = {1: 1.0, 2: 1.0, 10: 3.0, 3: 5.0, 4: 1.0, 7: 0.0, 8: 2.0, 20: 4.0}   # the cluster behind 7 gives 6 for 3 points

    def scores(self, trees, **changed):
        worth = self.WORTH | {int(k[1:]): v for k, v in changed.items()}
        return [sum(worth[i] for i in t) for t in trees]

    def closed(self, tree):
        gone = tp.small_dead_ends(self.NODES, self.GRAPH, 0, tree)
        return tp.connected(self.GRAPH, 0, tree - gone | {0}) - {0}

    def judge(self, tree, over=1.0, **changed):
        with_changes = lambda trees: self.scores(trees, **changed)  # noqa: E731
        groups = sp.clusters(self.NODES, self.GRAPH, 0)
        offers = sp.purchases(self.NODES, self.GRAPH, groups, tree, sp.ways(self.GRAPH, tree | {0}, 9), 9, self.closed)
        return sp.judge(with_changes, self.GRAPH, 0, tree, tp.small_dead_ends(self.NODES, self.GRAPH, 0, tree), {10, 20} & tree, offers, over)

    def test_one_that_beats_the_best_cluster_a_point_is_worth_it(self):
        said = self.judge({1, 2, 10, 3})
        self.assertEqual((said.each, said.bar, said.cluster, said.pay), ({3: 5.0}, 2.0, {7, 8, 20}, {3}))

    def test_filler_is_not_even_behind_one_that_is_worth_it(self):
        said = self.judge({1, 2, 10, 3, 4})
        self.assertEqual((said.each[4], said.pay), (1.0, {3}))

    def test_a_way_nobody_wants_counts_as_part_of_the_price(self):
        said = self.judge({7, 8}, p7=0.0, p8=3.0)
        self.assertEqual(said.each, {8: 1.5}, "the attribute passive before it costs a point too")

    def test_it_can_be_asked_to_win_clearly(self):
        self.assertEqual(self.judge({1, 2, 10, 3}, p3=2.2).pay, {3})
        self.assertEqual(self.judge({1, 2, 10, 3}, over=sp.CLEARLY, p3=2.2).pay, set())

    def test_with_no_good_cluster_about_it_still_has_to_give_something(self):
        self.assertEqual(self.judge({1, 2, 10, 3}, p3=sp.LEAST / 2, p8=0.0, p20=0.0).pay, set())

    def test_a_purchase_is_the_whole_cluster_with_its_way(self):
        groups = sp.clusters(self.NODES, self.GRAPH, 0)
        self.assertEqual(groups, [{1, 2, 3, 4, 10}, {8, 20}])
        self.assertEqual(sp.purchases(self.NODES, self.GRAPH, groups, {1, 2, 10}, sp.ways(self.GRAPH, {0, 1, 2, 10}, 9), 9, self.closed), [[{7, 8, 20}]])

    def test_a_far_branch_is_held_against_the_cluster_near_by(self):
        """A jewel at the end of a long way pays for the walk, and one cluster can't answer for two branches."""
        weak, better = sp.weakest(self.scores, self.GRAPH, 0, {1, 2, 10}, {10}, [[{7, 8, 20}], [{7, 8}]])
        self.assertEqual([(round(g, 2), b, i) for g, b, i in weak], [(1.67, {1, 2, 10}, 10)])
        self.assertEqual(better, [(2.0, {7, 8, 20})])


if __name__ == "__main__":
    unittest.main()
