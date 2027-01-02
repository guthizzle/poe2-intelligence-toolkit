#!/usr/bin/env python3
"""Tests for the route finder: its engine on a made-up item type, the price caps, and that a saved route reads back whole.

  python tools/tests/test_craft.py
"""
import contextlib
import io
import json
import math
from collections import Counter
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import craft  # noqa: E402
import craft_buyers  # noqa: E402
import craft_links  # noqa: E402
import craft_follow  # noqa: E402
import craft_page  # noqa: E402
import craft_vaal  # noqa: E402
import craft_market as market  # noqa: E402
import price_match  # noqa: E402
import route_finder  # noqa: E402

MODS = [("Phys1", "prefix", 60, "Phys", "(50-60)% increased Physical Damage", 100), ("Phys2", "prefix", 1, "Phys", "(10-20)% increased Physical Damage", 900),
        ("Acc1", "prefix", 1, "Acc", "+(50-60) to Accuracy Rating", 1000), ("Dex1", "suffix", 1, "Dex", "+(20-30) to Dexterity", 1000), ("Speed1", "suffix", 1, "Speed", "(20-25)% increased Attack Speed", 1000)]
COST = {"Orb of Transmutation": 0.01, "Orb of Augmentation": 0.01, "Orb of Annulment": 0.2, "Regal Orb": 0.1}


def engine(folder: str, kind: str = "Warstaff", implicits: tuple = (), cost: dict = COST, classes: dict = {"Phys1/roll": "P02"}, runes: dict | None = None, **more) -> route_finder.Engine:
    file = {"pool": "sticks", "kind": kind, "class": "Sticks", "essences": {}, "runes": runes or {},
            "mods": [{"id": i, "side": s, "src": "roll", "level": lv, "tier": 1, "family": f, "groups": [f], "text": t, "weight": w} for i, s, lv, f, t, w in MODS]}
    index = {"bases": [{"name": "Oak Stick", "pool": "sticks", "kind": kind, "level": 1, "implicits": list(implicits), "rate": 1.5, "hit": {"Physical": [40, 60]}}], "opens": {}, "prices": {"div": cost}}
    Path(folder, "sticks.json").write_text(json.dumps(file), encoding="utf-8")
    Path(folder, "index.json").write_text(json.dumps(index), encoding="utf-8")
    e = route_finder.Engine()
    e("open", sim=folder, base="Oak Stick", cost=cost, classes=classes, ilvl=82, finish="", **more)
    return e


class Streaks(unittest.TestCase):
    def test_crafts_and_pages_are_counted_apart_by_their_first_readers(self):
        said = lambda craft_, at, **by: [{"run": f"{craft_}@1", "at": f"2027-01-0{at}T10:{i:02}", "part": re.search("craft|page|use", k)[0], "reviewer": k, "verdict": v} for i, (k, v) in enumerate(by.items())]  # noqa: E731
        good = {"craft_a": "pass", "craft_b": "pass"}
        page = lambda n, **bad: {f"r{n}-page-a": "pass", f"r{n}-page-b": "pass", f"r{n}-use": "pass"} | {f"r{n}-{k}": v for k, v in bad.items()}  # noqa: E731
        rows = said("a", 2, **good, **page(1, use="fail")) + said("a", 3, **page(2)) + said("b", 4, **good, **page(3)) + said("c", 5, **good, **{"r4-page-a": "pass"})
        found = craft.streaks(rows, set())
        self.assertEqual(found["craft"][0], 3)
        self.assertEqual(found["page"], (2, [("a", False), ("a", True), ("b", True)]))   # the page is one for all crafts: each round of new readers is a review of it; the fourth is still going on
        self.assertEqual(craft.streaks(rows + said("d", 6, craft_a="fail"), set())["craft"][0], 0)
        self.assertEqual(craft.streaks(rows + said("d", 6, craft_a="fail"), set())["page"][0], 2)
        self.assertEqual(craft.streaks(rows, {("b", "r3-use")})["page"][0], 0, "a pass that names a fault isn't clean")
        self.assertEqual(craft.streaks(rows, {("b", "craft_a")})["craft"][0], 1)


class Unseen(unittest.TestCase):
    def test_starts_nobody_listed_are_looked_at_too(self):
        mod = lambda side, text, level, src="roll": {"side": side, "text": text, "level": level, "src": src}  # noqa: E731
        f = route_finder.Finder.__new__(route_finder.Finder)
        f.level, f.places, f.prices = 82, {"prefix": 3, "suffix": 3}, None
        f.lines = [mod("prefix", f"Adds {n} to {n} Fire damage to Attacks", n) for n in (10, 20, 30, 40)] + [mod("prefix", "+(5-9) to maximum Life", 1), mod("suffix", "+1 to Level of all Projectile Skills", 20),
                   mod("suffix", "+2 to Level of all Projectile Skills", 60), mod("suffix", "+3 to Level of all Projectile Skills", 90), mod("suffix", "+9 to Dexterity", 1), mod("suffix", "+99 to Spirit", 1, "abyss")]
        f.engine = type("E", (), {"look": staticmethod(lambda items: items)})
        price = {"Fire": 5, "Level": 20, "Life": 1, "Dex": 0}
        f.value = lambda pool, shown: [sum(v for x in s["lines"] for k, v in price.items() if k in x["text"]) for s in shown]
        got = f.unseen([], 2)
        self.assertEqual([x["text"] for x in got[0]["lines"]], ["Adds 30 to 30 Fire damage to Attacks", "+2 to Level of all Projectile Skills"], "the best pair, one tier below the top where there are many, within the item level")
        self.assertEqual([(s["rarity"], s["lines"][0]["locked"]) for s in got], [("magic", False)] * 2 + [("rare", True)])
        self.assertTrue(all(s["listed"] == 0 and "nobody looked" in s["why"] for s in got))
        self.assertEqual(len(f.unseen(got[:1], 2)), 2, "one that is for sale is searched with its own price")


class Engine(unittest.TestCase):
    """Only the big physical line is worth anything: 1 white in 20 gets it, and an Orb of Annulment clears a miss."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.e = self.opened()

    def opened(self, **how) -> route_finder.Engine:
        e = engine(self.folder.name, **how)
        for end in (e.run.stdout.close, e.run.stdin.close, e.run.wait, e.run.kill):
            self.addCleanup(end)
        return e

    def plan(self, price: float) -> tuple[float, dict]:
        start = {"rarity": "normal", "lines": [], "cost": 0.05}
        seen = self.e("explore", starts=[start], most=300, seconds=5)
        sell = {s["key"]: price if "P02" in s["key"] else 0.02 for s in seen["items"]}
        return self.e("solve", sell=sell, starts=seen["from"], dear=0)["worth"][seen["from"][0]], start

    def test_a_dear_goal_is_rolled_for_and_a_cheap_one_is_not(self):
        rich, start = self.plan(50.0)
        self.assertGreater(rich, 30)
        played = self.e("play", start=start, tries=400, seed=3, budget=1e9)["out"]
        hit = sum(any("Physical" in x[0] and x[4] != "x" for x in o["lines"]) for o in played)
        self.assertGreater(hit, 300, "a miss is worked on, not dropped")
        poor, _ = self.plan(0.03)
        self.assertLess(poor, 0.1)

    def test_what_a_finished_one_counts_for_can_fall_and_an_unpriced_one_still_counts(self):
        e = self.opened(classes={"Phys1/roll": "A0.0"})
        start = {"rarity": "normal", "lines": [], "cost": 0.05}
        key, = e("explore", starts=[start], most=300, seconds=5)["from"]
        worth = lambda brings: e("solve", sell={}, starts=[key], prize={"must": 1, "of": 0, "least": 0, "brings": brings, "costing": True}, dear=0)["worth"][key]  # noqa: E731
        rich, less = worth(500.0), worth(20.0)
        self.assertGreater(rich, 480)
        self.assertLess(less, 20, "the old answer would sink by only a use's cost at a time")
        self.assertAlmostEqual(rich - less, 480, delta=0.5)

    def test_every_point_says_where_it_leads(self):
        _, start = self.plan(50.0)
        places = self.e("plan", start=start, least=0.001)
        for p in places:
            self.assertEqual(bool(p["do"]), bool(p["to"]), p["key"])
            if p["to"]:
                self.assertAlmostEqual(sum(q for _, q in p["to"]), 1, places=6)

    def test_one_last_step_shows_every_line_it_can_bring(self):
        e = self.opened(cost=COST | {"Exalted Orb": 0.1, "Omen of Dextral Exaltation": 0.1})
        speed, dex = ({"text": t, "side": "suffix", "made": "roll", "locked": False} for t in ("22% increased Attack Speed", "+25 to Dexterity"))
        ways = {" ".join([w["use"], *w["omens"]]): w for w in e("lasts", start={"rarity": "rare", "lines": [speed, dex]})}
        orb = ways["Exalted Orb"]
        self.assertAlmostEqual(sum(p for _, p in orb["sets"]), 1.0, places=6)
        self.assertEqual({x["lines"][-1][0].split("% ")[-1] for x in orb["ends"] if "Physical" in x["lines"][-1][0]}, {"increased Physical Damage"})
        self.assertEqual(e("lasts", start={"rarity": "magic", "lines": [speed]}), [])

    def test_items_that_look_the_same_get_one_step_and_are_one_place(self):
        """Which line has the lowest level shows on no item, and the plan told them apart by it (2026-12-30)."""
        e = self.opened(classes={"Phys1/roll": "P02", "Speed1/roll": "S0", "Acc1/roll": "P1"}, cost={**COST, "Exalted Orb": 0.02})
        start = {"rarity": "magic", "lines": [{"text": "22% increased Attack Speed", "side": "suffix"}], "cost": 0.05}
        seen = e("explore", starts=[start], most=300, seconds=5)
        sell = {s["key"]: ("_S0" in s["key"]) * 9 + ("P02" in s["key"]) * 20 + 0.02 for s in seen["items"]}
        first = e("solve", sell=sell, starts=seen["from"], dear=0)["plan"]
        looks = lambda key: "|".join(",".join(sorted(x.split(","))) for x in key.replace("_", "").split("|"))  # noqa: E731
        met = lambda plan: Counter(looks(p["key"]) for p in e("plan", start=start, plan=plan, least=0, most=999))  # noqa: E731
        self.assertGreater(max(met(first).values()), 1, "it told some apart")
        easy = e("plain", start=start, plan=first)["plan"]
        self.assertEqual(max(met(easy).values()), 1)
        for p in e("plan", start=start, plan=easy, least=0, most=999):
            self.assertTrue(not p["to"] or abs(sum(q for _, q in p["to"]) - 1) < 1e-6)

    def test_playing_a_plan_leaves_the_chances_exact(self):
        """A few plays were counted as chances: one lucky hit made 4.8% of a line that comes 0.5% of the time (2027-01-01)."""
        e = self.opened(classes={"Phys1/roll": "P02", "Speed1/roll": "S0", "Acc1/roll": "P1"}, cost={**COST, "Exalted Orb": 0.02})
        start = {"rarity": "magic", "lines": [{"text": "22% increased Attack Speed", "side": "suffix"}], "cost": 0.05}
        seen = e("explore", starts=[start], most=300, seconds=5)
        plan = e("solve", sell={s["key"]: ("P02" in s["key"]) * 20 + 0.02 for s in seen["items"]}, starts=seen["from"], dear=0)["plan"]
        first = lambda: dict(e("plan", start=start, plan=plan, least=0, most=999)[0]["to"])  # noqa: E731
        was = first()
        e("play", start=start, tries=5, plan=plan, learn=True)
        now = first()
        self.assertEqual(was.keys(), now.keys())
        for k, chance in was.items():
            self.assertAlmostEqual(chance, now[k], places=6)

    def test_what_the_game_refuses_is_never_tried(self):
        found = self.plan(50.0)[1]
        first = self.e("choices", start=found, most=9)
        self.assertTrue(first and all(x["use"] == "Orb of Transmutation" for x in first), first)


    def test_an_aim_can_ask_for_a_total(self):
        """Neither line alone says whether the item is good enough: what they come to does."""
        e = self.opened(goals=[["Damage per second", 145]])
        items = [{"rarity": "rare", "lines": [{"text": t, "side": s} for t, s in lines]} for lines in ([("55% increased Physical Damage", "prefix")], [("55% increased Physical Damage", "prefix"), ("20% increased Attack Speed", "suffix")])]
        one, both = e("look", items=items)
        self.assertEqual([one["totals"]["Damage per second"], both["totals"]["Damage per second"]], [140, 167])
        self.assertEqual([one["key"][-2:], both["key"][-2:]], ["=0", "=1"], "an item that reaches it is a place of its own")
        aim = route_finder.Aim([], totals=[("Damage per second", 145)])
        self.assertEqual([aim.met(one), aim.met(both), aim.lacks(one), aim.lacks(both)], [False, True, 1, 0])

    def test_an_item_has_a_socket_for_each_rune_in_it(self):
        """Gloves with more runes than an orb gives sockets stopped the search of two bases (2026-12-31)."""
        runes = {name: "5% increased Attack Speed" for name in ("Oak Rune", "Ash Rune", "Elm Rune")}
        shown, = self.opened(runes=runes)("look", items=[{"rarity": "rare", "runes": list(runes), "sockets": 0, "lines": []}])
        self.assertTrue(shown["key"])

    def test_a_line_the_base_cannot_roll_is_told_apart(self):
        text = "9% increased Mana Cost Efficiency"
        e = self.opened(classes={route_finder.odd_key(text): "K0"})
        shown, = e("look", items=[{"rarity": "rare", "lines": [{"text": text, "side": "prefix"}]}])
        self.assertEqual(shown["lines"][0][4], "K0")

    def test_two_worthless_lines_are_marked_in_one_go(self):
        """An item with a locked line can't be marked again, so a loop that needs two locks is only found that way."""
        e = self.opened(kind="Gloves", cost={**COST, "Incurable Hide": 0.4}, guide=4)
        start = {"rarity": "rare", "lines": [{"text": "+25 to Dexterity", "side": "suffix"}, {"text": "22% increased Attack Speed", "side": "suffix"}], "cost": 1}
        seen = e("explore", starts=[start], most=50, seconds=5)
        e("solve", sell={s["key"]: 1.0 for s in seen["items"]}, starts=seen["from"], dear=0)
        both = [x for x in e("choices", start=start, most=99) if x["use"] == "Incurable Hide" and "” and “" in x["mark"]]
        self.assertEqual([round(x["cost"], 2) for x in both], [0.8])

    def test_a_base_that_allows_one_prefix_less_gets_none_while_magic(self):
        e = self.opened(implicits=("-1 Prefix Modifier allowed",))
        seen = e("explore", starts=[{"rarity": "normal", "lines": [], "cost": 1}], most=200, seconds=5)["items"]
        most = {r: max(sum(x[1] == "prefix" for x in s["lines"]) for s in seen if s["rarity"] == r) for r in ("magic", "rare")}
        self.assertEqual(most["magic"], 0)
        self.assertLessEqual(most["rare"], 2)


