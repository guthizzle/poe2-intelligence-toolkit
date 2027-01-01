#!/usr/bin/env python3
"""Tests for owned_set.py on made-up gear, with made-up numbers in the place of Path of Building's."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import owned_set as os_  # noqa: E402

PLAIN = {"dps": 100.0, "ehp": 1000.0, "move": 1.0, "fire_res": 0, "cold_res": 0, "lightning_res": 0, "str": 10, "dex": 10, "int": 10, "req_str": 0, "req_dex": 0, "req_int": 0,
         "spirit_unreserved": 0, "mana_regen": 10, "mana_leech": 0, "mana_cost_ps": 0, "life_regen": 0, "life_leech": 0, "life_cost_ps": 0, "mana": 100, "life": 100, "es": 0}


def item(i, text="", base="Topaz Ring", kind="Rings", **more):
    return {"id": i, "name": i, "base": base, "item_class": kind, "worn_by": "", "text": text, "pob": i, "rarity": "rare", **more}


class Made:
    """Stands for the PoB processes: each item adds damage, and a pair can add more."""
    checks = 0

    def __init__(self, each, pairs=()):
        self.each, self.pairs = each, dict(pairs)

    def map(self, changes):
        out = []
        for c in changes:
            on = [x["raw"] for x in c["items"] if x["raw"]]
            out.append(PLAIN | {"dps": 100 + sum(self.each[x] for x in on) + sum(v for k, v in self.pairs.items() if set(k) <= set(on))})
        return out


def best(fits, made):
    s = os_.Set(made, fits, PLAIN, False)
    s.run()
    return {k: v["id"] for k, v in s.on.items()}


class OwnedSet(unittest.TestCase):
    def test_one_ring_goes_on_one_hand(self):
        a, b = item("a"), item("b")
        on = best({"Ring 1": [a, b], "Ring 2": [a, b]}, Made({"a": 50, "b": 20}))
        self.assertEqual(sorted(on.values()), ["a", "b"])

    def test_two_pieces_that_only_pay_together_are_found(self):
        on = best({"Helmet": [item("h")], "Gloves": [item("g")]}, Made({"h": -5, "g": -5}, [(("h", "g"), 60)]))
        self.assertEqual(on, {"Helmet": "h", "Gloves": "g"})

    def test_a_piece_that_does_harm_stays_off(self):
        self.assertEqual(best({"Helmet": [item("h")]}, Made({"h": -5})), {"Helmet": ""})

    def test_what_cannot_be_worn_or_reserved_loses_to_what_can(self):
        for bad in ({"req_int": 50}, {"spirit_unreserved": -5}):
            self.assertLess(os_.worth(PLAIN | {"dps": 130.0} | bad, PLAIN, False), os_.worth(PLAIN, PLAIN, False))

    def test_level_and_kind_decide_what_is_tried(self):
        gear = [item("low", "Requires: Level 20"), item("high", "Requires: Level 48, 30 Int"), item("worn", "LevelReq: 10"), item("bow", base="Crude Bow", kind="Bows"),
                {k: v for k, v in item("heard of").items() if k != "pob"}]
        with mock.patch.object(os_.owned, "everything", return_value=gear):
            fits, later, unknown = os_.wearable(["Ring 1", "Weapon 1"], 23, {"Weapon 1": "Crossbow"})
        self.assertEqual([x["id"] for x in fits["Ring 1"]], ["low", "worn"])
        self.assertEqual(fits["Weapon 1"], [])
        self.assertEqual(([x["id"] for x in later], [x["id"] for x in unknown]), (["high"], ["heard of"]))


if __name__ == "__main__":
    unittest.main()
