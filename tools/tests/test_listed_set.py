#!/usr/bin/env python3
"""Tests listed_set.py on made-up pieces: the best set against every set there is, the money, one listing in two places. Needs no PoB."""
from __future__ import annotations

import itertools
import random
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
import listed_set as ls  # noqa: E402
import upgrades  # noqa: E402

NEED = {"rarity": 0, "chaos": 0, "recovery": 0}
WORN = {"dps": 1000.0, "ehp": 10000.0, "move": 1.3, "fire_res": 75, "cold_res": 75, "lightning_res": 75, "chaos_res": 0, "rarity": 0, "spirit_unreserved": 0, "str": 50, "dex": 50, "int": 50,
        "req_str": 50, "req_dex": 50, "req_int": 50, "mana": 1000.0, "life": 1000.0, "mana_regen": 10.0, "mana_leech": 0.0, "mana_cost_ps": 30.0, "life_regen": 0.0, "life_leech": 0.0, "life_cost_ps": 0.0}


def shop(pools: dict[str, list[dict]], budget: float | None = None, turn=None) -> ls.Shop:
    """pools: {slot: [what each piece adds to WORN, with its "price"]}; worn pieces give nothing."""
    steps = {slot: [upgrades.Step("listed", slot, "x", {slot: f"{slot} {n}"}, name=p.get("id", f"{slot} {n}"), price=(p["price"], "")) for n, p in enumerate(rows)] for slot, rows in pools.items()}
    gives = {f"{slot} {n}": p for slot, rows in pools.items() for n, p in enumerate(rows)}

    def numbers(tries):
        out = []
        for t in tries:
            m = dict(WORN)
            for s in t:
                for raw in s.items.values():
                    for k, v in gives[raw].items():
                        if k in m:
                            m[k] = m[k] * v if k in ("dps", "ehp") else m[k] + v
                for _, to in s.attributes:
                    m[upgrades.ATTRS[to]] += 5
            out.append(upgrades.Found(t, m, WORN, NEED))
        return out
    it = ls.Shop.__new__(ls.Shop)
    it.u = SimpleNamespace(need=NEED, was=WORN, tried=numbers, late=False, level_out=lambda m: turn)
    it.budget, it.pools = budget, steps
    return it


class Sets(unittest.TestCase):
    def setUp(self):
        fakes = mock.patch.object(ls.gs, "score", lambda m, need: ls.gs.power(m, need) - 0.05 * sum(max(0, 75 - m[k]) for k in ("fire_res", "cold_res", "lightning_res"))
                                  - 2 * any(m[a] < m["req_" + a] for a in ("str", "dex", "int")))
        fakes.start()
        self.addCleanup(fakes.stop)
        other = mock.patch.object(ls.gs, "power", lambda m, need: ls.gs.mana_fix.math.log(m["dps"]))
        other.start()
        self.addCleanup(other.stop)

    def test_a_piece_that_needs_another_is_found(self):
        got = shop({"Ring 1": [{"dps": 1.5, "fire_res": -40, "price": 1}, {"dps": 1.05, "price": 1}], "Boots": [{"dps": 0.99, "fire_res": 40, "price": 1}]}).search()
        self.assertEqual(sorted(s.name for s in got[1].values()), ["Boots 0", "Ring 1 0"])

    def test_it_comes_near_the_best_of_all_sets(self):
        rng = random.Random(1)
        for budget in (None, 6):
            pools = {slot: [{"dps": rng.uniform(0.9, 1.5), "fire_res": rng.choice((-30, 0, 30)), "cold_res": rng.choice((-30, 0, 30)), "price": rng.choice((1, 2, 4))} for _ in range(12)] for slot in ("Ring 1", "Gloves", "Boots")}
            it = shop(pools, budget)
            every = it.best_of([dict(zip(pools, c)) for c in itertools.product(*it.pools.values())])
            got = it.search()
            self.assertGreaterEqual(got[0], every[0][0] - 0.03)
            self.assertLessEqual(it.paid(got[1]), budget or 99)

    def test_one_listing_is_worn_once_and_the_cheaper_of_two_alike_is_bought(self):
        got = shop({"Ring 1": [{"dps": 1.5, "price": 5, "id": "a"}, {"dps": 1.5, "price": 1, "id": "b"}], "Ring 2": [{"dps": 1.5, "price": 5, "id": "a"}]}).search()
        self.assertEqual({k: s.name for k, s in got[1].items()}, {"Ring 1": "b", "Ring 2": "a"})

    def test_passives_are_turned_for_an_attribute(self):
        turn = upgrades.Step("attributes", "Tree", "turned", attributes=((7, "Strength"),))
        pools = {"Weapon 1": [{"dps": 2.0, "req_str": 5, "price": 1}]}
        self.assertEqual(shop(pools, turn=turn).search()[2], [turn])
        self.assertEqual(shop(pools).search()[1], {}, "nothing to turn: it can't be worn")

    def test_mana_that_was_short_already_is_no_reason(self):
        self.assertEqual(ls.as_dry(WORN, WORN)["mana_regen"], 30.0)


if __name__ == "__main__":
    unittest.main()