class Market(unittest.TestCase):
    ROLL = {"side": "prefix", "src": "roll", "level": 1}

    def test_a_modifier_of_two_lines_is_put_back_together(self):
        """The site adds its evasion to the plain evasion line."""
        pool = [{**self.ROLL, "text": "(40-50)% increased Evasion Rating"}, {**self.ROLL, "text": "(20-26)% increased Evasion Rating\n+(10-20) to maximum Life"}]
        shown = [{"text": "70% increased Evasion Rating", "side": "prefix", "many": True}, {"text": "+15 to maximum Life", "side": "prefix", "many": False}]
        own = market.whole(shown, market.doubles(pool))
        self.assertEqual(len(own), 2)
        plain, double = (int(x["text"].split("%")[0]) for x in own)
        self.assertEqual(plain + double, 70)
        self.assertTrue(40 <= plain <= 50 and 20 <= double <= 26, own)

    def test_three_modifiers_shown_as_two_lines_are_three(self):
        """Counted as two, a full item seemed to have a place left, and a bone on it a fortune."""
        pool = [{**self.ROLL, "text": "(101-110)% increased Energy Shield"}, {**self.ROLL, "text": "+(60-70) to maximum Energy Shield"}, {**self.ROLL, "text": "(36-41)% increased Energy Shield\n+(23-28) to maximum Energy Shield"}]
        shown = [{"text": "+93 to maximum Energy Shield", "side": "prefix", "many": True}, {"text": "140% increased Energy Shield", "side": "prefix", "many": True}]
        own = [x["text"] for x in market.whole(shown, market.doubles(pool))]
        self.assertEqual(len(own), 3)
        flat, more, (a, b) = int(own[0][1:3]), int(own[1].split("%")[0]), own[2].split("\n")
        self.assertEqual((more + int(a.split("%")[0]), flat + int(b[1:3])), (140, 93))

    def test_the_places_of_a_base(self):
        self.assertEqual(market.places(["-1 Prefix Modifier allowed\n-1 Suffix Modifier allowed"]), {"prefix": 2, "suffix": 2})
        self.assertEqual(market.places(["+2 Prefix Modifiers allowed", "-2 Suffix Modifiers allowed"]), {"prefix": 5, "suffix": 1})
        self.assertEqual(market.least_level(81), 75)

    def test_a_jewel_shows_its_stretched_lines(self):
        lines = [["17% increased Critical Damage Bonus", "suffix", "roll"], ["46% increased Effect of Suffixes", "prefix", "crafted"], ["9% increased Damage with Bows", "prefix", "roll"]]
        self.assertEqual([t for t, *_ in market.stretched(lines)], ["24% increased Critical Damage Bonus", "46% increased Effect of Suffixes", "9% increased Damage with Bows"])
        self.assertEqual(market.stretched(lines[:1]), lines[:1])

    def test_quality_lifts_a_level_only_with_room_for_it(self):
        amulet = lambda *texts: {"lines": [[t, "prefix", "roll", False, "x"] for t in texts]}  # noqa: E731
        plain, last = market.polished(amulet("+3 to Level of all Spell Skills"), {"Sibilant Catalyst": 0.2})
        self.assertIsNone(last)
        raised, last = market.polished(amulet("+3 to Level of all Spell Skills", "+20% to Maximum Quality"), {"Sibilant Catalyst": 0.2})
        self.assertEqual((raised["lines"][0][0], last["times"], round(last["cost"], 2)), ("+4 to Level of all Spell Skills", 34, 6.8))
        self.assertIsNone(market.polished(amulet("+3 to Level of all Projectile Skills", "+20% to Maximum Quality"), {"Sibilant Catalyst": 0.2})[1])

    def starts(self, base: str, rows: list[tuple[str, float]], **how) -> list[dict]:
        rows = [{"base": b, "div": div, "corrupted": False, "ilvl": "82", "time": datetime(2026, 1, 1), "mods": f"+4 to Level of all Melee Skills {{S1}} | +{20 + div} to Strength {{S3}}"} for b, div in rows]
        look = lambda items: [{"lines": [[x["text"], x["side"], x["made"], x["locked"], "S0.1" if "Level" in x["text"] else "x"] for x in i["lines"]]} for i in items]  # noqa: E731
        pool = [{**self.ROLL, "side": "suffix", "text": t} for t in ("+4 to Level of all Melee Skills", "+(10-30) to Strength")]
        with mock.patch.object(market, "white", lambda *a: (0.5, "assumed", 82)):
            return market.starts(look, rows, base, 50, pool=pool, **how)[1:]

    def test_a_fractured_line_that_only_an_essence_gives_is_the_one_crafted_line(self):
        rows = [{"base": "Oak Stick", "div": div, "corrupted": False, "ilvl": "82", "time": datetime(2026, 1, 1), "mods": "F:+20% to Maximum Quality {S1} | F:+4 to Level of all Melee Skills {S1}"} for div in (2, 5)]
        seen = []
        look = lambda items: [seen.append(i["lines"]) or {"lines": [[x["text"], x["side"], x["made"], x["locked"], "S0.1"] for x in i["lines"]]} for i in items]  # noqa: E731
        pool = [{**self.ROLL, "side": "suffix", "text": "+4 to Level of all Melee Skills"}, {**self.ROLL, "side": "suffix", "src": "essence", "text": "+20% to Maximum Quality"}]
        with mock.patch.object(market, "white", lambda *a: (0.5, "assumed", 82)):
            market.starts(look, rows, "Oak Stick", 50, pool=pool)
        self.assertEqual({x["text"]: x["made"] for x in seen[0]}, {"+20% to Maximum Quality": "craft", "+4 to Level of all Melee Skills": "roll"})

    def test_no_reader_gets_a_craft_whose_prices_nobody_looked_up(self):
        now = datetime.now(timezone.utc)
        rare = lambda div, roll: {"corrupted": False, "time": now, "words": {"+# to strength": f"+{roll} to Strength"}, "div": div}  # noqa: E731
        place = {"use": None, "role": "sell", "met": 1, "sells": 30.0, "lines": [{"text": "+30 to Strength", "good": 1}, {"text": "+9 to Dexterity", "good": 0}]}
        r = {"pool": "rings", "places": [place], "start_seen": f"{now:%Y-%m-%dT%H:%M:%SZ}", "start_listed": 2, "start_rarity": "magic", "uses": 20, "profit": 15, "promised": 15, "proof": "market", "brings": 20}
        made = {"sure": 15, "middle": 12}
        why = lambda sale, r=r, made=made: [x.split(":")[0] for x in self.unready(sale, r, made)]  # noqa: E731
        good = [rare(29, 30), rare(30, 31), rare(33, 28), rare(1, 12)]   # the last rolls far lower: no near copy
        self.assertEqual(why(good), [])
        self.assertIn("only 2 near copies", why(good[:2])[0])
        self.assertIn("ask 9 and 10 div", why([rare(9, 30), rare(10, 30)] + good)[0])
        self.assertIn("looked today", why(good, r | {"start_seen": "2026-12-20T10:00:00Z"})[0])
        self.assertIn("ordinary luck", why(good, made={"sure": 15, "middle": 2})[0])
        self.assertIn("a third less", why(good, r | {"brings": 60})[0])
        batch = {"n": 9, "each": 14.0, "mean": 17.0, "total": 126.0, "third": 8.0}
        self.assertEqual(why(good, made={"sure": 15, "middle": 2, "batch": batch}), [], "made nine at a time, the usual batch counts")
        self.assertIn("9 made together usually 4.0", self.unready(good, r, {"sure": 15, "middle": 2, "batch": batch | {"each": 4.0}})[0])
        self.assertIn("a third less", self.unready(good, r, {"sure": 15, "middle": 2, "batch": batch | {"third": -1.0}})[0])
        self.assertEqual(self.unready(good, r, {"sure": 15, "middle": 2, "uses": 4, "batch": batch | {"each": 5.0, "total": 45.0}}), [], "a very fast one counts as a whole")
        late = r | {"start_seen": "2026-12-01T00:00:00Z"}
        self.assertIn("nobody has looked today", self.unready(good, late, {"sure": 15, "middle": 15})[0])
        seen = {"sure": 15, "middle": 15, "calc": {}, "seen": r["start_seen"], "listed": 4}
        self.assertEqual(self.unready(good, late, {**seen, "calc": {"steps": 1}}), [], "a weapon's page is made from what is on sale now, whatever was seen when it was found")

    def test_one_method_on_several_bases_is_one_craft(self):
        row = lambda base, use, dps=None, start="rare": {"base": base, "start_rarity": start, "places": [{"use": use, "met": 1.0, "dps": dps}, {"use": "Orb of Annulment", "met": 0.1}]}  # noqa: E731
        swords = [row("Messer", "Greater Essence of Haste", 300, "magic"), row("Molten Hammer", "Greater Essence of Haste", 200, "magic")]
        said = craft.by_method([*swords, row("Gold Ring", "Exalted Orb")])
        self.assertIn("2 different methods", said)
        self.assertIn("ONE METHOD, 2 bases: Messer, Molten Hammer", said)
        self.assertNotIn("ONE METHOD", craft.by_method([row("Gold Ring", "Exalted Orb"), row("Gold Ring", "Chaos Orb")]))

    def test_a_batch_is_as_many_as_sell_and_every_base_counts_at_the_dearest_price(self):
        import craft_weapon
        on_sale = [(120.0, 2.0, "", "a"), (120.0, 3.0, "", "a"), (110.0, 3.0, "", "b"), (60.0, 1.0, "", "c"), (130.0, 90.0, "", "d")]
        sums = lambda made, r, tries: {"sums": {"nets": [0.0, 10.0, 50.0], "spent": r["start_cost"] + 4, "sure": 20 - made["cost"], "third": 9 - made["cost"], "uses": 4}, "needs": [["Test Bone", 1.0 if r["a"] == "a" else 0.1, 1, 1]], "ends": [[700, 20.0]]}  # noqa: E731
        with mock.patch.multiple(craft_weapon, starts=lambda r: on_sale, started=lambda r, t: {**r, "a": t}, bought=lambda m, t: m, work_out=sums):
            b = craft_weapon.together({"base": "Oak Staff"}, {"cost": 0.0}, [[50.0, 10.0], [120.0, 20.0]], 1.5)
            self.assertEqual((b["n"], b["start"], b["mean"], b["third"]), (3, 3.0, 17.0, 6.0))
            self.assertAlmostEqual(b["each"], b["total"] / 3, delta=0.06)
            self.assertEqual((b["loses"], b["one"]), (0.33, 7.0))
            self.assertEqual([x[:2] for x in b["fewer"]], [[1, 10.0], [2, 20.0]], "what one and two of them cost, for less money than all take")
            self.assertEqual(b["cost"], 30.0)
            self.assertEqual(b["needs"], [["Test Bone", 0.7, 1, 1]], "what the bases really bought need, not what the middle one on sale does")
            self.assertIn("The usual single one makes 7.0, and 33% lose money", craft_weapon.batch_words({"name": "x"}, b))
            self.assertIsNone(craft_weapon.together({"base": "Oak Staff"}, {"cost": 0.0}, [[50.0, 10.0], [120.0, 20.0]], 0.5), "one alone is no batch")

    def test_a_cheap_base_is_bought_though_a_dearer_one_brings_more(self):
        import craft_weapon
        on_sale = [(120.0, 3.0, "", "a"), (118.0, 3.0, "", "a"), (60.0, 0.5, "", "c"), (100.0, 9.0, "", "b")]
        sums = lambda made, r, tries: {"sums": {"nets": [20.0], "spent": 4.0, "sure": 9, "third": 9, "uses": 4}, "needs": [], "ends": [[700, 20.0]]}  # noqa: E731
        with mock.patch.multiple(craft_weapon, starts=lambda r: on_sale, started=lambda r, t: {**r, "a": t}, bought=lambda m, t: m, work_out=sums):
            b = craft_weapon.together({"base": "Oak Staff"}, {"cost": 0.0}, [[50.0, 10.0], [120.0, 20.0]], 1.5)
        self.assertEqual(sorted(b["lines"]), [60, 118, 120], "one at 0.5 that leaves more than one at 9 is taken before it")

    def test_a_start_with_one_level_more_is_followed_at_prices_of_its_own(self):
        import craft_weapon as w
        lv, fire = "+4 to Level of all Melee Skills", "Adds 1 to 9 Fire Damage"
        r = {"start_cost": 3.0, "places": [{"lines": [{"text": fire, "side": "prefix"}, {"text": lv, "side": "suffix"}]}]}
        on_sale = lambda x: [(100.0, 10.0, "", "strong"), (90.0, 12.0, "", "dear and weaker")] if "+5" in x["places"][0]["lines"][1]["text"] else []  # noqa: E731
        played, nets = [], [0.0, 16.0, 74.0]
        sums = lambda made, r, tries: played.append(made["buy"]["want"]) or {"calc": "its own", "sums": {"sure": 20.0, "middle": 6.0, "loses": 0.1, "nets": nets, "bad": 12.0}, "weaker": [[80, 24.0, 12.0, [0.0, 12.0, 60.0], 1.0]], "stronger": []}  # noqa: E731
        with mock.patch.multiple(w, starts=on_sale, asks=lambda r: [1], work_out=sums, search=lambda *a: "link"):
            up = w.one_level_more({"sure": 9.0, "buy": {"want": [fire, lv]}}, r)
            self.assertIsNone(w.one_level_more({"sure": 30.0, "buy": {"want": [fire, lv]}}, r), "it makes less than the craft itself")
        self.assertEqual(played[0], ["strong", "+5 to Level of all Melee Skills"], "one that is dearer and weaker isn't played")
        self.assertEqual((up["levels"], up["calc"], up["link"]), ("+5 to Level of all Melee Skills", "its own", "link"))
        self.assertEqual(up["table"][0][:3], [100, 13.0, 17.0])
        self.assertIn("+20.0 div on average, +6.0 usually, and 10% lose", up["rests"][2])

    def test_weak_ones_are_priced_by_own_sales_and_a_line_beside_the_damage_counts(self):
        import craft_weapon as w
        key = "# to level of all melee skills"
        own = [{"base": "Oak Staff", "div": v, "features": {"dps": 500.0, key: 4.0}} for v in (1.0, 2.0, 3.0)]
        pricer = mock.Mock(**{"item.side_effect": lambda x: (x["features"]["dps"] / 100 * (3 if w.line_worth.BESIDE in x["features"] else 1), None)})
        kinds = lambda: {"Oak Staff": "Staves"}  # noqa: E731
        with mock.patch.multiple(w, finished_like=lambda *a: [{"features": {}}], asked=lambda *a: ([[1000, 10.0, "x"]], "how"), on_sale=lambda pool: []), mock.patch.object(w.market, "Pricer", lambda *a: pricer), \
             mock.patch.multiple(w.sales, rated=lambda: own, classes=kinds):
            got = w.beyond_asks.__wrapped__("Oak Staff", "staves", "+4 to Level of all Melee Skills")
        low = dict(map(tuple, got["low"]))
        self.assertEqual(low[500], 2.0, "the middle of three own sales of about that damage, not the finder's 5")
        self.assertEqual(low[600], 6.0, "no own sales there: the finder's price")
        self.assertEqual({t for _, t in got["beside"]["times"]}, {w.TIMES}, "never more than the cap")

    def test_the_page_prices_a_weapon_as_the_finder_does_and_shows_only_real_asks(self):
        import craft_weapon
        now, key = datetime.now(timezone.utc), "# to level of all melee skills"
        row = lambda dps, div: {"features": {"dps": dps, key: 4.0}, "corrupted": False, "base": "Oak Staff", "time": now, "div": div, "open": 1}  # noqa: E731
        finder = mock.Mock(return_value=mock.Mock(**{"item.side_effect": lambda x: (x["features"]["dps"] / 100, None)}))
        with mock.patch.multiple(craft_weapon, on_sale=lambda pool: [row(400, 5.0), row(700, 14.0), row(800, 20.0)]), mock.patch.multiple(craft_weapon.market, Pricer=finder, sure=lambda base: {"words": "how sure"}), \
             mock.patch.object(craft_weapon.craft_sim, "bases", lambda: {"oak staff": {"name": "Oak Staff", "class": "Staves"}}):
            asks = craft_weapon.asked.__wrapped__("Oak Staff", "staves", "+4 to Level of all Melee Skills")[0]
            shares, how = craft_weapon.counted.__wrapped__("Oak Staff", "staves", "+4 to Level of all Melee Skills")
        self.assertEqual((asks, how), ([[400, 5.0, "Oak Staff"], [700, 14.0, "Oak Staff"], [800, 20.0, "Oak Staff"]], "how sure"))
        for (ask, part), dps in zip(shares, (400, 700, 800)):
            self.assertAlmostEqual(ask * part, dps / 100, delta=0.02)

    def test_the_most_to_pay_lets_the_batch_be_bought(self):
        import craft_weapon
        rows, weaker = [[131, 6, 12.9, .32, 10.2], [110, 5, 10.0, .35, 8.2], [40, 3.5, 4.0, .08, 5.6]], [[130, 20.0, 9.0, [3, 9, 30], 4.0], [123, 18.0, 8.0, [3, 9, 20], 3.5], [110, 15.0, 7.0, [3, 9, 20], 3.2]]
        self.assertEqual(craft_weapon.for_batch(rows, weaker, {"lines": [139, 133, 126], "start": 7.0}), [[125, 7.0, 11.0, .33, 10.5], [110, 5, 10.0, .35, 8.2], [40, 3.5, 4.0, .08, 5.6]])
        self.assertEqual(craft_weapon.for_batch(rows, weaker, {"lines": [139, 133], "start": 6.0}), rows, "the table allows them already")
        better = [[150, 40.0, 30.0, [10.0, 50.0, 60.0], 3.5]]
        self.assertEqual(craft_weapon.for_batch(rows, weaker + better, {"lines": [160, 152], "start": 9.0})[0][:3], [151, 9.0, 31.0], "bases stronger than the example are worked out as what they are")

    def test_every_base_has_its_top_price_by_one_rule(self):
        import craft_weapon
        even = lambda mean: [mean * k / 50 for k in range(101)]  # noqa: E731   from nothing to twice the average
        start = lambda a, mean: [a, mean, mean, even(mean), 2.0]  # noqa: E731
        got = craft_weapon.by_one_rule([[120, 6.0, 6.0, .5, 8.0]], [start(a, a / 10) for a in (130, 110, 100, 60, 50, 140, 160)])
        self.assertEqual([(a, most, left) for a, most, left, *_ in got], [(160, 8.0, 8.0), (140, 7.0, 7.0), (130, 6.5, 6.5), (120, 6.0, 6.0), (100, 5.0, 5.0), (60, 3.0, 3.0)])
        self.assertTrue(all(most / left == 1 for _, most, left, *_ in got), "the same profit for each div paid")

    def test_a_very_fast_batch_counts_as_a_whole_and_fits_one_inventory(self):
        import craft_batch
        with mock.patch.object(craft_batch, "size", lambda base: {"Staff": (2, 4), "Sword": (2, 3), "Ring": (1, 1)}[base]):
            needs = [["Test Bone", 1.0, 1, 1], ["Test Orb", 2.0, 3, 3]]
            self.assertEqual([craft_batch.room(b, needs) for b in ("Staff", "Sword", "Ring")], [6, 6, 45])
            self.assertEqual(craft_batch.room("Staff", needs * 7), 5, "the materials need a cell for each kind and stack")
            self.assertFalse(craft_batch.fits(["Staff"] * 6 + ["Sword"], []))
        batch = {"n": 6, "each": 8.0, "mean": 11.0, "total": 48.0}
        self.assertEqual([craft_batch.pays(batch, uses, 20) for uses in (4, 30, None)], [True, False, False])
        self.assertFalse(craft_batch.pays(batch | {"total": 30.0}, 4, 20))
        self.assertEqual(craft_batch.drawn([[2.0], [[1.0, 3.0]]])[0], 5.0)

    def unready(self, sale, r, made):
        with mock.patch.object(craft.market, "kept", lambda pool: sale), mock.patch.multiple(craft, unsourced=lambda r: "", unpriced=lambda r: "", too_few=lambda r: "", stronger_bases=lambda r: ""):
            return craft.unready(r, made)

    def test_a_reader_gets_no_craft_on_an_unsourced_number_few_buyers_or_the_weaker_base(self):
        self.assertIn("how many catalysts: 7", craft.unsourced({"basis": [{"what": "how many catalysts", "basis": "assumed", "says": "7"}]}))
        self.assertEqual(craft.unsourced({"basis": [{"what": "how many catalysts", "basis": "community", "says": "34"}, {"what": "odds", "basis": "assumed", "says": "x"}]}), "")
        import craft_page
        sold = {"places": [{"use": None, "role": "sell", "met": .5, "sells": 30.0, "lines": [{"text": "+30 to Strength"}]}], "base": "Gold Ring"}
        for level, says in (("none", "no price"), ("rough", "")):
            with mock.patch.object(craft.market, "sure", lambda *a, level=level: {"level": level, "words": "no price"}):
                self.assertEqual(craft.unpriced(sold), says)
        for n, says in ((99, True), (100, False)):
            with mock.patch.object(craft_page, "wanted_by", lambda r, n=n: [("Strength", 900), ("Melee Skills", n)]):
                self.assertEqual("only 99 characters" in craft.too_few({}), says)
        blade = lambda name, hit, pool="swords": {"name": name, "pool": pool, "kind": "Sword", "hit": {"Physical": [hit, hit]}, "rate": 1.5}  # noqa: E731
        bases = {b["name"].lower(): b for b in (blade("Own", 50), blade("Weak", 40), blade("Strong", 60), blade("Club", 90, "maces"))}
        r, now = {"base": "Own", "craft": "own--magic--p4-to-level-of-all-melee-skills", "start_rarity": "magic", "promised": 10.0, "places": [{"dps": 500}]}, f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"
        def says(runs):
            with mock.patch.object(craft.craft_sim, "bases", lambda: bases), mock.patch.object(craft, "asked", lambda q, of=(): [{"at": max((x["at"] for x in runs), default=None)}] if "max(at)" in q else runs):
                return craft.stronger_bases(r)
        run = {"craft": "strong--magic--p4-to-level-of-all-melee-skills--adds-to-cold-damage", "at": now, "promised": 20.0}
        self.assertEqual(says([]), f"Strong hits as hard and was not searched in the last {craft.FRESH} days")
        self.assertEqual(says([run]), "the same craft makes 20.0 on a Strong, and 10.0 on this one")
        self.assertEqual((says([run | {"promised": 10.5}]), says([run | {"craft": "strong--magic--p3-to-level-of-all-melee-skills"}])), ("", ""))

    def test_what_one_place_sells_for_goes_by_the_damage_it_rolled(self):
        sold = [(600 + n * 10, 50 + n * 5) for n in range(20)]
        got = route_finder.by_damage(sold)
        self.assertEqual((len(got), got[0]), (4, (620, 60.0)))
        self.assertGreater(got[-1][1], 120)
        self.assertEqual(route_finder.by_damage([(d, 50) for d, _ in sold]), [], "the same price for all needs no list")
        self.assertEqual(route_finder.by_damage([(None, b) for _, b in sold]), [], "armour has none")

    def test_a_white_start_of_a_lower_level_counts_when_the_best_level_has_none(self):
        row = lambda level, div: {"base": "Oak Stick", "div": div, "ilvl": str(level), "stats": f"corrupted={int(level == 60)} cheapest=1", "mods": ""}  # noqa: E731
        with mock.patch.object(market.listings, "saved", lambda *a: [row(80, 0.1), row(79, 0.08), row(80, 0.2), row(60, 0.01), row(82, 0.9)]):
            self.assertEqual(market.white("Oak Stick", 82, []), (0.1, "second cheapest of 4 saved white ones", 75))
        with mock.patch.object(market.listings, "saved", lambda *a: []):
            self.assertEqual((market.white("Oak Stick", 82, [])[0], market.white("Oak Stick", 82, [])[2]), (market.WHITE, 82))

    def test_a_start_costs_the_second_cheapest_listing_with_its_lines(self):
        own, = self.starts("Oak Stick", [("Oak Stick", 2), ("Oak Stick", 5), ("Oak Stick", 9)])
        self.assertAlmostEqual(own["cost"] - own["gold"] / 1e6 * market.GOLD, 5)
        self.assertEqual(own["lines"][1]["text"], "+25 to Strength", "it is the item sold at that price, not a better one")
        borrowed, = self.starts("Oak Stick", [("Ash Stick", 2), ("Ash Stick", 5)], worth=lambda shown: [30.0] * len(shown))
        self.assertGreater(borrowed["cost"], 30, "a dear base is never bought at a cheap one's price")
        self.assertEqual(self.starts("Oak Stick", [("Ash Stick", 2), ("Ash Stick", 5)], most={"prefix": 2, "suffix": 2}), [], "a base with fewer places is a market of its own")


    def test_lines_that_add_as_much_damage_are_worth_as_much(self):
        k = [("prefix", t) for t in ("Cold", "Lightning", "Fire")]
        got = route_finder.by_hits({k[0]: 1.2, k[1]: 1.6, k[2]: 4.0}, {k[0]: 0.1, k[1]: 0.1, k[2]: 0.3})
        self.assertAlmostEqual(got[k[0]], got[k[1]])
        self.assertGreater(got[k[2]], got[k[0]])

    def test_a_double_line_counts_as_the_single_one_it_holds(self):
        """A craft threw a line of physical damage and accuracy away as junk, and as a kind of its own it pushed cold damage out."""
        roll = lambda n, text, family: {"id": f"m{n}", "src": "Oak", "side": "prefix", "text": text, "family": family, "level": n}  # noqa: E731
        pool = [roll(1, "(20-20)% increased Physical Damage", "Physical"), roll(2, "(60-60)% increased Physical Damage", "Physical"), roll(3, "(70-70)% increased Physical Damage\n+(50-50) to Accuracy Rating", "Both"), roll(4, "+(50-50) to Accuracy Rating", "Accuracy")]
        texts = ["60% increased Physical Damage\n+50 to Accuracy Rating", "60% increased Physical Damage", "+50 to Accuracy Rating"]
        rows = [{"base": "Oak Stick", "corrupted": False, "div": n, "own": [{"text": t, "side": "prefix"}, {"text": "+9 to Strength", "side": "suffix"}]} for n, t in enumerate(texts * 3)]
        worth = lambda shown: 1 + sum(float(re.search(r"(\d+)% increased Physical", x["text"])[1]) for x in shown["lines"] if "Physical" in x["text"]) / 10  # noqa: E731
        engine, pricer = mock.Mock(look=lambda items: items), mock.Mock(models=[mock.Mock(estimate=worth)])
        with mock.patch.object(market, "lines", lambda r, pairs: r["own"]), mock.patch.object(market, "as_item", lambda base, shown: shown):
            got = route_finder.worthwhile(engine, pricer, "Oak Stick", rows, pool, 82, [], {"prefix": 1, "suffix": 1})["classes"]
        self.assertEqual(got.get("m3/Oak"), got["m2/Oak"], "as good as the single line of the same number")
        self.assertNotIn("m4/Oak", got)

    def test_cheap_rares_leave_room_for_magic_starts(self):
        """The magic start of the best craft of a base was cut from the list behind nine spoiled rares that cost less."""
        row = lambda div, *mods: {"base": "Oak Stick", "div": div, "corrupted": False, "ilvl": "82", "time": datetime(2026, 1, 1), "features": {}, "mods": " | ".join(mods)}  # noqa: E731
        rows = [row(0.1, f"+{n} to Strength {{S1}}", "+1 to Junk {S2}", "+1 to Junk {S3}") for n in range(20) for _ in "12"] + [row(2, "+99 to Strength {S1}")] * 2
        look = lambda items: [{"dps": 0, "lines": [[x["text"], x["side"], x["made"], x["locked"], x["text"] if "Strength" in x["text"] else "x"] for x in i["lines"]]} for i in items]  # noqa: E731
        with mock.patch.object(market, "white", lambda *a: (0.5, "assumed", 82)), mock.patch.object(market, "strength", lambda shown: {}):
            got = Counter(s["rarity"] for s in market.starts(look, rows, "Oak Stick", 50))
        self.assertEqual((got["magic"], got["rare"]), (1, market.NEAR))

    def test_a_start_in_words_says_which_line_is_crafted(self):
        f = types.SimpleNamespace(lines=[{"side": "prefix", "text": "(50-60)% increased Test", "src": "roll"}, {"side": "suffix", "text": "+(1-9) to Test", "src": "roll"}], base="Oak Stick", level=82, rows=[], places={"prefix": 3, "suffix": 3}, pairs=[])
        got = route_finder.Finder.named(f, "55% increased Test (crafted); +5 to Test (locked)", 1.0)["lines"]
        self.assertEqual([(x["text"], x["made"], x["locked"]) for x in got], [("55% increased Test", "craft", False), ("+5 to Test", "roll", True)])

    def test_a_lucky_find_has_to_be_for_sale_today(self):
        """The two best crafts started from items seen 2.5 days before: a search found neither."""
        row = lambda div, day, power: {"base": "Oak Stick", "div": div, "corrupted": False, "ilvl": "82", "time": datetime(2026, 1, day), "features": {}, "mods": f"+{power} to Strength {{S1}} | +{power} to Dexterity {{S2}} | +{power} to Intelligence {{S3}}"}  # noqa: E731
        look = lambda items: [{"dps": 0, "lines": [[x["text"], x["side"], x["made"], x["locked"], x["text"].split()[-1]] for x in i["lines"]]} for i in items]  # noqa: E731
        with mock.patch.object(market, "white", lambda *a: (0.5, "assumed", 82)), mock.patch.object(market, "strength", lambda shown: {}):
            cost = lambda rows: [round(s["cost"] - s["gold"] / 1e6 * market.GOLD) for s in market.starts(look, rows, "Oak Stick", 50) if s["rarity"] == "rare"]  # noqa: E731
            self.assertEqual(cost([row(3, 1, 9), row(4, 1, 9), row(20, 4, 9)]), [20], "the only one of today, at its own ask")
            self.assertEqual(cost([row(3, 4, 9), row(4, 4, 9), row(20, 4, 9)]), [4, 3], "of several, the second cheapest, and the cheapest as that very item")

    def test_a_weapon_starts_from_whatever_lines_give_its_damage(self):
        """With exact lines there was one like it in a week; with as much damage there are several today."""
        row = lambda div, dps, line, speed="": {"base": "Oak Stick", "div": div, "corrupted": False, "ilvl": "82", "time": datetime(2026, 1, 1), "features": {"dps": dps}, "mods": f"+4 to Level of all Melee Skills {{S1}} | +20 to Strength {{S3}} | {line} {{P1}}{speed}"}  # noqa: E731
        rows = [row(3, 510, "Adds 1 to 2 Fire Damage"), row(5, 500, "Adds 1 to 2 Cold Damage"), row(1, 300, "Adds 1 to 2 Lightning Damage"), row(9, 505, "Adds 3 to 4 Fire Damage"), row(2, 520, "Adds 5 to 6 Cold Damage", " | 25% increased Attack Speed {S1}")]
        look = lambda items: [{"dps": 0, "lines": [[x["text"], x["side"], x["made"], x["locked"], "S0.1" if "Level" in x["text"] or "Speed" in x["text"] else "x"] for x in i["lines"]]} for i in items]  # noqa: E731
        with mock.patch.object(market, "white", lambda *a: (0.5, "assumed", 82)), mock.patch.object(market, "strength", lambda shown: {"dps": 500}):
            got = [s for s in market.starts(look, rows, "Oak Stick", 50, pool=[{**self.ROLL, "side": "suffix", "text": "+4 to Level of all Melee Skills"}, {**self.ROLL, "side": "suffix", "text": "25% increased Attack Speed"}, {**self.ROLL, "side": "suffix", "text": "+(10-30) to Strength"}, *({**self.ROLL, "side": "prefix", "text": f"Adds (1-5) to (2-6) {k} Damage"} for k in ("Fire", "Cold", "Lightning"))]) if market.ANY_HITS in s["why"]]
        self.assertEqual([(round(s["cost"] - s["gold"] / 1e6 * market.GOLD, 2), s["listed"]) for s in got], [(5, 3)], "the second cheapest with that much damage; one with attack speed is another start, a weak one none")

    def test_a_dear_base_is_no_price_for_a_cheap_one(self):
        """A longsword was priced by greatswords, which ask twice as much for the same damage."""
        row = lambda base, dps, div: {"base": base, "div": div, "corrupted": False, "features": {"dps": dps, "+# to level of all melee skills": 4}}  # noqa: E731
        rows = [row(base, 600 + 2 * n, div) for n in range(20) for base, div in (("Dear", 40), ("Cheap", 10), ("Plain", 20), ("Plain", 20))]
        got = market.dearer(rows)
        self.assertGreater(got["Dear"], 1.5)
        self.assertLess(got["Cheap"], 0.7)
        self.assertEqual(round(got["Plain"], 2), 1.0)

    def test_a_stronger_weapon_sells_for_no_less(self):
        """A page gave 692 damage 15.1 div and 734 damage 13.4. A weapon with a level less is another market."""
        place = lambda n, dps, sells, met, good="+5", use=None: {"n": n, "dps": dps, "sells": sells, "met": met, "use": use, "lines": [{"good": good}]}  # noqa: E731
        got = craft.stronger_dearer([place(1, 0, 0, 1, use="Reveal"), place(2, 692, 15, 0.3), place(3, 734, 12, 0.1), place(4, 700, 5, 0.2, "+4"), place(5, 800, 40, 0.1)])
        self.assertEqual([round(p["sells"], 2) for p in got], [0, 14.25, 14.25, 5, 40])

    def test_armour_is_held_beside_stronger_and_one_line_short(self):
        """A robe with 975 energy shield and a line few have stood at 39 div while stronger ones asked 14 without it, and a rune that takes energy shield away "earned" 9 (2027-01-01)."""
        class Peak:
            def estimate(self, i): return 50.0 if i["features"]["es"] < 900 else 30.0   # the model drops off where it has few listings
        known = mock.Mock(**{"pays.return_value": True, "surely.return_value": 0.7, "of.side_effect": lambda pool, k: (1.0, 0.3, 19 if k == "seldom" else 500)})
        row = lambda n, **f: {"base": "Robe", "div": 14.0 + n, "corrupted": False, "features": f}  # noqa: E731
        p = market.Pricer("Robe", [row(n, es=1000.0) for n in range(market.KNOWN)], model=Peak())
        p.known, p.told = known, [1.0] * market.KNOWN
        self.assertEqual(min(Peak().estimate(i) for i in p._harder({"features": {"es": 850.0}})), 30.0)
        self.assertEqual(len(p._harder({"features": {"dps": 850.0}})), 1)
        self.assertAlmostEqual(p._one_short({"es": 975.0, "seldom": 47.0}), 15 * math.exp(0.7))
        self.assertEqual(p._one_short({"es": 975.0, "usual": 47.0}), math.inf, "a line most have is not taken from those without it")
        low = lambda item: ((19.0, None) if "more" not in item["features"] else (3.0, None))   # noqa: E731
        with mock.patch.object(p, "_priced", low):
            self.assertEqual(p.item({"features": {"es": 90.0, "more": 20.0}})[0], 19.0, "one good line more never lowers the price")
            self.assertEqual(p.item({"features": {"more": 20.0}})[0], 3.0, "only for armour and foci")
        p.same = p.same[:20]
        self.assertEqual((len(p._harder({"features": {"es": 850.0}})), p._one_short({"es": 975.0, "seldom": 47.0})), (1, math.inf), "a base with few listings says too little")

    def test_a_weapon_bought_for_its_damage_names_no_damage_line(self):
        line = lambda text, good, side="prefix": {"text": text, "good": good, "side": side, "made": "roll", "locked": False}  # noqa: E731
        fire, level, cold = line("Adds 1 to 2 Fire Damage", "damage"), line("+4 to Level of all Melee Skills", "+4", "suffix"), line("Adds 5 to 6 Cold Damage", "cold")
        r = craft.any_hits({"start_rarity": "rare", "places": [{"lines": [dict(fire), dict(level)], "marks": "“Adds 1 to 2 Fire Damage”", "dps": 500}, {"lines": [dict(fire), dict(level), dict(cold)], "marks": None}]})
        self.assertEqual([[x["good"] for x in p["lines"]] for p in r["places"]], [["", "+4"], ["", "+4", "cold"]])
        self.assertEqual(r["places"][0]["marks"], "its weakest damage line")
        self.assertIn("“Adds # to # Cold Damage”", craft.free_of(r), "one that has the line the craft adds can't get it")
        self.assertNotIn("Fire", " ".join(craft.free_of(r)))


