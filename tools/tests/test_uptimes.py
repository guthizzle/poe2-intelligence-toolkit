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

        self.assertEqual(uptimes.share_of("conditionSurrounded", "", True, AILING, {}, {}, {"conditionsurrounded": {"share": 0.9, "why": "Hat: near"}}), (0.9, "Hat: near"))

    def test_a_state_held_up_by_a_tick_and_a_unique(self):
        """Path of Building ticks Surrounded for whoever wears a Constricting Command with 4 fewer, so unticking it alone took nothing away and the table said nothing."""
        worn = {"Helmet": "Hat\n{range:1}Require (2-4) fewer enemies to be Surrounded\n+9 to Life"}
        pob = mock.Mock(describe=lambda: {"items": dict(worn), "groups": []}, settings=lambda every=False: [] if every else [{"var": "conditionSurrounded", "label": "Surrounded", "value": True}], costs=lambda: [],
                        apply=lambda items: worn.update({i["slot"]: i["raw"] for i in items}), with_settings=lambda defaults: {"dps": 100.0 if "Surrounded" in worn["Helmet"] else 60.0})
        state = {"var": "conditionSurrounded", "name": "Surrounded", "share": 0.9, "why": "Hat", "item": "Helmet", "lines": ["Require (2\u20144) fewer enemies to be Surrounded"]}
        with mock.patch.object(uptimes, "surge", return_value=None), mock.patch.object(uptimes, "text_of", return_value=""), mock.patch.object(uptimes, "settled", return_value={"conditionsurrounded": state}):
            t = uptimes.table(pob, {"base": {"dps": 100.0}}, AILING)
        self.assertEqual([(r["what"], round(r["lost"], 2)) for r in t["rows"]], [("Surrounded", 0.4)])
        self.assertAlmostEqual(t["likely"], 96)
        self.assertIn("Surrounded", worn["Helmet"], "the build is left as it was")

    def test_a_cast_pays_with_its_time(self):
        self.assertEqual(uptimes.cast_share({"duration": 8, "cooldown": 10, "use_time": 1}), (0.8, 0.1))
        self.assertEqual(uptimes.cast_share({"duration": 0, "cooldown": 0, "use_time": 0}), (0.0, 0.0))

    def test_the_totals(self):
        """A Deadeye's review: Critical Weakness, a mark's bonus and Tailwind counted all the time (2026-12-30)."""
        without = {"conditionEnemyShocked": 80.0, "conditionEnemyCriticalWeakness": 50.0, "enemyDistance": 1.0}
        pob = mock.Mock(settings=lambda every=False: [] if every else [{"var": v, "label": v, "value": True} for v in without], costs=lambda: [{"name": "Mark", "duration": 10.0, "cooldown": 0, "use_time": 0.5, "triggered": False}],
                        with_settings=lambda defaults: {"dps": without[defaults[0]]}, swap=lambda gems: {"dps": 75.0},
                        describe=lambda: {"groups": [{"index": 2, "enabled": True, "gems": [{"name": "Mark", "enabled": True, "support": False}]}]})
        with mock.patch.object(uptimes, "text_of", return_value=""), mock.patch.object(uptimes, "surge", return_value=None), mock.patch.object(uptimes, "settled", return_value={}):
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
        pob = mock.Mock(settings=lambda every=False: [] if every else [], costs=lambda: [{"name": "Mark", "duration": 10.0, "cooldown": 0.0, "use_time": 1.0}], swap=mock.Mock(side_effect=ValueError("no skill 'Mark'")),
                        describe=lambda: {"groups": [{"index": 2, "enabled": True, "gems": [{"name": "Mark", "enabled": True, "support": False}]}]})
        with mock.patch.object(uptimes, "surge", return_value=None), mock.patch.object(uptimes, "settled", return_value={}):
            self.assertEqual(uptimes.table(pob, {"base": {"dps": 100.0}}, AILING)["rows"], [])

    def test_pin_and_heavy_stun_play_out_like_a_freeze(self):
        skill = {"name": "Slam", "count": 1, "hits": True, "rate": 1.0, "pin": 0.0, "heavy_stun": 50.0}
        got = ailments.held([skill], 20)
        self.assertEqual(got["pin"]["count"], 0)
        self.assertGreater(got["heavy stun"]["count"], 1)
        self.assertLess(got["heavy stun"]["share"], 1)

    def test_a_cooldown_is_no_cast_time(self):
        """PoB gives Sigil of Power its cooldown as its use time: 57% of the fight went to casting it (2026-12-30)."""
        share, time = uptimes.cast_share({"duration": 8.0, "cooldown": 8.0, "use_time": 8.0, "cast": 0.4})
        self.assertAlmostEqual(time, 0.05)

    def test_stacks_pob_takes_as_full_get_a_row(self):
        rows = [{"var": "purpleFlameStacks", "label": "Purple Flames collected:", "value": None, "default": "10"}, {"var": "enemyDistance", "label": "", "value": None, "default": "20"}]
        pob = mock.Mock(settings=lambda every=False: rows if every else [], costs=lambda: [], describe=lambda: {"groups": []}, with_settings=lambda s: {"dps": 60.0})
        with mock.patch.object(uptimes, "text_of", return_value=""), mock.patch.object(uptimes, "surge", return_value=None), mock.patch.object(uptimes, "settled", return_value={}):
            t = uptimes.table(pob, {"base": {"dps": 100.0}}, AILING)
        self.assertEqual([(r["what"], round(r["lost"], 2), r["share"]) for r in t["rows"]], [("Purple Flames collected = 10", 0.4, None)])

    def test_arcane_surge_from_a_chance_on_a_crit(self):
        import charge_budget
        pob = mock.Mock(with_settings=lambda s: {"dps": 80.0})
        base = {"dps": 100.0, "crit": 50.0, "speed": 1.0}
        for lines, want in ((["10% chance to Gain Arcane Surge when you deal a Critical Hit"], 1 - 0.95 ** 8), (["10% chance to Gain Arcane Surge when you deal a Critical Hit", "Gain Arcane Surge when a Minion Dies"], None)):
            with mock.patch.object(charge_budget, "lines_of", return_value=([{"line": x} for x in lines], None)):
                row = uptimes.surge(pob, base)
            self.assertEqual(row and round(row["share"], 6), want and round(want, 6))


if __name__ == "__main__":
    unittest.main()
