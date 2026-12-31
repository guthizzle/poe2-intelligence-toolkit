"""Tests which flips flips.py picks and the orders it writes, on made-up hours, without the network.

  python tools/tests/test_flips.py
"""
import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import flips


def hours(chaos=20.0, divine=1.1, units=1000, count=48, **last) -> list:
    """An item that costs `chaos` (0.05 div each) and sells for `divine`; `last` changes the newest four hours."""
    out = []
    for k in range(count):
        c, d = (last.get("chaos", chaos), last.get("divine", divine)) if k >= count - 4 else (chaos, divine)
        out.append((k * 3600, {"": 0.05, "Thing": {"c": [c, units, 50, 40000], "d": [d, units, 2000, 100]}}))
    return out


class Flips(unittest.TestCase):
    def test_a_steady_gap_becomes_two_whole_orders(self):
        p = flips.plan(hours(), {"Thing": 1000}, 50, 6, 90000)
        f = p["flips"][0]
        self.assertAlmostEqual(f["margin"], 0.1)
        self.assertEqual(f["pay"], 20 * f["count"])
        self.assertLessEqual(f["gain"] / f["count"], 1.1 * 1.015)
        self.assertAlmostEqual(f["profit"], f["gain"] - f["cost"])
        self.assertEqual(f["gold"], 1000 * f["count"] + 800 * f["gain"])
        self.assertEqual(flips.clock(f["hours_sell"]), "1 to 2 h")
        self.assertIn(f"<strong>{f['pay']}</strong> Chaos Orbs", flips.page(p))

    def test_what_must_not_be_picked(self):
        fee = {"Thing": 1000}
        for why, seen, fees, cap in (
            ("no gap", hours(divine=1.0), fee, 90000), ("gap closed", hours(divine=1.1, chaos=20)[:-4] + hours(divine=1.0)[-4:], fee, 90000),
            ("falling price", hours(chaos=20, divine=1.3)[:-4] + hours(chaos=16, divine=1.1)[-4:], fee, 90000),
            ("hardly traded", hours(units=50), fee, 90000), ("fee unknown", hours(), {}, 90000), ("too much gold", hours(), fee, 1000)):
            with self.subTest(why):
                self.assertEqual(flips.pick(seen, fees, 5, cap), [])

    def test_a_fast_chaos_rate_does_not_hide_a_gap(self):
        seen = hours()
        for k, (_, h) in enumerate(seen[-5:], 1):    # chaos gains 6% an hour and the item's chaos price follows
            h[""] = 0.05 * 1.06 ** k
            h["Thing"]["c"] = [20 / 1.06 ** k, 1000, 50, 40000]
        got = flips.judge("Thing", seen, 1000)
        self.assertAlmostEqual(got["margin"], 0.1)
        self.assertAlmostEqual(got["buy"], 20 / 1.06 ** 5)

    def test_ratios_stay_simple_and_close(self):
        self.assertIn((15, 4), flips.quotes(3.75))
        for c, k in flips.quotes(3.83):
            self.assertLessEqual(abs(c / k / 3.83 - 1), 0.015)

    def test_one_hour_is_kept_small(self):
        names = {"d": "Divine Orb", "c": "Chaos Orb", "o": "Thing"}
        def market(a, b, league="L"):
            return {"league": league, "market_pair": [a[0], b[0]], "volume_traded": dict([a, b]), "highest_stock": {a[0]: 7, b[0]: 9}}
        got = flips.by_orb(flips.exchange_store.trades([market(("d", 5), ("c", 100)), market(("o", 10), ("c", 200)), market(("d", 11), ("o", 10)), market(("o", 1), ("d", 99), "other")], names, "L"))
        self.assertEqual(got, {"": 0.05, "Thing": {"c": [20, 10, 7, 9], "d": [1.1, 10, 9, 7]}})

    def test_fees_are_read_from_the_page(self):
        self.assertEqual(flips.read_fees("<a>Divine Orb</a><td>800</td><a>Mirror</a><i> 25,000 </i><script>x|1</script>"), {"Divine Orb": 800, "Mirror": 25000})

    def test_nothing_to_do_is_said(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            flips.show(flips.plan(hours(divine=1.0), {"Thing": 1}, 50, 6, 90000))
        self.assertIn("No flip passes now", out.getvalue())


if __name__ == "__main__":
    unittest.main()