class Pace(unittest.TestCase):
    def test_only_own_sales_say_how_fast_a_thing_sells(self):
        sale = lambda base, day, div=20: {"base": base, "div": div, "time": datetime(2026, 1, day)}  # noqa: E731
        staff = [sale("Oak Stick", 1 + n) for n in range(5)]
        self.assertEqual(market.pace(staff, "Oak Stick")[:2], (1.25, "sales"))
        self.assertEqual(market.pace(staff, "Ash Stick")[:2], (1.25, "sales"), "its slot sells, so it does too")
        self.assertEqual(market.pace(staff[:4], "Oak Stick")[1], "assumed")
        self.assertEqual(market.pace([sale("Oak Stick", 1 + n, 2) for n in range(5)], "Oak Stick")[1], "assumed", "cheap sales say nothing about dear ones")
        self.assertEqual(market.pace([sale("Oak Stick", 1 + n, 2) for n in range(5)], "Oak Stick", 1)[:2], (1.25, "sales"), "for a cheap craft they do")


class Aim(unittest.TestCase):
    def test_a_line_of_two_numbers_counts_by_their_average(self):
        pool = [{"id": f"L{n}", "src": "roll", "side": "prefix", "text": t} for n, t in enumerate(("Adds 1 to (4-6) Lightning damage", "Adds (1-3) to (48-59) Lightning damage"))]
        found = route_finder.aimed(pool, ["Adds 1 to 48 Lightning damage"], {"effect": {}})
        self.assertEqual(list(found["classes"]), ["L1/roll"], "the first number alone would let the weakest in")

    def test_a_modifier_with_the_line_as_one_of_its_parts_counts_by_that_part(self):
        pool = [{"id": f"L{n}", "src": "roll", "side": "prefix", "text": t} for n, t in enumerate(("(100-109)% increased Physical Damage", "(110-134)% increased Physical Damage", "(110-154)% increased Physical Damage\n15% reduced Attack Speed", "(20-24)% increased Physical Damage\n+(160-174) to Accuracy Rating"))]
        found = route_finder.aimed(pool, ["110% increased Physical Damage"], {"effect": {}})
        self.assertEqual(list(found["classes"]), ["L1/roll", "L2/roll"])

    def test_an_aim_is_met_by_all_it_must_have_and_enough_of_the_rest(self):
        aim = route_finder.Aim(["+2 to Level of all Projectile Skills"], ["a", "b", "c"], 2)
        shown = lambda *codes: {"ready": True, "lines": [["", "prefix", "roll", False, c] for c in codes]}  # noqa: E731
        self.assertTrue(aim.met(shown("A0.6", "A1.1", "A3.0", "x")))
        self.assertFalse(aim.met(shown("A0.6", "A1.1", "x")))
        self.assertFalse(aim.met(shown("A1.1", "A2.1", "A3.0")))
        self.assertFalse(aim.met({**shown("A0.6", "A1.1", "A3.0"), "ready": False}))

    def test_a_miss_brings_what_the_second_cheapest_like_it_asks(self):
        f = object.__new__(route_finder.Finder)
        f.near, f.misses = [(1, {"A1": 1}), (4, {"A1": 2, "A2": 0}), (9, {"A1": 1, "A2": 0})], {}
        self.assertEqual((f.miss({"A1": 1}), f.miss({"A2": 0}), f.miss({"A1": 2})), (4, 9, float("inf")))


