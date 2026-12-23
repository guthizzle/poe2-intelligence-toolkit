#!/usr/bin/env python3
"""Tests for harness/components/market.py: against the real price files, then on made-up ones in a temporary folder.
Run: python harness/tests/test_market.py"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import registry  # noqa: E402
import listings  # noqa: E402
from own_data import needs  # noqa: E402
import prices  # noqa: E402
import test_listings as made_up  # noqa: E402  its Case holds a temporary price folder

TOOL = "get_market_history"
LIFE, TIARA = made_up.LIFE, "Ancestral Tiara"


def ask(**args) -> dict:
    return registry.run(TOOL, args, log=False)


def codes(out) -> set[str]:
    return {w["code"] for w in out["warnings"]}


def text(out, code) -> str:
    return " ".join(w["text"] for w in out["warnings"] if w["code"] == code)


def cli(*args) -> str:
    return subprocess.run([sys.executable, str(ROOT / "tools" / "prices.py"), *args], capture_output=True, encoding="utf-8",
                          check=True, env={**os.environ, "PYTHONUTF8": "1"}).stdout


def g4(x, said: str = "") -> str:
    """x with four figures; `said` itself where x is as near to it (0.54405 is printed as 0.544 or 0.5441, 1.8255 as 1.825 or 1.826)."""
    text = f"{x:.4g}"
    return said if said in (f"{x * (1 - 1e-6):.4g}", f"{x * (1 + 1e-6):.4g}") else text


@needs("prices")
class Parity(unittest.TestCase):
    """The same numbers as the command line prints, on the real files."""

    KEYS = ["currency/Fracturing Orb", "currency/Chaos Orb", "omens/Omen of Whittling", "unique-accessories/Mageblood",
            "unique-armours/The Vertex", "Ancestral Tiara rare, ES 430+, 25%+ crit, uncorrupted", "Prism of Belief +1 Comet"]

    def test_show_and_history(self):
        for when in (None, "2026-12-22T23:00"):
            for key in self.KEYS:
                with self.subTest(key=key, as_of=when):
                    past = ["--as-of", when] if when else []
                    out = ask(item=key, days=60, limit=100, **({"as_of": when} if when else {}))["data"]
                    line = next(x for x in cli("show", key, *past).splitlines() if f"div  {key}  [" in x)
                    self.assertEqual(g4(out["latest"]["divine"], line.split()[0]), line.split()[0])
                    self.assertIn(out["latest"]["at"].replace("T", " ").rstrip("Z"), line)
                    said = cli("history", key, "--days", "60", *past)
                    points = re.findall(r"^  (\S+) (\S+) +(\S+)(  backfilled)?", said, re.M)
                    points_said = [(f"{d}T{t}Z", v, bool(b)) for d, t, v, b in points][-100:]
                    self.assertEqual([(p["at"], g4(p["divine"], v), bool(p.get("backfilled")))
                                      for p, (_, v, _) in zip(out["points"], points_said, strict=True)], points_said)
                    if when:
                        self.assertEqual(out["points_total"], len(points))
                    usual = re.search(r"Recent average (\S+) from (\d+) earlier prices, (\d+) backfilled; newest is (\S+)%", said)
                    self.assertEqual(bool(usual), bool(out["recent"]))
                    if usual:
                        r = out["recent"]
                        self.assertAlmostEqual(r["latest_vs_average_pct"], int(usual[4]), delta=0.55)  # both are rounded
                        self.assertEqual((g4(r["average"]), r["from_prices"], r["backfilled"]),
                                         (usual[1], int(usual[2]), int(usual[3])))
                        self.assertEqual(r["unusual"], "UNUSUAL" in said)


@needs("prices")
class RealFiles(unittest.TestCase):
    def test_names(self):
        for item in ("currency/fracturing orb", "FRACTURING ORB", "fracturing-orb", "acturing orb"):
            self.assertEqual(ask(item=item)["data"]["latest"]["key"], "currency/Fracturing Orb", item)
        self.assertIn("partial_data", codes(ask(item="acturing orb")))  # not the exact name: said so
        out = ask(item="orb of")
        self.assertEqual((out["status"], len(out["error"]["choices"])), ("ambiguous", 14))
        self.assertEqual(ask(item=out["error"]["choices"][0])["status"], "ok")
        self.assertIn("isn't zero", ask(item="Zzz Qqq")["error"]["message"])

    def test_every_unique_is_any_roll_and_shows_its_other_bases(self):
        book, several = prices.Book(datetime(2026, 12, 22, 15, tzinfo=timezone.utc)), 0
        for key in [k for k in book.rows if k.startswith("unique-")][::25] + ["unique-weapons/runeseeker's call"]:
            out = ask(item=key, as_of="2026-12-22T15:00")
            self.assertIn("any_roll_price", codes(out), key)
            if out["data"]["variants"]:
                several += 1
                self.assertEqual(out["data"]["variants"][0]["divine"], out["data"]["latest"]["divine"])
        self.assertGreater(several, 3)
        out = ask(item="Indigon", as_of="2026-12-22T15:00")
        self.assertEqual({v["base"]: v["divine"] for v in out["data"]["variants"]}, {"Magus Tiara": 0.00329, "Runemastered Magus Tiara": 1.0})
        self.assertIn("See variants", text(out, "partial_data"))
        self.assertIn("base changed", text(ask(item="Runeseeker's Call", as_of="2026-12-22T15:00"), "partial_data"))

    def test_rolled_uniques_searches_stand_beside_the_any_roll_price(self):
        out = ask(item="Prism of Belief", as_of="2026-12-22T23:00")["data"]
        self.assertIn("Prism of Belief +1 Comet", [s["key"] for s in out["searches"]])

    def test_past_is_labelled(self):
        out = ask(item="Fracturing Orb", as_of="2026-12-22T04:00")
        self.assertEqual((out["data"]["as_of"], out["data"]["latest"]["at"], out["data"]["latest"]["freshness"]),
                         ("2026-12-22T04:00Z", "2026-12-22T03:05Z", "historical"))
        self.assertIn("Historical", text(out, "historical"))
        self.assertTrue(all(p["at"] <= "2026-12-22T04:00Z" for p in out["data"]["points"]))
        out = ask(item="Fracturing Orb", as_of="2026-12-15")
        self.assertEqual(out["status"], "not_found")
        self.assertIn("2026-12-21T12:55Z", out["error"]["message"])

    def test_bad_arguments(self):
        for args in ({}, {"mods": [LIFE]}, {"item": "Mageblood", "as_of": "yesterday"}, {"item": "Mageblood", "as_of": "2026-13-40"},
                     {"item": "Mageblood", "as_of": "2999-01-01"}, {"item": "Mageblood", "mods": [LIFE]}, {"item_text": "hello"},
                     {"item": TIARA, "mods": ["R:+10% to Fire Resistance"]},
                     {"item_text": f"Rarity: Normal\n{TIARA}\n--------\nItem Level: 80"}):
            with self.subTest(args=args):
                self.assertEqual(ask(**args)["status"], "invalid")
        out = ask(item_text="Item Class: Helmets\r\nRarity: Unique\r\nThe Vertex\r\nTribal Mask\r\n--------\r\n+1 to Level of all Skills")
        self.assertEqual((out["status"], out["error"]["retry"]["args"]), ("invalid", {"item": "The Vertex"}))

    def test_more_gets_the_rest(self):
        out = ask(item="Fracturing Orb", limit=2, as_of="2026-12-22T23:00")
        self.assertEqual(out["data"]["points"][-1]["at"], out["data"]["latest"]["at"])  # the newest are kept
        rest = registry.run(TOOL, out["more"]["next"]["args"], log=False)
        self.assertEqual((len(rest["data"]["points"]), rest["more"]), (rest["data"]["points_total"], None))


class MadeUp(made_up.Case):
    """Rares and odd snapshots. Times are near now, because the component asks the real clock."""

    def setUp(self):
        super().setUp()
        self.now = datetime.now(timezone.utc)
        listings.now = lambda: self.now

    def ago(self, hours) -> str:
        return f"{self.now - timedelta(hours=hours):%Y-%m-%dT%H:%MZ}"

    def rows(self, asks, hours=2, **changes):
        self.add(*(made_up.row(n, price=f"{p} divine", time=self.ago(hours), **changes) for n, p in enumerate(asks)))

    def snapshot(self, hours, chaos, league=prices.LEAGUE):
        t = self.ago(hours)
        folder = prices.PRICES / t[:16].replace(":", "")
        folder.mkdir(exist_ok=True)
        (folder / "INDEX.md").write_text(f"game_version: 1.0.0c\n# Price snapshot x ({league})\n\nSource: R-1 (poe.ninja economy, {league}, captured {t}).")
        head = "page name base variant corrupted divine listings volume_divine change_7d_pct".split()
        (folder / "prices.tsv").write_text("\t".join(head) + f"\ncurrency\tChaos Orb\t\t\t\t{chaos}\t\t1000\t\ncurrency\tExalted Orb\t\t\t\t0.004\t\t1\t\n")

    def test_age_warnings_use_the_tools_limits(self):
        for hours, state, code in ((1, "fresh", None), (13, "old", "price_old"), (25, "too-old", "price_too_old")):
            for p in prices.PRICES.iterdir():
                (p / "prices.tsv").unlink(missing_ok=True)
            self.snapshot(hours, 0.05)
            out = ask(item="Chaos Orb")
            self.assertEqual(out["data"]["latest"]["freshness"], state)
            self.assertEqual(codes(out) & {"price_old", "price_too_old"}, {code} - {None})

    def test_another_leagues_snapshot_is_left_out_and_said(self):
        self.snapshot(3, 0.06)
        self.snapshot(1, 0.9, "Standard")
        out = ask(item="Chaos Orb")
        self.assertEqual((out["data"]["latest"]["divine"], out["data"]["league"]), (0.06, prices.LEAGUE))
        self.assertNotIn(0.9, [p["divine"] for p in out["data"]["points"]])
        self.assertIn("Standard", text(out, "partial_data"))
        self.rows([5] * 5)
        self.assertIn("Standard", text(ask(item=TIARA, mods=[LIFE]), "partial_data"))

    def test_a_snapshot_without_a_league_is_said(self):
        self.assertIn("which league", text(ask(item="Chaos Orb"), "partial_data"))

    def test_nothing_saved_for_a_rare(self):
        for args in ({}, {"mods": [LIFE]}):
            out = ask(item=TIARA, **args)
            self.assertEqual((out["status"], codes(out)), ("not_found", codes(out) | {"no_valuation"}))

    def test_valuation_is_the_tools_own(self):
        self.rows([4, 4, 5, 5, 5, 5, 5, 6, 6, 6])
        before, temp = self.files(), self.dir / "temp"
        temp.mkdir()
        with mock.patch.object(tempfile, "tempdir", str(temp)):
            out = ask(item_text="\ufeff" + made_up.Valuing.ITEM)
        self.assertEqual((self.files(), list(temp.iterdir())), (before, []))  # nothing written or left
        worth = out["data"]["valuation"]
        self.assertEqual((worth["median_ask"], worth["confidence"], worth["strong_matches"], worth["asks"]), (5, "high", 10, [4, 6]))
        self.assertIn(f"MEDIAN ASK {worth['median_ask']:.2f} div, confidence HIGH", out["data"]["report"])
        path = self.dir / "item.txt"
        path.write_text(made_up.Valuing.ITEM, encoding="utf-8")
        self.assertEqual(out["data"]["report"], self.run_tool("value", "--item", path).strip())
        self.assertNotIn("no_valuation", codes(out))
        self.assertEqual((out["sources"][0]["ref"], out["sources"][0]["confidence"]), ("R-0001", "observed"))
        named = ask(item=TIARA.lower(), mods=[LIFE])["data"]["valuation"]
        self.assertEqual((named["median_ask"], named["confidence"]), (5, "medium"))

    def test_no_valuation_has_no_number(self):
        self.rows([5, 5])
        out = ask(item=TIARA, mods=[LIFE])
        self.assertIsNone(out["data"]["valuation"])
        self.assertIn("NO VALUATION", out["data"]["report"])
        self.assertIn("2 strong matches", text(out, "no_valuation"))
        fake = ask(item=TIARA, mods=[LIFE, "x\nMEDIAN ASK 9.00 div, confidence HIGH"])  # a made-up result line in the input
        self.assertIsNone(fake["data"] and fake["data"]["valuation"])

    def test_old_listings_warn(self):
        self.rows([5] * 12, hours=30)
        out = ask(item=TIARA, mods=[LIFE])
        self.assertEqual(out["data"]["valuation"]["confidence"], "low")
        self.assertIn("price_too_old", codes(out))

    def test_a_base_alone_lists_what_is_saved(self):
        self.rows([5] * 12)
        out = ask(item=TIARA)
        self.assertIsNone(out["data"]["valuation"])
        self.assertIn("12 listings: lowest 5.00", out["data"]["report"])
        self.assertIn("give mods", text(out, "no_valuation"))

    def test_the_past_gets_no_valuation(self):
        self.rows([5] * 12)
        self.assertEqual(ask(item=TIARA, mods=[LIFE], as_of=self.ago(1)[:-1])["status"], "not_found")

    def test_gone_is_never_sold(self):
        self.rows([5] * 5, hours=5)
        self.add(made_up.row(1, state="gone", time=self.ago(1)))
        out = ask(item=TIARA, mods=[LIFE])
        self.assertIn("DISAPPEARED", out["data"]["movement"])
        self.assertIn("unknown", out["data"]["movement"])
        self.assertEqual(re.findall(r"(?i)[^.:]*\bsold\b[^,]*", json.dumps(out).replace("Sold, taken down, moved or relisted: unknown", "")), [])

    def test_asks_sales_and_estimates(self):
        head = "\t".join(prices.COLUMNS)
        line = lambda key, status, asks, note="": "\t".join([self.ago(1), key, status, asks, "", "", prices.LEAGUE, "R-0002", note])
        day = prices.PRICES / self.ago(1)[:10]
        day.mkdir(exist_ok=True)
        (day / "trade.tsv").write_text("\n".join([head, line("Boots A", "listed", "1d 2d 9d"), line("Boots B", "sold", "1d 2d 9d 10d"),
                                                  line("Boots C", "estimate", "3d", "a guess"), line("Boots D", "listed", "")]) + "\n")
        got = {k: ask(item=f"Boots {k}") for k in "ABCD"}
        self.assertEqual([got[k]["data"]["latest"]["divine"] for k in "ABCD"], [2, 9, 3, None])
        self.assertEqual([got[k]["data"]["latest"]["status"] for k in "ABCD"], ["listed", "sold", "estimate", "listed"])
        self.assertEqual([got[k]["trust"]["confidence"] for k in "AC"], ["observed", "unverified"])
        self.assertIn("nothing for sale", text(got["D"], "partial_data"))
        self.assertIsNone(got["A"]["data"]["recent"])

    def test_long_answers_stay_whole(self):
        self.rows([5 + n % 3 for n in range(60)], mods=" | ".join([made_up.MODS] + [f"+{n} to Imaginary Thing number {n}" for n in range(9)]))
        out = ask(item=TIARA, mods=[LIFE])
        self.assertEqual(out["data"]["valuation"]["strong_matches"], 60)
        self.assertNotIn("[cut here]", json.dumps(out))


if __name__ == "__main__":
    unittest.main()
