#!/usr/bin/env python3
"""Tests of what the damage counts all the time. Run: python tools/tests/test_uptimes.py (the last needs PoB)"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import ailments  # noqa: E402
import uptimes  # noqa: E402

UP = {"by": ["Ice Shot"], "share": 0.4, "count": 3, "first_s": 2.0, "chance": 50.0, "per_s": 1.0, "buildup_ps": 9.0}
AILING = {"enemy": {"shock": UP, "freeze": UP}, "held": {"pin": {**UP, "share": 0.1}}}


class Shares(unittest.TestCase):
    def test_where_each_share_comes_from(self):
        share = lambda var, label="x", charges={}, told={}: uptimes.share_of(var, label, True, AILING, charges, told)  # noqa: E731, B006
        self.assertEqual(share("conditionEnemyShocked")[0], 0.4)
        self.assertEqual(share("conditionEnemyPinned")[0], 0.1)
        self.assertAlmostEqual(share("conditionEnemyImmobilised")[0], 0.5)
        self.assertEqual(share("conditionEnemyHeavyStunned")[0], 0, "nothing builds it up")
        self.assertEqual(share("usePowerCharges", charges={"Power": 0.6})[0], 0.6)
        self.assertIsNone(share("usePowerCharges")[0])
        self.assertIsNone(share("multiplierTailwind", "# of Tailwind Stacks")[0])
        told = uptimes.given({"uptime:multiplierTailwind": "40%: one hit in eight seconds takes it", "rage": "fine", "uptime:x": "no number"})
        self.assertEqual(share("multiplierTailwind", told=told), (0.4, "given: one hit in eight seconds takes it"))
        self.assertEqual(set(told), {"multipliertailwind"})

    def test_a_cast_pays_with_its_time(self):
        self.assertEqual(uptimes.cast_share({"duration": 8, "cooldown": 10, "use_time": 1}), (0.8, 0.1))
        self.assertEqual(uptimes.cast_share({"duration": 0, "cooldown": 0, "use_time": 0}), (0.0, 0.0))

    def test_the_totals(self):
        """A Deadeye's review: Critical Weakness, a mark's bonus and Tailwind counted all the time (2026-12-30)."""
        without = {"conditionEnemyShocked": 80.0, "conditionEnemyCriticalWeakness": 50.0, "enemyDistance": 1.0}
        pob = mock.Mock(settings=lambda: [{"var": v, "label": v, "value": True} for v in without], costs=lambda: [{"name": "Mark", "duration": 10.0, "cooldown": 0, "use_time": 0.5, "triggered": False}],
                        with_settings=lambda defaults: {"dps": without[defaults[0]]}, swap=lambda gems: {"dps": 75.0},
                        describe=lambda: {"groups": [{"index": 2, "enabled": True, "gems": [{"name": "Mark", "enabled": True, "support": False}]}]})
        with mock.patch.object(uptimes, "text_of", return_value=""):
            t = uptimes.table(pob, {"base": {"dps": 100.0}}, AILING)
        self.assertEqual([r["what"] for r in t["rows"]], ["conditionEnemyCriticalWeakness", "Mark", "conditionEnemyShocked"])
        self.assertAlmostEqual(t["likely"], 100 * (1 - 0.2 * 0.6) * 0.95)
        self.assertAlmostEqual(t["least"], t["likely"] * 0.5)
        found = []
        uptimes.finding("x", t, 0.25, mock.Mock(add=lambda *a: found.append(a)))
        self.assertEqual(found[0][:2], ("uptime", "warn"))
        self.assertIn("conditionEnemyCriticalWeakness)", found[0][3])

    def test_a_skill_the_saved_cycle_presses_is_left_out(self):
        """A search that averages over the fight stopped at its last step: the cycle named the skill taken out (2026-12-30)."""
        pob = mock.Mock(settings=lambda: [], costs=lambda: [{"name": "Mark", "duration": 10.0, "cooldown": 0.0, "use_time": 1.0}], swap=mock.Mock(side_effect=ValueError("no skill 'Mark'")),
                        describe=lambda: {"groups": [{"index": 2, "enabled": True, "gems": [{"name": "Mark", "enabled": True, "support": False}]}]})
        self.assertEqual(uptimes.table(pob, {"base": {"dps": 100.0}}, AILING)["rows"], [])

    def test_pin_and_heavy_stun_play_out_like_a_freeze(self):
        skill = {"name": "Slam", "count": 1, "hits": True, "rate": 1.0, "pin": 0.0, "heavy_stun": 50.0}
        got = ailments.held([skill], 20)
        self.assertEqual(got["pin"]["count"], 0)
        self.assertGreater(got["heavy stun"]["count"], 1)
        self.assertLess(got["heavy stun"]["share"], 1)


if __name__ == "__main__":
    unittest.main()