class OwnUse(unittest.TestCase):
    """A piece somebody keeps: failures are sold and begun again until one is finished."""

    def finder(self) -> route_finder.Finder:
        f = object.__new__(route_finder.Finder)
        f.aim = route_finder.Aim(["+4 to Level of all Melee Skills"], own=True)
        return f

    def tries(self, finished: int, failed: int) -> tuple[list[dict], list[float]]:
        out = [{"ready": True, "spent": 5.0, "lines": [["", "suffix", "roll", False, "A0.0"]]}] * finished + [{"ready": True, "spent": 2.0, "lines": []}] * failed
        return out, [99.0] * finished + [1.0] * failed

    def test_the_cost_until_finished_is_what_a_try_costs_by_its_chance(self):
        got = self.finder().finishing(*self.tries(25, 75), start=1.0)
        self.assertAlmostEqual(got["cost"], (25 * 6 + 75 * 2) / 25)      # what a failure brings is off, what the finished one could bring isn't
        self.assertAlmostEqual(got["paid"], (25 * 6 + 75 * 3) / 25)
        self.assertIsNone(self.finder().finishing(*self.tries(2, 98), start=1.0), "two lucky ones say too little")

    def test_the_spread_comes_from_trying_until_one_is_finished(self):
        got = self.finder().kept(*self.tries(25, 75), 1.0)
        self.assertAlmostEqual(got["finish_starts"], 4)
        self.assertTrue(6 <= got["finish_typical"] < got["finish"] < got["finish_bad"])
        self.assertEqual(self.finder().kept(*self.tries(0, 9), 1.0), {})

    def test_the_command_for_the_real_item_names_the_same_aim(self):
        aim = route_finder.Aim(["+4 to X"], ["a", "b"], 1, 12.0, [("Energy Shield", 400.0)], own=True)
        self.assertEqual(aim.args(), '--want "+4 to X" --any "a" --any "b" --total "400 energy shield" --least 1 --own --sells 12')
        self.assertNotEqual(str(aim), str(route_finder.Aim(["+4 to X"], ["a", "b"], 1, 12.0, [("Energy Shield", 400.0)])))
        self.assertEqual(route_finder.Aim(["x"], own=True, no_sales=True).args(), '--want "x" --own --misses-worthless')


