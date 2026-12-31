#!/usr/bin/env python3
"""Tests for get_item_mods. Run: python harness/tests/test_item_mods.py"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import core, registry  # noqa: E402
from own_data import leave_out, needs  # noqa: E402

LINE = re.compile(r"^(prefix|suffix|corrupted) *T(\d+) +(\d+) +(\S+) +(\S+)  (poe2db|coe \(equal\)|coe|unknown) +(.*) \(([^()]*)\)$")


def ask(base, **args):
    return registry.run("get_item_mods", {"base": base, **args}, log=False)


def every_line(base, **args):
    """All pages of an answer, and the first page."""
    first = out = ask(base, limit=100, **args)
    rows = list(out["data"]["mods"])
    while len(rows) < first["data"]["total"]:
        out = registry.run("get_item_mods", out["more"]["next"]["args"], log=False)
        rows += out["data"]["mods"]
    return rows, first


def cli(base, text="", *flags):
    got = subprocess.run([sys.executable, str(core.ROOT / "tools/mods.py"), base, text, *flags], capture_output=True, text=True,
                         encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}).stdout
    rows = [LINE.match(line).groups() for line in got.splitlines() if re.match(r"(prefix|suffix|corrupted) *T", line)]
    return rows, {s: float(p) for s, p in re.findall(r"any of the (\w+)es above: ([\d.]+)%", got)}


def number(text):
    return None if text == "?" else float(text.rstrip("%"))


class Parity(unittest.TestCase):
    CASES = [("Ancestral Tiara", "maximum energy shield", {}), ("Dreaming Quarterstaff", "physical", {}), ("amulets", "rarity", {"ilvl": 75}),
             ("wands-fire", "damage", {"side": "prefix", "ilvl": 60}), ("quarterstaves", "damage", {"source": "corrupted"}),
             ("quarterstaves", "%", {"source": "desecrated"}), ("two-hand-swords", "physical", {}), ("jewels-ruby", "fire", {}),
             ("Gold Ring", "resistance", {"side": "suffix"})]

    def test_numbers_equal_the_command(self):
        for base, text, args in self.CASES:
            with self.subTest(base=base, text=text, args=args):
                want, sums = cli(base, text, *(str(x) for k, v in args.items() for x in (f"--{k}", v)))
                rows, first = every_line(base, text=text, **args)
                self.assertTrue(want)
                self.assertEqual(len(rows), len(want))
                for mine, theirs in zip(rows, want):
                    side, tier, ilvl, weight, chance, origin, words, group = theirs
                    self.assertEqual((mine["side"], mine["tier"], mine["ilvl"], mine["weight_from"], mine["text"], mine["group"]),
                                     (side, int(tier), int(ilvl), origin, words, group))
                    self.assertEqual(mine["weight"], number(weight))
                    self.assertEqual(mine["chance_pct"], None if origin == "coe (equal)" else number(chance))
                if "coe (equal)" not in {r[5] for r in want}:
                    self.assertEqual({s: p for s, p in first["data"]["any_of_these_pct"].items() if p is not None}, sums)

    def test_one_line_per_modifier_without_text(self):
        import mods
        rows, first = every_line("helmets-int")
        full = [r for r in mods.load("helmets-int") if r["ilvl"] <= 82]
        self.assertEqual(sum(r["tiers"] for r in rows), len(full))
        self.assertTrue(first["more"])
        if leave_out("chances of every prefix together", "client items"):  # they need real weights
            return
        self.assertAlmostEqual(sum(r["any_tier_pct"] for r in rows if r["side"] == "prefix"), 100, delta=0.2)


class Weights(unittest.TestCase):
    def test_unknown_and_estimated_weights_give_no_chance(self):
        for base, label in (("two-hand-swords", "unknown"), ("jewels-ruby", "coe (equal)")):
            if label != "unknown" and leave_out("estimated weights give no chance", "client items"):
                continue
            rows, out = every_line(base)
            self.assertEqual({r["weight_from"] for r in rows}, {label})
            self.assertEqual({r["chance_pct"] for r in rows} | {r["any_tier_pct"] for r in rows}, {None})
            self.assertEqual(set(out["data"]["no_chance"]), {"prefix", "suffix"})
            self.assertIn("partial_data", {w["code"] for w in out["warnings"]})

    def test_one_unknown_weight_spoils_its_side(self):
        rows, out = every_line("crossbows-cannon")  # nine unknown weights among 158
        for side in out["data"]["no_chance"]:
            self.assertEqual({r["chance_pct"] for r in rows if r["side"] == side}, {None})
        self.assertTrue(out["data"]["no_chance"])

    def test_pool_is_not_proof_an_item_is_legal(self):
        self.assertTrue(any("affix_check" in w["text"] for w in ask("amulets")["warnings"]))


class Names(unittest.TestCase):
    def test_every_base_resolves_to_its_own_pool(self):
        import mods
        from harness.components import item_mods
        rows = item_mods.base_rows(mods)
        self.assertGreater(len(rows), 1800)
        pools = {}
        for name, _, pool in rows:
            pools.setdefault(" ".join(core.words(name)), set()).add(pool)
        if not leave_out("the one base name with two pools", "client items"):
            self.assertEqual([n for n, p in pools.items() if len(p) > 1], ["energy blade"])
        for name, _, pool in rows[::20]:
            self.assertEqual(item_mods.find_base(name, rows, mods.pools()), (name, pool))

    def test_spelling(self):
        for name in ("ancestral tiara", "ÀNCESTRAL TIÁRA", " Ancestral-Tiara "):
            self.assertEqual(ask(name)["data"]["base"], "Ancestral Tiara")
        self.assertEqual(ask("adherents raiment")["data"]["base"], "Adherent's Raiment")
        self.assertEqual(ask("quarterstaff")["data"]["pool"], "quarterstaves")

    @needs("client items")
    def test_a_waystone_has_a_pool(self):
        self.assertEqual(ask("Waystone (Tier 16)")["data"]["pool"], "waystones-map-key-highest")

    def test_near_and_ambiguous(self):
        near = ask("Ancestrel Tiarra")
        self.assertEqual(near["status"], "not_found")
        self.assertIn("Ancestral Tiara", near["error"]["choices"])
        for name in ("gloves", "wand", "Energy Blade", "Str"):
            out = ask(name)
            self.assertEqual(out["status"], "ambiguous", name)
            for choice in out["error"]["choices"]:
                self.assertEqual(ask(choice)["status"], "ok", choice)

    def test_nothing_fits_says_why(self):
        top = ask("quarterstaves", text="(170-179)% increased Physical", ilvl=50)
        self.assertEqual((top["status"], top["error"]["retry"]["args"]["ilvl"]), ("not_found", 82))
        self.assertEqual(registry.run("get_item_mods", top["error"]["retry"]["args"], log=False)["status"], "ok")
        other = ask("quarterstaves", text="Trigger Skittering Stone")
        self.assertEqual(other["error"]["retry"]["args"]["source"], "conquerors")
        self.assertTrue(ask("helmets-int", text="energy shield maximum")["error"]["choices"])
        self.assertEqual(ask("quarterstaves", source="corrupted", side="prefix")["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