class Prices(unittest.TestCase):
    """The model's price is capped by what a buyer could take instead."""

    pool = "amulets"

    def pricer(self, model: float, listed: list[tuple[float, float]]) -> market.Pricer:
        p = object.__new__(market.Pricer)
        p.base, p.models = "Gold Amulet", [mock.Mock(estimate=lambda item: model)]
        p.same = [{"div": div, "features": {"es": good}} for div, good in sorted(listed)]
        p.told, p.known, p.pool = [0.0] * len(listed), None, self.pool
        p.asks, p.kept = {}, {}
        return p

    def price(self, *a, share=1.0):
        with mock.patch.object(market.quick_sale, "share", lambda *_: {"share": share}), mock.patch.object(price_match, "as_good", lambda known, pool, mine, other: other["es"] >= mine["es"]), mock.patch.object(market.item_value, "line_worth"):
            return self.pricer(*a).item({"features": {"es": 5}})

    def test_a_price_is_what_sales_bring_of_the_typical_ask(self):
        """Until 2027-01-02 the lowest ceiling was the price, and what sales bring was left out of it."""
        self.assertEqual(self.price(40, [], share=0.5), (20, None))
        self.assertEqual(self.price(40, [(3, 9), (10, 6), (15, 7)], share=0.5), (15, 15), "no cut on top of what a rival asks")

    def test_the_third_cheapest_as_good_is_the_most_it_brings(self):
        self.assertEqual(self.price(40, [(3, 9), (10, 6), (20, 7), (1, 2)]), (20, 20))
        self.assertEqual(self.price(4, [(3, 9), (10, 6), (20, 7)]), (4, 20))
        self.assertEqual(self.price(40, [(3, 9), (10, 6)]), (40, None), "two cheap ones are gone first")

    def test_the_energy_shield_of_a_focus_is_no_ceiling(self):
        listed = [(1, 0)] * market.THIN + [(3, 4)]
        self.assertEqual(self.price(40, listed)[0], 1)
        with mock.patch.object(Prices, "pool", "foci"):
            self.assertEqual(self.price(40, listed)[0], 40)

    def test_better_than_anything_listed(self):
        self.assertEqual(self.price(40, [(1, 0)] * market.THIN + [(10, 3), (30, 4), (60, 2)]), (30, None))

    def test_a_rival_weapon_is_of_the_same_class_as_strong_and_has_the_levels(self):
        p = self.pricer(40, [])
        row = lambda div, dps, level, base="Axe": {"div": div, "base": base, "features": {"dps": dps, "# to level of all melee skills": level}}  # noqa: E731
        p.fair, p.levelled, mine = {}, {}, {"dps": 500, "# to level of all melee skills": 4}
        p.slot = [row(1, 400, 4), row(2, 600, 3), row(10, 500, 4), row(11, 600, 5)]
        self.assertIsNone(p._rival(mine))
        p.slot, p.levelled = [*p.slot, row(10, 480, 4)], {}
        self.assertAlmostEqual(p._rival(mine), 10 * (500 / 480) ** market.STEEP)
        self.assertIsNone(p._rival(mine | {market.line_worth.BESIDE: 100}), "none of them has the damage the site's number leaves out")

    def test_it_says_when_nothing_gives_a_price(self):
        got = {"sales": 9, "kind": "Axes", "off": 0.3, "share": 0.6}
        with mock.patch.object(market.quick_sale, "share", lambda *_: got), mock.patch.object(market.listings, "bases", lambda: {"Axe": "axes"}), mock.patch.multiple(market.item_value, line_worth=mock.DEFAULT), \
             mock.patch.object(market.sales, "worked_out", lambda *_: {}), mock.patch.object(market, "alike", lambda *_: many):
            many = 2
            said = market.sure("Axe", ["+4 to Level of all Melee Skills"], 700)
            self.assertEqual(said["level"], "none")
            self.assertIn("needs a search for Axe or its like at about 700 damage", said["words"])
            many = 3
            self.assertEqual(market.sure("Axe", ["+4 to Level of all Melee Skills"], 700)["level"], "fair")
            got["sales"] = 0
            self.assertEqual(market.sure("Axe")["level"], "rough")

    def test_a_weak_item_never_costs_what_only_strong_ones_ask(self):
        """All saved listings came from a search for strong ones: nothing shows that anybody pays for a weak one."""
        strong = [(15 + n, 20) for n in range(12)]
        self.assertEqual(self.price(40, strong)[0], 0.0)
        self.assertEqual(self.price(40, [(2, 4), (1, 3), *strong])[0], 1)


class LineAsks(unittest.TestCase):
    """A half-made item with a rare line locked is worth far more than with it loose, and searches for that line alone say how much."""
    LINE = "+4 to Level of all Melee Skills"

    def asks(self, pool: str, base: str, specs: list[dict], results: dict[str, list[tuple[str, str]]]) -> dict:
        now, con = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), sqlite3.connect(":memory:")
        con.execute("create table line_search (id, item, words, least, locked)")
        con.execute("create table listing_seen (search, time, state, base, price_amount, price_unit, listing_id)")
        con.executemany("insert into line_search values (:id, :item, :words, :least, :locked)", market.records._line_searches(json.dumps(specs)))
        con.executemany("insert into listing_seen values (?, ?, 'listed', ?, ?, 'divine', ?)", [(name, now, of, ask, f"{name}-{n}") for name, rows in results.items() for n, (ask, of) in enumerate(rows)])
        with mock.patch.object(market.records, "connect", lambda *_: con):
            return market.line_asks.__wrapped__(pool, base)

    def test_a_search_for_one_line_alone_gives_its_price_locked_and_loose(self):
        maces = lambda *asks: [(a, "Crown Mace") for a in asks]  # noqa: E731
        got = self.asks("one-hand-maces", "Crown Mace", [
            {"id": "loose", "mods": [self.LINE + " :: 4:", "# Empty Modifiers :: 2:2"], "filters": ["corrupted=no"]}, {"id": "other-locked", "mods": [self.LINE + " :: 4:"]},
            {"id": "locked", "mods": ["fractured: " + self.LINE + " :: 4:"]}, {"id": "with-more", "mods": ["fractured: " + self.LINE + " :: 4:", "#% increased Physical Damage :: 100:"]},
            {"id": "strong", "mods": ["fractured: " + self.LINE + " :: 4:"], "filters": ["pdps=300:"]}, {"id": "swords", "mods": ["fractured: " + self.LINE + " :: 4:"]},
            {"id": "one-base", "item": "Molten Hammer", "mods": ["fractured: " + self.LINE + " :: 4:"]}, {"id": "few", "mods": ["fractured: " + self.LINE + " :: 3:"]}],
            {"loose": maces(6, 7, 8, 9, 9), "other-locked": maces(4, 5, 6, 6, 7), "locked": maces(40, 45, 50, 55, 60), "with-more": maces(1, 1, 1, 1, 1), "strong": maces(1, 1, 1, 1, 1),
             "swords": [(2, "Molten Shortsword")] * 5, "one-base": maces(1, 1, 1, 1, 1), "few": maces(1, 1)})
        line = market.shape(self.LINE)
        self.assertEqual(got, {(line, False): [(4.0, 5.0)], (line, True): [(4.0, 45.0)]}, "the cheaper of two loose ones; nothing from a search that asked for more, another kind, another base or too few")

    def test_a_locked_line_counts_only_from_the_roll_asked_for(self):
        asks = {(market.shape(self.LINE), True): [(4.0, 45.0)], (market.shape(self.LINE), False): [(4.0, 6.0)]}
        told = [market.alone(asks, marks) for marks in ([(self.LINE, True)], [(self.LINE, False)], [("+3 to Level of all Melee Skills", True)], [])]
        self.assertEqual(told, [45.0, 6.0, 0.0, 0.0])

    def test_places_with_a_good_line_locked_stay_apart_where_a_lock_is_worth_something(self):
        locked, loose, junk = "r|x|S05.4!,x", "r|x|S05.4,x", "r|x!|S05.4,x"
        self.assertEqual([route_finder.twin(k) for k in (locked, junk)], [loose, loose])
        self.assertEqual([route_finder.twin(k, True) for k in (locked, junk)], [locked, loose])


class Asks(unittest.TestCase):
    def test_a_worthless_line_swapped_is_no_gain(self):
        shown = lambda *codes: {"ready": True, "lines": [["", "prefix", "roll", False, c] for c in codes]}  # noqa: E731
        f = types.SimpleNamespace(slot="", kind="Ring", aim=None, share=0.5, cost={}, line_asks={}, asks=[(route_finder.good_of(shown("P1", "P2", "x")), 12.0)])
        pool = lambda items: [(100.0, None)] * len(items)  # noqa: E731
        self.assertEqual(route_finder.Finder.value(f, pool, [shown("P1", "P2"), shown("P1", "x"), shown("P1", "P2", "S1"), shown("P1", "P1")]), [6.0, 6.0, 100.0, 100.0])
        line = "+4 to Level of all Melee Skills"
        f.line_asks, locked = {(market.shape(line), True): [(4.0, 45.0)]}, lambda lock: {"ready": True, "lines": [[line, "suffix", "roll", lock, "P1"]]}  # noqa: E731
        self.assertEqual(route_finder.Finder.value(f, pool, [locked(False), locked(True)]), [6.0, 22.5], "but a lock that searches found to be worth more is one")


class Buyers(unittest.TestCase):
    """Casters wear mana and cast speed, attackers damage to attacks: nobody pays for both on one ring (owner, 2026-12-30)."""
    MANA, CAST, FIRE = "+151 to maximum Mana", "16% increased Cast Speed", "Adds 9 to 14 Fire damage to Attacks"

    def setUp(self):
        worn = [{"kinds": craft_buyers.kinds(own)} for own in [[self.MANA, self.CAST]] * 12 + [[self.FIRE]] * 12 + [[self.FIRE, self.MANA]]]
        found = frozenset(craft_buyers.apart(worn))
        for name, says in (("strangers", lambda slot: found), ("worn", lambda slot: tuple({**w, "who": "a", "skill": "b", "ascendancy": "c", "level": 95, "name": "d"} for w in worn))):
            p = mock.patch.object(craft_buyers, name, says)
            p.start()
            self.addCleanup(p.stop)

    def test_lines_hardly_ever_worn_together_have_different_buyers(self):
        self.assertEqual(craft_buyers.clash("rings", [self.MANA, self.CAST]), [])
        self.assertEqual(craft_buyers.clash("rings", [self.MANA, "+20 to Dexterity", "Adds 1 to 40 Lightning damage to Attacks"]), [(0, 2)], "the element makes no other buyer")

    def test_each_buyer_pays_only_for_the_lines_it_wants(self):
        line = lambda text: [text, "prefix", "roll", False, "P0"]  # noqa: E731
        both = [[x[0] for x in own] for own in craft_buyers.one_buyer("rings", [line(self.MANA), line(self.FIRE), line(self.CAST)])]
        self.assertEqual(both, [[self.MANA, self.CAST], [self.FIRE]])
        f = types.SimpleNamespace(slot="rings", kind="Ring", aim=None, share=1.0, cost={}, asks=[])
        f.engine = types.SimpleNamespace(look=lambda items: [{"ready": True, "lines": [line(x["text"]) for x in i["lines"]]} for i in items])
        f.value = types.MethodType(route_finder.Finder.value, f)
        worth = {self.MANA: 4.0, self.CAST: 5.0, self.FIRE: 6.0}
        pool = lambda items: [(sum(worth[x[0]] for x in s["lines"]), None) for s in items]  # noqa: E731
        item = {"rarity": "rare", "runes": [], "sockets": 0, "ready": True}
        self.assertEqual(f.value(pool, [item | {"lines": [line(self.MANA), line(self.FIRE), line(self.CAST)]}, item | {"lines": [line(self.FIRE)]}]), [9.0, 6.0])

    def test_what_stops_a_craft_from_being_offered(self):
        place = lambda n, use, *lines: ({"n": n, "use": use, "role": "go on" if use else "sell", "met": 1.0, "sells": 30.0}, [{"n": n, "text": t, "good": t} for t in lines] + [{"n": n, "text": "junk", "good": ""}] * (full - len(lines)))  # noqa: E731
        full, slot = 6, "rings"
        def faults(first, last, **more):
            places = [place(1, "Chaos Orb", *first), place(2, None, *last)]
            return craft_buyers.faults({"proof": "market", "loses": 0.2, "typical": 5.0, "profit": 20.0, "promised": 20.0, "brings": 30.0, "uses": 5.0, "start_rarity": "rare", "start_cost": 20.0, "start_listed": 3, "places": [p for p, _ in places], "lines": [x for _, own in places for x in own]} | more, slot)
        self.assertEqual(faults([self.MANA], [self.MANA, self.CAST]), [])
        self.assertIn("no one buyer wants both", faults([self.MANA], [self.MANA, self.FIRE])[0])
        self.assertIn("most finished ones no longer have", faults([self.FIRE], [self.MANA, self.CAST])[0])
        self.assertIn("usually loses money", faults([self.MANA], [self.MANA, self.CAST], loses=0.6)[0])
        self.assertEqual(faults([self.MANA], [self.MANA, self.CAST], uses=1.0, loses=0.0, brings=90.0), [], "without own sales it is unproven, not refused")
        new = {"profit": 20.0, "promised": 20.0, "brings": 90.0, "uses": 1.0, "loses": 0.0}
        self.assertEqual([len(craft_buyers.doubts(new | {"proof": p})) for p in ("market", "sales")], [3, 0])
        lucky = {"at": "2026-12-30T07:00:00Z", "start_seen": "2026-12-27T21:00Z"}
        self.assertIn("lucky find, last seen for sale 58 hours ago", " ".join(faults([self.MANA, self.CAST, "+3 to Level of all Spell Skills"], [self.MANA, self.CAST, "+3 to Level of all Spell Skills"], proof="sales", **lucky)))
        self.assertEqual(faults([self.MANA], [self.MANA, self.CAST], **lucky), [], "a start with one good line is always for sale")
        self.assertIn("better than anything on sale", faults([self.MANA], [self.MANA, self.CAST], proof="guess")[0])
        full = 4
        self.assertIn("stops half way", faults([self.MANA], [self.MANA, self.CAST])[0])
        self.assertIn("stops half way", faults([self.MANA], [self.MANA, self.CAST], proof="sales")[0], "the same for what was sold before")
        slot = "boots"
        self.assertIn("boots without movement speed: the owner wants it on every pair (2026-12-26)", faults([self.MANA], [self.MANA], proof="sales"))
        self.assertNotIn("boots without", " ".join(faults([self.MANA], [self.MANA, "30% increased Movement Speed"], proof="sales")))

    def test_how_long_a_craft_is(self):
        """The owner's own three examples, 2027-01-01: a bone on a rare with five modifiers, a magic base, rolling for the best lines."""
        rules = craft.craft_rules
        self.assertEqual([rules.length(*x) for x in (("rare", 2), ("magic", 4), ("rare", 30), ("normal", 60), ("rare", 200), ("magic", 75))], ["short", "medium", "medium", "medium", "long", "long"])
        self.assertEqual([rules.together(*x) for x in (("normal", 0.1, 0), ("magic", 1.0, 3), ("rare", 2.0, 40), ("rare", 40.0, 12), ("magic", 1.0, None))], [5, 3, 5, 1, 1])

    def test_an_item_to_keep_is_named_whole(self):
        """The search stops at what was named, so a short wish gave crafts that stop half way (2026-12-30)."""
        asks = lambda *must, least=0: craft.half_done(types.SimpleNamespace(base="Ruby Ring", ilvl=80), route_finder.Aim(list(must), ["+31% to Fire Resistance"] * 6, least))  # noqa: E731
        with mock.patch.object(craft, "bone_lines", return_value=[{"text": "+13% to Cold and Chaos Resistances", "side": "suffix", "src": "abyss", "pool": "rings"}]):   # a fresh copy has no craft tables
            self.assertEqual(len(asks("+80 to maximum Life", least=2)), 2)
            self.assertEqual(asks("+80 to maximum Life", "+13% to Cold and Chaos Resistances", least=4), [])
        with mock.patch.object(craft, "bone_lines", return_value=[{"text": "+13% to Cold and Chaos Resistances", "side": "suffix", "src": "abyss", "pool": "boots-str"}]):
            self.assertEqual(asks("+80 to maximum Life", "+13% to Cold and Chaos Resistances", least=4), ["boots need movement speed, and --want names none"])
            self.assertEqual(asks("30% increased Movement Speed", "+13% to Cold and Chaos Resistances", least=4), [])

    def test_every_line_of_a_base_names_its_pool(self):
        """half_done asks for it: without it every search with --own stopped (2026-12-31)."""
        line = {"id": "a", "text": "+13% to Cold and Chaos Resistances", "side": "suffix", "src": "abyss", "level": 1}
        with mock.patch.object(craft.craft_sim, "bases", return_value={"oak boots": {"name": "Oak Boots", "pool": "boots-str", "kind": "Boots"}}), mock.patch.object(craft.craft_sim, "pool", return_value={"mods": [line]}):
            self.assertEqual([m["pool"] for m in craft.bone_lines("Oak Boots", 80)], ["boots-str"])
            aim = route_finder.Aim(["+80 to maximum Life", "+13% to Cold and Chaos Resistances"], ["+31% to Fire Resistance"] * 6, 4)
            self.assertEqual(craft.half_done(types.SimpleNamespace(base="Oak Boots", ilvl=80), aim), ["boots need movement speed, and --want names none"])

    def test_a_last_line_nobody_pays_for_counts_as_an_open_one(self):
        """Half of the ends got a worthless sixth line, and the craft was refused for stopping half way (2026-12-31)."""
        line = lambda n, side, text, good="": {"n": n, "side": side, "text": text, "good": good}  # noqa: E731
        whole = lambda n: [line(n, "prefix", f"Adds {i} to 9 Fire Damage", "fire") for i in (1, 2, 3)] + [line(n, "suffix", "+4 to Level of all Melee Skills", "levels"), line(n, "suffix", "24% increased Attack Speed", "speed")]  # noqa: E731
        ends = [{"n": n, "use": None, "role": "sell", "met": 0.5, "sells": 9.0, "dps": 700.0} for n in (1, 2)]
        run = {"pool": "sticks", "base": "Oak Stick", "finish": None, "places": ends, "lines": whole(1) + whole(2) + [line(2, "suffix", "+20 to Dexterity")]}
        saved = [{"base": "Oak Stick", "corrupted": False, "div": 5.0 + i % 7, "features": {"dps": 600.0 + 10 * i}, "mods": "+4 to Level of all Melee Skills", "rarity": {"# to dexterity": {"side": "suffix"} if i % 2 else None}} for i in range(60)]
        with mock.patch.object(craft_buyers.market, "kept", return_value=saved):
            left = craft_buyers.spare(run)
        self.assertEqual((left["side"], left["same"], left["more"]), ("suffix", ["# to dexterity"], []))

    def test_an_opening_is_a_group_of_good_lines_that_asks_far_more_than_what_lacks_one(self):
        import craft_targets
        mods = [{"id": f"{n}{t}", "side": side, "src": "roll", "level": 1, "tier": 3 - t, "family": n, "groups": [n], "weight": 100, "text": text.format(t * 10, t * 10 + 9)}
                for n, side, text in (("life", "prefix", "+({}-{}) to maximum Life"), ("mana", "prefix", "+({}-{}) to maximum Mana"), ("fire", "suffix", "+({}-{})% to Fire Resistance")) for t in (1, 2, 3)]
        row = lambda div, *own: {"base": "Oak Stick", "corrupted": False, "div": div, "own": own}  # noqa: E731
        whole = ("+38 to maximum Life", "prefix"), ("+38 to maximum Mana", "prefix"), ("+38% to Fire Resistance", "suffix")
        rows = [row(100 + n, *whole) for n in range(4)] + [row(1, *whole[:2]), row(1, *whole[1:]), row(2, *whole[:2], ("+12% to Fire Resistance", "suffix"))]
        with mock.patch.object(craft_targets.market, "lines", lambda r, pairs: [{"text": t, "side": s} for t, s in r["own"]]):
            found = craft_targets.openings("Oak Stick", rows, mods, 1.0, 20, 1000)
            self.assertEqual(craft_targets.openings("Oak Stick", rows[1:], mods, 1.0, 20, 1000), [], "three listings are too few")
        self.assertEqual([sorted(o["lines"]) for o in found], [["+30 to maximum Life", "+30 to maximum Mana", "+30% to Fire Resistance"]])
        self.assertEqual((found[0]["brings"], found[0]["seen"]), (101, 4))

    def test_a_search_for_starts_asks_for_a_free_place_and_a_weapons_damage(self):
        import craft_starts
        rows = [{"base": "Oak Stick", "pool": "sticks", "corrupted": False, "features": {"dps": 100.0 + n, "# to level of all melee skills": 3.0}, "words": {"# to level of all melee skills": "+3 to Level of all Melee Skills"}} for n in range(20)]
        with mock.patch.object(craft_starts.item_value, "line_worth", lambda: types.SimpleNamespace(surely=lambda pool, line: 1.0)):
            got = craft_starts.search("weapon.stick", rows)
        self.assertEqual((got["filters"][0], got["any"], got["any_min"], got["mods"]), ("dps=110:", ["+3 to Level of all Melee Skills :: 3:"], 1, ["# Empty Modifiers :: 1:"]))
        import listings
        self.assertLessEqual(set(got), listings.SPEC, "a field no search reads is left out without a word")
        magic = [r | {"mods": "Adds 10 to 20 Fire Damage {P1} | F:50% increased Physical Damage {P1} | +3 to Level of all Melee Skills {S1}"} for r in rows]
        with mock.patch.object(craft_starts.item_value, "line_worth", lambda: types.SimpleNamespace(surely=lambda pool, line: 1.0)):
            got = craft_starts.search("weapon.stick", magic, magic=True)
        self.assertEqual((got["rarity"], got["any"], got["any_min"]), ("magic", ["+3 to Level of all Melee Skills :: 3:", "Adds 10 to 20 Fire Damage :: 15:"], 2), "a fractured line is no line of a magic item's own")

    def test_what_to_buy_says_which_worthless_lines_are_fractured(self):
        """A loop that lives off a locked prefix was to be started from "2 other prefixes, whatever they are" (2026-12-30)."""
        line = lambda side, locked: {"side": side, "locked": locked, "good": ""}  # noqa: E731
        r = {"places": [{"lines": [line("prefix", 1), line("prefix", 0), line("suffix", 1), {"side": "suffix", "locked": 0, "good": "+3"}]}]}
        self.assertEqual(craft.rest_of(r), "2 other prefixes (1 fractured) and 1 other suffix (it is fractured)")

    def test_a_forgemark_on_a_worthless_line_names_no_line(self):
        lines = [["+202 to Evasion Rating", "prefix", "roll", False, "x"], [self.MANA, "prefix", "roll", False, "P0"]]
        self.assertEqual(craft.marked("+202 to Evasion Rating", lines), "any prefix you don't need")
        self.assertEqual(craft.marked(self.MANA, lines), f"“{self.MANA}”")

    def test_a_craft_is_offered_only_when_enough_readers_passed_it_and_none_failed_it(self):
        run = {"id": "stick@1", "craft": "stick", "at": "2099-01-01T00:00:00Z", "base": "Oak Stick", "pool": "sticks", "start_rarity": "magic", "start_cost": 1.0, "start_listed": 3, "profit": 5.0, "promised": 4.0, "error": 0.5, "spent_bad": 4.0, "sells_day": 1.0, "profit_day": 5.0, "brings": 7.0, "proof": "market"}
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import craft, records; craft.save([json.loads(sys.argv[2])]); out = [len(craft.best())]\n"
                "for n, (part, who, says) in enumerate([('craft', 'a', 'pass'), ('craft', 'b', 'fail'), ('page', 'c', 'pass'), ('page', 'd', 'pass'), ('craft', 'b', 'pass'), ('use', 'e', 'pass')]):\n"
                "    records.add('craft-reviews', {'run': 'stick@1', 'at': sys.argv[3] + f'-01-0{n + 1}', 'reviewer': who, 'part': part, 'verdict': says, 'why': 'x'}); out.append(craft.reviewed('stick@1'))\n"
                "print(json.dumps(out + [len(craft.best())]))")
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", code, str(ROOT / "tools"), json.dumps(run), "2099"], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), [0, "waiting", "failed", "failed", "failed", "waiting", "passed", 1], "the last one only uses the page")
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", code, str(ROOT / "tools"), json.dumps(run), "2026"], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
        self.assertEqual(json.loads(done.stdout)[5], "passed", "pages read before there was such a reader stay passed")


class BroughtDown(unittest.TestCase):
    def test_prices_add_up_to_the_profit_shown(self):
        places = [{"n": 1, "use": "Orb", "cost": 2.0, "sells": 5.0, "worth": 28.0, "to": [(2, 1.0)]}, {"n": 2, "use": None, "cost": 0.0, "sells": 30.0, "worth": 30.0, "to": []}]
        first, last = craft.brought_down({"finish": None, "start_cost": 10.0, "promised": 18.0, "profit": 3.0, "spent": 12.0}, places)
        self.assertEqual((last["sells"], first["worth"] - 10), (15.0, 3.0))   # start 10, orb 2: sold at 15 it makes the 3 the page says
        self.assertEqual(craft.brought_down({"finish": None, "start_cost": 10.0, "promised": 3.0, "profit": 4.0, "spent": 12.0}, places)[1]["sells"], 15.0)   # the lower of the two is the profit shown


class Links(unittest.TestCase):
    LINES = {"kind": "armour.gloves", "prefix": [[f"Adds # to # {e} damage to Attacks", "", [[n, f"Adds ({10 - n}-{11 - n}) to ({20 - n}-{21 - n}) {e} damage to Attacks", [[[e], 15 - n, 16 - n]]] for n in (1, 2, 3)]] for e in ("Fire", "Cold", "Physical")],
             "suffix": [["+# to Level of all Melee Skills", "", [[1, "+2 to Level of all Melee Skills", [[["m"], 2, 2]]]]]]}

    def test_every_way_the_tiers_can_fall_is_one_search(self):
        wanted = [("prefix", 0, 2), ("prefix", 1, 0), ("suffix", 0, 0)]
        sure, worst, best = craft_links.asks(self.LINES, wanted)
        self.assertEqual(sure["filters"], [{"id": "m", "value": {"min": 2}}])
        self.assertEqual((worst["value"]["min"], [f["value"]["min"] for f in worst["filters"]]), (2, [12, 12, 12]))
        self.assertEqual((best["value"]["min"], [f["value"]["min"] for f in best["filters"]]), (1, [14, 14, 14]))

    def test_a_line_gets_the_tier_its_rolls_reach(self):
        self.assertEqual(craft_links.tier(self.LINES["prefix"], "Adds 8 to 18 Cold damage to Attacks"), (1, 1))
        self.assertIsNone(craft_links.tier(self.LINES["suffix"], "+5 to Strength"))

    def test_one_link_less_each_line(self):
        said, links = craft_links.links("Test Gloves", [("prefix", "Adds 9 to 19 Fire damage to Attacks"), ("prefix", "Adds 7 to 17 Cold damage to Attacks"), ("suffix", "+2 to Level of all Melee Skills")], self.LINES)
        self.assertIn("T3 Adds # to # Cold", said)
        self.assertEqual([w for w, _ in links], ["all of it on Test Gloves", "all of it on any base of the kind", "without one adds # to # damage to attacks", "without +# to Level of all Melee Skills"])


class InHand(unittest.TestCase):
    def test_an_item_in_hand_sells_for_its_own_price_and_a_bought_one_for_no_more_than_its_ask(self):
        """It cost nothing, so it once counted as worth nothing, and `next` said to go on with everything."""
        resold = lambda cost: route_finder.Finder.resold(types.SimpleNamespace(share=0.5), {"cost": cost}, 6.0)  # noqa: E731
        self.assertEqual([resold(0.0), resold(8.0), resold(20.0)], [6.0, 4.0, 6.0])


class LastStep(unittest.TestCase):
    def finder(self, price):
        look = lambda starts: [{"level": int(re.search(r"\d+", s["lines"][0]["text"])[0])} for s in starts]  # noqa: E731
        return types.SimpleNamespace(cost={route_finder.SANCTIFY: 0.6}, prices=None, engine=types.SimpleNamespace(look=look), value=lambda _, shown: [price[s["level"]] for s in shown])

    def test_sanctifying_moves_a_level_line_up_or_down_and_is_told_only_when_nothing_is_hidden(self):
        start = {"rarity": "rare", "lines": [{"text": "+4 to Level of all Melee Skills", "side": "suffix"}]}
        s = route_finder.Finder.sanctified(self.finder({3: 20, 4: 100, 5: 700}), start, 2000)
        self.assertAlmostEqual(s["up"], 0.22, delta=0.03)   # above 1.125 times, of 0.78 to 1.22
        self.assertAlmostEqual(s["cost"], 1.6)
        self.assertGreater(s["brings"], 150)
        self.assertIsNone(route_finder.Finder.sanctified(self.finder({}), {"rarity": "rare", "lines": [{"hidden": True, "text": ""}]}))


class Saved(unittest.TestCase):
    def test_a_run_and_a_try_read_back_whole(self):
        run = {"id": "stick--magic@1", "craft": "stick--magic", "at": "2099-01-01T00:00:00Z", "name": "Oak Stick from a magic one", "base": "Oak Stick", "pool": "sticks", "start": "+4 to X", "start_rarity": "magic", "item_level": 82,
               "start_cost": 1.0, "start_most": 6.0, "start_listed": 3, "profit": 5.0, "promised": 4.0, "error": 0.5, "typical": 4.0, "loses": 0.1, "spent": 2.0, "spent_bad": 4.0, "sells_day": 9.0, "buyers_pool": "sticks", "proof": "market", "profit_day": 20.0,
               "priced_at": "2026-01-01T00:00Z", "tries": 400, "places": [{"n": 1, "looks": "a", "role": "go on", "use": "Regal Orb", "marks": None, "cost": 0.1, "met": 1, "worth": 6, "sells": 1}, {"n": 2, "looks": "b", "role": "sell", "use": None, "met": 0.9, "worth": 7, "sells": 7}],
               "omens": [{"n": 1, "omen": "Omen of Dextral Coronation"}], "lines": [{"n": 1, "at_line": 1, "text": "+4 to X", "side": "suffix", "made": "roll", "locked": 0, "good": "+4 to X"}],
               "leads": [{"n": 1, "to_n": 2, "chance": 0.9}, {"n": 1, "to_n": None, "chance": 0.1}], "basis": [{"what": "odds", "basis": "community", "says": "x", "ref": "craft_weight", "seen": None}]}
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import craft; craft.save([json.loads(sys.argv[2])]); r = craft.route('stick--magic'); "
                "print(json.dumps([len(craft.best(state='waiting')), len(craft.best(bank=3, state='any')), r['places'][0]['omens'], r['places'][0]['to'], len(r['basis']), craft.steps(r), craft.headline(r)])); import types; craft.cmd_batch(types.SimpleNamespace(crafts=['stick--magic:3']))")
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", code, str(ROOT / "tools"), json.dumps(run)], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
        self.assertEqual(done.returncode, 0, done.stderr)
        every, small, omens, to, basis, steps, head = json.loads(done.stdout.splitlines()[0])
        self.assertIn("   3 Regal Orb", done.stdout)
        self.assertIn("spends 6.0 div on average, starts included, and makes 12.0", done.stdout)
        self.assertEqual((every, small, omens, to, basis), (1, 0, ["Omen of Dextral Coronation"], [[2, 0.9], [None, 0.1]], 1))
        self.assertIn("Use Regal Orb with Omen of Dextral Coronation", steps[1])
        self.assertIn("unproven", head)

    def test_a_step_that_only_adds_a_worthless_line_before_a_sale_goes_also_when_the_sale_was_found_last(self):
        """The bone after it earned next to nothing and was dropped, and the orb before it then only filled the suffix that the page says to leave empty (2026-12-31)."""
        place = lambda n, use, sells, worth, met: {"n": n, "looks": "a", "role": "go on" if use else "sell", "use": use, "marks": None, "cost": 0.05 if use else 0, "met": met, "worth": worth, "sells": sells}  # noqa: E731
        run = {"id": "stick@1", "craft": "stick", "at": "2099-01-01T00:00:00Z", "name": "Oak Stick", "base": "Oak Stick", "pool": "sticks", "start_rarity": "magic", "start_cost": 1.0, "profit": 19.0, "promised": 19.0, "error": 0.5, "spent": 1.1, "spent_bad": 1.2, "brings": 20.1, "proof": "market", "faults": "a price without proof",
               "places": [place(1, "Regal Orb", 0.1, 20.0, 1), place(2, "Exalted Orb", 2.0, 4.5, 0.02), place(3, "Bone", 4.5, 4.6, 0.02), place(4, None, 20.0, 20.0, 0.98), place(5, None, 4.7, 4.7, 0.02)],
               "leads": [{"n": 1, "to_n": 4, "chance": 0.98}, {"n": 1, "to_n": 2, "chance": 0.02}, {"n": 2, "to_n": 3, "chance": 1.0}, {"n": 3, "to_n": 5, "chance": 1.0}],
               "lines": [{"n": n, "at_line": 1, "text": "+4 to X", "side": "suffix", "made": "roll", "locked": 0, "good": "+4 to X"} for n in range(1, 6)] + [{"n": 4, "at_line": 2, "text": "+9 to Y", "side": "prefix", "made": "roll", "locked": 0, "good": "+9 to Y"}, {"n": 3, "at_line": 2, "text": "+1 to Z", "side": "suffix", "made": "roll", "locked": 0, "good": ""}]}
        code = "import sys, json; sys.path.insert(0, sys.argv[1]); import craft; craft.save([json.loads(sys.argv[2])]); r = craft.route('stick'); print(json.dumps([{p['n']: p['use'] for p in r['places']}, craft.judged(r)]))"
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", code, str(ROOT / "tools"), json.dumps(run)], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
        self.assertEqual(done.returncode, 0, done.stderr)
        places, said = json.loads(done.stdout)
        self.assertEqual(places, {"1": "Regal Orb", "2": None, "4": None})
        self.assertIn("FAULTS: a price without proof\nNOT READ YET", said)   # what was saved against a run is shown with it

    def test_a_craft_for_own_use_is_shown_but_never_offered_for_profit(self):
        run = {"id": "stick@1", "craft": "stick", "at": "2099-01-01T00:00:00Z", "name": "Oak Stick", "base": "Oak Stick", "pool": "sticks", "start_rarity": "normal", "start_cost": 1.0, "profit": 5.0, "promised": 4.0, "error": 0.5, "spent_bad": 4.0, "sells_day": 1.0,
               "profit_day": 5.0, "brings": 7.0, "proof": "market", "finish": 12.0, "finish_error": 0.5, "finish_paid": 15.0, "finish_typical": 9.0, "finish_bad": 27.0, "finish_starts": 4.0,
               "places": [{"n": 1, "looks": "a", "role": "salvage", "use": None, "met": 1, "worth": 1, "sells": 1}]}
        code = "import sys, json; sys.path.insert(0, sys.argv[1]); import craft; craft.save([json.loads(sys.argv[2])]); r = craft.route('stick'); print(json.dumps([len(craft.best()), craft.headline(r), craft.steps(r)]))"
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", code, str(ROOT / "tools"), json.dumps(run)], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
        self.assertEqual(done.returncode, 0, done.stderr)
        offered, head, steps = json.loads(done.stdout)
        self.assertEqual(offered, 0)
        self.assertIn("12.0 div on average until one is finished", head)
        self.assertIn("Start over with a new one", steps[1])

    def test_a_withdrawn_run_is_gone_and_no_older_one_takes_its_place(self):
        run = {"craft": "stick", "base": "Oak Stick", "pool": "sticks", "start_rarity": "magic", "start_cost": 1.0, "start_listed": 3, "profit": 5.0, "promised": 4.0, "error": 0.5, "spent_bad": 4.0, "sells_day": 1.0, "profit_day": 5.0, "brings": 7.0, "proof": "market"}
        code = ("import sys, json, types; sys.path.insert(0, sys.argv[1]); import craft; run = json.loads(sys.argv[2]); craft.to_app = lambda: None; "
                "craft.save([run | {'id': f'stick@{n}', 'at': f'2099-01-0{n}T00:00:00Z'} for n in (1, 2)]); craft.cmd_withdraw(types.SimpleNamespace(run='stick@2', why='wrong rule')); print(len(craft.best()))")
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", code, str(ROOT / "tools"), json.dumps(run)], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip().splitlines()[-1], "0")

    def test_the_id_of_a_craft_never_holds_a_roll(self):
        ids = {craft.craft_id("Oak Stick", {"rarity": "magic", "lines": [{"text": t}, {"text": "+4 to Level of all Melee Skills"}]}) for t in ("12% increased Physical Damage", "15% increased Physical Damage")}
        self.assertEqual(len(ids), 1)
        self.assertIn("p4-to-level", ids.pop())

    def test_an_aim_is_a_craft_of_its_own_with_a_short_name(self):
        start, aim = {"rarity": "magic", "lines": []}, str(route_finder.Aim(["+2 to Level of all Projectile Skills"], ["Adds 12 Fire Damage", "Adds 13 Cold Damage"], 1))
        self.assertNotEqual(craft.craft_id("Oak Stick", start), craft.craft_id("Oak Stick", start, aim))
        self.assertEqual(craft.named("Oak Stick", start, aim), "Oak Stick for +2 projectile skills, from a magic one")
        rare = {"rarity": "rare", "lines": [{"text": "20% increased Attack Speed"}, {"text": "+4 to Level of all Melee Skills"}, {"text": "Adds 3 to 9 Cold Damage"}]}
        self.assertEqual(craft.named("Oak Stick", rare), "Oak Stick, from a rare one with +4 melee skills and 2 more")


class ForTheApp(unittest.TestCase):
    def test_a_price_is_a_whole_number_of_one_currency_and_never_more(self) -> None:
        for div, want in ((12.9, (12, "divine")), (3, (3, "divine")), (2.99, (59, "chaos")), (0.05, (1, "chaos")), (0.01, (1, "exalted"))):
            self.assertEqual(tuple(craft_page.asked(div, 0.05).values()), want)

    def test_a_search_asks_for_the_least_that_counts(self) -> None:
        for text, good, want in (("24% increased Attack Speed", "(20-22)% increased Attack Speed or better", "20% increased Attack Speed"), ("Adds 101 to 181 Fire Damage", "another good line", "Adds 90 to 162 Fire Damage"),
                                 ("+4 to Level of all Melee Skills", "+3 to Level of all Melee Skills or better", "+4 to Level of all Melee Skills")):
            self.assertEqual(craft_page.least({"text": text, "good": good}), want)


class Totals(unittest.TestCase):
    def test_every_line_that_adds_to_a_total_counts_and_no_other(self):
        pool = [{"id": f"L{n}", "src": "roll", "side": "prefix", "family": f, "text": t} for n, (f, t) in enumerate((("Flat", "+(10-20) to maximum Energy Shield"), ("Flat", "+(70-80) to maximum Energy Shield"), ("Part", "(10-20)% increased Energy Shield"),
                ("Fast", "(10-20)% faster start of Energy Shield Recharge"), ("Mix", "(6-13)% increased Energy Shield\n+(8-12) to maximum Mana"), ("Ar", "(10-20)% increased Armour")))]
        found = route_finder.aimed(pool, [], {"effect": {}}, [("Energy Shield", 400)])["classes"]
        self.assertEqual(set(found), {"L0/roll", "L1/roll", "L2/roll", "L4/roll"})
        self.assertNotEqual(found["L0/roll"], found["L1/roll"], "a large roll is told from a small one")
        self.assertRaises(SystemExit, route_finder.aimed, pool, [], {"effect": {}}, [("Evasion", 400)])


class Vaal(unittest.TestCase):
    """A stick worth 10 that is worth 20 with one enchantment, and more with the better form of it."""
    ITEM = {"base": "Oak Stick", "mods": ["+15 to maximum Life", "F:+20 to Dexterity"], "corrupted": False}

    def setUp(self):
        for name, new in (("enchantments", lambda base: [("+1 to Sticks", "+2 to Sticks"), ("Cannot be Blinded", None)]), ("kind_of", lambda base: "weapon"), ("rerolled", lambda item, *_: item | {"mods": []})):
            patch = mock.patch.object(craft_vaal, name, new)
            patch.start()
            self.addCleanup(patch.stop)

    @staticmethod
    def price(item: dict) -> float:
        return (len(item["mods"]) and 10.0) + 10 * ("E:+1 to Sticks" in item["mods"]) + 50 * ("E:+2 to Sticks" in item["mods"])

    def test_every_result_has_its_chance_and_price(self):
        found = craft_vaal.results(self.ITEM, 82, False, self.price)
        self.assertAlmostEqual(sum(r.chance for r in found), 1)
        self.assertEqual({r.line or r.kind: (r.chance, r.price) for r in found}, {craft_vaal.SAME: (0.25, 10), craft_vaal.REROLLED: (0.25, 0), "+1 to Sticks": (0.125, 20), "Cannot be Blinded": (0.125, 10), craft_vaal.SOCKET: (0.25, 10)})
        self.assertNotIn(craft_vaal.SAME, [r.kind for r in craft_vaal.results(self.ITEM, 82, True, self.price)], "the omen always changes something")

    def test_an_orb_of_sacrifice_upgrades_the_enchantment_and_never_takes_a_fractured_line(self):
        seen = []
        self.assertEqual(craft_vaal.sacrificed(self.ITEM, "+1 to Sticks", lambda i: seen.append(i["mods"]) or 60.0), ("+2 to Sticks", 60))
        self.assertEqual(seen, [["F:+20 to Dexterity", "E:+2 to Sticks"]])
        self.assertIsNone(craft_vaal.sacrificed(self.ITEM, "Cannot be Blinded", self.price))

    def test_corrupting_alone_never_makes_an_item_dearer(self):
        worth = craft_vaal.beside(self.ITEM, lambda i: self.price(i) * (3 if i["corrupted"] else 1))
        self.assertEqual([worth(self.ITEM | {"corrupted": True}), worth(self.ITEM | {"corrupted": True, "mods": [*self.ITEM["mods"], "E:+1 to Sticks"]})], [10, 20])


class Unsold(unittest.TestCase):
    def test_what_is_left_when_only_part_of_them_sells(self):
        self.assertEqual(craft.unsold({"profit": 6.0, "brings": 10.0, "profit_day": 12.0}), "If only part of them ever sell: 70% 3.0 a try (6.0 a day), 50% 1.0 a try (2.0 a day), 30% -1.0 a try (-2.0 a day). All of them: 12.0 a day")


class ByHand(unittest.TestCase):
    def test_a_finished_item_that_cannot_exist_is_refused(self):
        for lines, why in (("+40% to Fire Resistance; +35% to Fire Resistance", "two modifiers of one group"), ("+45% to Fire Resistance", "item level 80 is too low"), ("+3 to Level of all Melee Skills", "no affix on this base")):
            with self.subTest(lines), self.assertRaisesRegex(SystemExit, why):
                craft.could_exist("Rawhide Belt", 80, lines)
        craft.could_exist("Rawhide Belt", 80, "+30% to Fire Resistance; +100 to maximum Life")
        craft.could_exist("Rawhide Belt", 80, "+3 to Level of all Melee Skills", unlisted="a made-up reason")

    def test_a_loop_costs_what_its_chance_says(self):
        places = [{"use": "Bone", "cost": 1.0, "to": [(2, 0.1), (1, 0.9)]}, {"use": None, "cost": 0, "to": []}]
        r = craft.played(places, 2.0, [20.0])
        self.assertAlmostEqual(r["spent"], 12.0, delta=0.3)   # the start and ten tries on average
        self.assertAlmostEqual(r["profit"], 8.0, delta=0.3)
        self.assertAlmostEqual(r["worth"][0], 10.0, delta=0.01)
        self.assertAlmostEqual(r["met"][0], 10.0, delta=0.3)


class Followed(unittest.TestCase):
    """craft_follow.py: what is wrong with a page when it is done to the letter."""

    def judged(self, step: dict, end: dict, worth: float = 10.0) -> dict:
        page = {"places": [{"n": 1, "use": "Reveal", "worth": worth}, {"n": 2, "worth": 20.0, "sells": 20.0, "others": ["40 (Test Staff, 700)"]}], "sure": 10.0}
        play = {"spent": 5.0, "end": "sell", "steps": [{"n": 1, "said": "Go on", **step}, end]}
        found, _ = craft_follow.judge(page, {"plays": [play, play], "faults": []}, lambda item: item["worth"], 1.0)
        return {f["kind"].split(",")[0].split(":")[0]: f["lost"] for f in found}

    def test_faults(self):
        item = lambda worth: {"worth": worth, "lines": [{"text": str(worth), "locked": 0}]}  # noqa: E731
        end = {"n": 2, "item": item(20.0), "asks": 20.0, "said": "Finished", "text": "Finished", "power": 0, "like": 2}
        self.assertEqual(self.judged({"item": item(5.0)}, end), {})
        self.assertEqual(self.judged({"item": item(30.0)}, end), {"the page goes on with an item that brings more sold now": 20.0})
        self.assertEqual(self.judged({"item": item(5.0), "offers": [item(4.0), item(30.0)], "to": [2, 2], "took": 0}, end), {"the page's list takes a worse line of a reveal": 26.0})
        self.assertEqual(self.judged({"item": item(5.0)}, {"n": None, "from": 1, "item": item(3.0)}), {"no instruction": 3.0})
        self.assertIn("an item sells for far more than the page says", self.judged({"item": item(5.0)}, end | {"item": item(60.0)}))
        self.assertIn("weaker items ask more than the price the page says", self.judged({"item": item(5.0)}, end | {"power": 750}))
        self.assertEqual(self.judged({"item": item(5.0)}, end | {"power": 750, "text": "Even weaker ones ask 40 div"}), {})


class Joined(unittest.TestCase):
    def test_a_better_roll_goes_the_way_of_the_weaker(self):
        """57 Spirit was to be annulled where 47 was kept."""
        line = lambda text: {"text": text, "side": "prefix", "good": text, "made": "abyss", "locked": 0}  # noqa: E731
        place = lambda n, lines, worth, **more: {"n": n, "lines": lines, "sells": 1, "worth": worth, "role": "", "cost": 0, "omens": [], "met": 0, **more}  # noqa: E731
        r = {"places": [place(1, [], 20, use="Reveal", to=[(2, 0.5), (3, 0.5)]), place(2, [line("+57 to Spirit")], 18, use="Orb of Annulment", to=[(4, 1.0)]), place(3, [line("+47 to Spirit")], 25, use="Exalted Orb", to=[(4, 1.0)]), place(4, [], 26, use=None, to=[])]}
        craft_page.joined(r)
        self.assertEqual(([p["n"] for p in r["places"]], r["places"][0]["to"]), ([1, 3, 4], [[3, 1.0]]))
        self.assertFalse(craft_page.covers({"lines": [line("+57 to Spirit") | {"made": "craft"}]}, {"lines": [line("+47 to Spirit")]}), "a crafted line takes the place the next step needs")

    def test_a_seldom_good_line_goes_on_as_a_worthless_one_does(self):
        """20% more Spell Damage ended a focus at 2.5 div where a worthless line went on to 8.5 (2027-01-01)."""
        line = lambda text, good=True, side="prefix": {"text": text, "side": side, "good": text if good else "", "made": "roll", "locked": 0}  # noqa: E731
        plus, more, dull = line("+1 to Level of all Spell Skills"), line("20% more Spell Damage"), line("+89 to maximum Mana", False)
        f, g = {"lines": [plus, more]}, {"lines": [plus, dull]}
        self.assertEqual((craft_page.covers(f, g), craft_page.covers(f, g, True), craft_page.covers(g, f, True)), (False, True, False))
        self.assertFalse(craft_page.covers({"lines": [plus, line("20% increased Cast Speed", side="suffix")]}, g, True), "it takes the room of a worthless line of its own side")

    def test_a_bone_on_either_side_is_one_reveal(self):
        """The page followed the prefix's way for both, and then added a suffix to three (2027-01-01)."""
        plus = {"text": "+1 to Level of all Spell Skills", "side": "prefix", "good": "x", "made": "roll", "locked": 0}
        place = lambda n, met, worth, **more: {"n": n, "lines": [plus], "met": met, "worth": worth, **more}  # noqa: E731
        r = {"places": [place(1, 1, 8, use="Preserved Rib", to=[[2, 0.5], [3, 0.5]]), place(2, 0.5, 7, use="Reveal", to=[[4, 1.0]], order=[["+9 to maximum Mana", [[0, 7]], True]]),
                        place(3, 0.5, 9, use="Reveal", to=[[5, 0.6], [6, 0.4]], order=[["20% increased Cast Speed", [[0, 9]], False]]), place(4, 0.5, 7), place(5, 0.3, 9), place(6, 0.2, 9)]}
        craft_page.either_side(r)
        bone, one = r["places"][:2]
        self.assertEqual(([p["n"] for p in r["places"]], bone["to"], one["worth"], one["met"]), ([1, 2, 4, 5, 6], [[2, 1.0]], 8, 1.0))
        self.assertEqual(([x[0] for x in one["order"]], dict(one["to"])), (["20% increased Cast Speed", "+9 to maximum Mana"], {4: 0.5, 5: 0.3, 6: 0.2}))

    def test_what_a_finished_item_is_brought_to(self):
        """A focus with Astrid's Creativity in its one socket was told to take an iron rune too, and whetstones (2027-01-01)."""
        with mock.patch.object(craft_page.craft_sim, "bases", lambda: {"f": {"kind": "Focus"}, "s": {"kind": "Staff"}, "b": {"kind": "Bow"}}), mock.patch.object(craft_page.market, "sockets", lambda base: 1):
            r = lambda base, *use, **more: {"base": base, "places": [{"use": u} for u in use] + [more]}  # noqa: E731
            self.assertEqual([craft_page.quality(r(b, es=100, dps=0)) for b in "FSB"], ["Armourer's Scrap", "Arcanist's Etcher", "Blacksmith's Whetstone"])
            self.assertEqual((craft_page.rune(r("F", "Astrid's Creativity", es=100)), craft_page.rune(r("F", "Exalted Orb", es=100)), craft_page.quality(r("F"))), ("", craft_page.route_finder.RUNE, ""))

    def test_one_item_has_one_next_step(self):
        line = lambda text, side="prefix", good="", made="roll": {"text": text, "side": side, "good": good and text, "made": made, "locked": 0}  # noqa: E731
        phys = lambda n: line(f"{n}% increased Physical Damage", good="x")  # noqa: E731
        place = lambda n, lines, sells, **more: {"n": n, "lines": lines, "sells": sells, "worth": sells, "role": "", "cost": 0, "omens": [], "met": 0, **more}  # noqa: E731
        dud, r = line("+50 to Accuracy Rating"), {}
        r["places"] = [place(1, [], 0, use="Exalted Orb", to=[(2, 0.5), (3, 0.5)], worth=17.0), place(2, [phys(70), dud], 12, use=None, to=[]), place(3, [phys(65), dud], 9, use="Sanguine Iron", to=[(4, 1.0)], worth=22.0), place(4, [phys(65), phys(40)], 22, use=None, to=[])]
        craft_page.joined(r)
        self.assertEqual(([p["n"] for p in r["places"]], r["places"][0]["to"]), ([1, 3, 4], [[3, 1.0]]), "the seldom end goes on as its twin does")
        self.assertAlmostEqual(r["places"][0]["worth"], 17, msg="what it all brings stays")
        self.assertEqual(r["places"][1]["met"], 1)

    def test_every_finished_weapon_is_priced_by_its_own_damage(self):
        import copy
        weapon = lambda n, dps, sells: {"n": n, "lines": [{"text": "+4 to Level of all Melee Skills", "side": "suffix", "good": "+4 to Level of all Melee Skills", "made": "roll", "locked": 0}], "dps": dps, "sells": sells, "worth": sells, "met": 1 / 7, "use": None, "to": []}  # noqa: E731
        ends = [weapon(i + 2, d, v) for i, (d, v) in enumerate([(600, 2), (650, 5), (700, 8), (735, 31), (750, 11), (850, 40), (950, 90)])]
        r = {"places": [{"n": 1, "lines": [], "use": "Exalted Orb", "omens": [], "cost": 1, "met": 1, "worth": sum(p["sells"] for p in ends) / 7 - 1, "sells": 0, "to": [(p["n"], 1 / 7) for p in ends]}, *ends]}
        was = copy.deepcopy(r)
        craft_page.one_price(r)
        sells = [p["sells"] for p in r["places"][1:]]
        self.assertEqual(sells, sorted(sells), "more damage is never worth less")
        self.assertLess(sells[3], 25, "735 damage isn't worth three times what 750 is")
        self.assertAlmostEqual(r["places"][0]["worth"], was["places"][0]["worth"], places=3, msg="what it all brings stays")

    def test_a_finished_amulet_still_gets_its_catalysts(self):
        """Left out, the page sold an amulet with +3 at the price of one with +4."""
        line = lambda text, side, made="roll", locked=0, good="": {"text": text, "side": side, "made": made, "locked": locked, "good": good}  # noqa: E731
        fillers, more = [line(f"+{n} to maximum Mana", "prefix") for n in (30, 40, 50)], line("+20% to Maximum Quality", "prefix", "craft", 1, "+20% to Maximum Quality")
        level = line("+3 to Level of all Test Skills", "suffix", good="+3 to Level of all Test Skills")
        r = {"places": [{"n": 1, "use": "Essence of Test", "omens": [], "looks": "", "lines": [*fillers, level]},
                        {"n": 2, "use": None, "role": "sell", "met": 1.0, "sells": 8.0, "looks": "x" + route_finder.polish_words({"times": 7, "use": "Test Catalyst", "quality": 34, "cost": 2.1}), "lines": [*fillers[:2], level, more]}]}
        with mock.patch.object(craft_page.craft_sim, "material_prices", lambda: {"div": {"Test Catalyst": 0.3}}), mock.patch.object(craft_page.market, "gold", lambda: {}):
            craft_page.polishing(r)
        self.assertEqual(r["places"][1]["polish"], {"use": "Test Catalyst", "times": 7, "quality": 34, "cost": 2.1})
        self.assertAlmostEqual(r["places"][1]["sells"], 10.1)
        self.assertEqual(craft_page.title(r), ["+4 to Level of all Test Skills"])
        self.assertEqual(craft_page.quick(r), "suffix", "all prefixes are taken: nothing among the suffixes matters")
        r["places"][0]["lines"] = [*fillers[:2], level]
        self.assertEqual(craft_page.quick(r), "", "with a prefix missing the essence can take the +levels")


    def test_the_widest_openings_are_searched_long_and_without_an_aim(self):
        """With an aim a miss counts as the cheapest thing with its lines: the sweep said no to a staff that pays."""
        import argparse
        import types
        import craft_targets
        ran = []
        run = lambda cmd, **k: ran.append(cmd[3:]) or types.SimpleNamespace(returncode=1, stderr="x")  # noqa: E731
        a = argparse.Namespace(bank=100.0, quick=300, deep=5, openings=2, keep=0, fresh=0, openings_only=True, workers=1)
        with mock.patch.multiple(craft, saved_counts=lambda: ({}, []), priced_bases=lambda: ["A", "B"]), mock.patch.object(craft.subprocess, "run", run), \
             mock.patch.object(craft_targets, "best", lambda *x: [{"base": "B"}, {"base": "B"}, {"base": "A"}]), contextlib.redirect_stdout(io.StringIO()):
            craft.cmd_sweep(a)
        self.assertEqual([c[0] for c in ran], ["B", "A"])
        self.assertTrue(all("--deep" in c and "--want" not in c for c in ran), ran)

    def test_weapons_without_levels_are_looked_at_by_their_damage(self):
        """They were left out, so a weapon that sells by its damage alone could never be found."""
        import datetime as dt
        import types
        import craft_weapon
        now, sent = dt.datetime.now(dt.timezone.utc), []
        sale = lambda text: {"base": "Test Blade", "gone": None, "div": 3.0, "time": now, "mods": "{P1}", "ilvl": 80, "text": text}  # noqa: E731
        run = lambda *a, **k: sent.extend(json.loads(k["input"])["scan"]) or types.SimpleNamespace(stdout="[]")  # noqa: E731
        with mock.patch.multiple(craft_weapon, asked=lambda *a: ([[100, 1.0]], craft_weapon.MANY), counted=lambda *a: ([], ""), beyond_asks=lambda *a: {"low": [], "beside": None}, steps=lambda: [], lords=lambda: [],
                                 own_lines=lambda x, pool: [{"text": x["text"], "side": "prefix", "locked": False}]), \
             mock.patch.object(craft_weapon.listings, "saved", lambda _: [sale("Adds 20 to 30 Fire Damage"), sale("+50 to Accuracy Rating")]), mock.patch.object(craft_weapon.listings, "stats_of", lambda x: {}), \
             mock.patch.multiple(craft_weapon.craft_sim, bases=lambda: {"b": {"name": "Test Blade", "pool": "test", "rate": 1}}, material_prices=lambda: {"div": {"Greater Essence of Haste": 0.1}}, exported=lambda p: p), \
             mock.patch.object(craft_page, "weapon", lambda r: {}), mock.patch.object(craft_weapon.subprocess, "run", run):
            craft_weapon.scan(24, [])
        self.assertEqual([i["lines"][0]["text"] for t in sent for i in t["items"]], ["Adds 20 to 30 Fire Damage"])


if __name__ == "__main__":
    unittest.main()
