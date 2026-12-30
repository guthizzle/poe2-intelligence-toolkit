#!/usr/bin/env python3
"""Tests for tools/browsed.py: one listing once, its price history, no sellers, and sharing between computers. Made-up listings only.

  python tools/tests/test_browsed.py
"""
from __future__ import annotations

import gzip
import io
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import browsed  # noqa: E402
import listings  # noqa: E402
import prices  # noqa: E402
import sold  # noqa: E402

NOW = datetime(2026, 12, 26, 20, 0, tzinfo=timezone.utc)


def seen(n=1, minutes=0, price=(5, "divine"), life=100, **changes) -> dict:
    """A listing as the add-on hands it over, `minutes` after NOW."""
    item = {"name": "Doom Crown", "typeLine": "Ancestral Tiara", "baseType": "Ancestral Tiara", "rarity": "Rare", "ilvl": 81,
            "league": prices.LEAGUE, "corrupted": True, "sockets": [{}, {}],
            "properties": [{"name": "[EnergyShield|Energy Shield]", "values": [["1,300", 1]]}, {"name": "[Quality]", "values": [["+10%", 1]]}],
            "explicitMods": [f"+{life} to maximum [Life|Life]"],
            "extended": {"es": 1500, "mods": {"explicit": [{"tier": "P1"}]}, "hashes": {"explicit": [["explicit.x", [0]]]}}}
    return {"key": f"k{n}-{minutes}", "at": (NOW.timestamp() + 60 * minutes) * 1000, "id": f"{n:0>64}", "gone": False,
            "indexed": "2026-12-26T18:30:12Z", "price": {"amount": price[0], "currency": price[1]} if price else None,
            "item": item | changes.pop("item", {})} | changes


def sale(n=1, time="2026-12-26T15:10:43+00:00", price=(6, "chaos"), league=prices.LEAGUE, **item) -> dict:
    """A sale of the owner's as the add-on hands it over."""
    x = seen(n, item={"league": None, "rarity": None, "frameType": 2, **item})
    return {"key": f"s{n}", "at": x["at"], "sale": {"item_id": x["id"], "time": time, "league": league, "item": x["item"],
                                                     "price": {"amount": price[0], "currency": price[1]}}}


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "prices"
        self.dir.mkdir()

    def saved(self) -> browsed.Saved:
        return browsed.Saved(self.dir, now=lambda: NOW)

    def rows(self) -> list[dict]:
        return [r for p in sorted(self.dir.glob(f"*/{browsed.FILE}")) for r in listings.rows_of(p, listings.COLUMNS)]


class Rows(Case):
    def test_a_rare_is_kept_as_the_item_shows_it(self):
        self.assertEqual(browsed.row(seen()), {
            "state": "listed", "time": "2026-12-26T20:00Z", "search": "browsed", "id": f"{1:0>64}", "price": "5 divine", "listed": "2026-12-26T18:30Z",
            "base": "Ancestral Tiara", "ilvl": "81", "stats": "es=1300 sockets=2 quality=10 corrupted=1", "mods": "+100 to maximum Life {P1}",
            "league": prices.LEAGUE, "source": "browsed"})

    def test_damage_per_second(self):
        r = browsed.row(seen(item={"properties": [{"name": "[Physical] Damage", "values": [["100-300", 1]]}, {"name": "Attacks per Second", "values": [["1.50", 0]]},
                                                  {"name": "[Lightning] Damage", "values": [["1-99", 6]]}]}))
        self.assertEqual(r["stats"], "pdps=300 edps=75 sockets=2 corrupted=1")

    def test_a_unique_or_magic_item_never_passes_for_a_rare_of_its_base(self):
        self.assertEqual(browsed.row(seen(item={"rarity": "Unique", "name": "Headhunter", "baseType": "Heavy Belt"}))["base"], "Headhunter, Heavy Belt")
        self.assertEqual(browsed.row(seen(item={"rarity": "Magic", "name": "", "typeLine": "Pope's Ancestral Tiara"}))["base"], "Pope's Ancestral Tiara")

    def test_flagged_modifiers_get_their_own_mark_and_keep_their_tier(self):
        """The site puts every kind under explicitMods, with flags."""
        mods = [{"description": "+3 to Level of all Attack Skills", "flags": {"crafted": True}, "mods": [{"tier": "S1"}]},
                {"description": "+9 to Strength", "mods": [{"tier": "S8"}]},
                {"description": "+31 to Dexterity", "flags": {"fractured": True}, "mods": [{"tier": "S2"}]},
                {"description": "17% increased Attack Speed", "flags": {"desecrated": True}, "mods": [{"tier": "S4"}]}]
        self.assertEqual(browsed.row(seen(item={"explicitMods": mods, "extended": {}}))["mods"],
                         "F:+31 to Dexterity {S2} | +9 to Strength {S8} | D:17% increased Attack Speed {S4} | C:+3 to Level of all Attack Skills {S1}")

    def test_waystone_totals_and_copies(self):
        r = browsed.row(seen(item={"baseType": "Waystone (Tier 15)", "typeLine": "Waystone (Tier 15)", "corrupted": False, "sockets": [], "duplicated": True,
                                   "properties": [{"name": "[ItemRarity|Item Rarity]", "values": [["+45%", 1]]}, {"name": "Pack Size", "values": [["+12%", 1]]}]}))
        self.assertEqual(r["stats"], "corrupted=0 itemrarity=45 packsize=12 mirrored=1")

    def test_a_sanctified_item_is_marked_once(self):
        self.assertEqual(browsed.row(seen(item={"sanctified": True}))["stats"].split().count("sanctified=1"), 1)

    def test_no_price_and_no_level(self):
        r = browsed.row(seen(price=None, item={"ilvl": None}))
        self.assertEqual((r["price"], r["ilvl"]), ("", "0"))


class Once(Case):
    def test_the_same_listing_again_adds_nothing_also_after_a_restart(self):
        self.assertEqual(self.saved().add([seen(1), seen(2), seen(1, 5)]), {"saved": 2, "unreadable": 0, "seen": 1})
        self.assertEqual(self.saved().add([seen(1, 30), seen(2, 30)]), {"saved": 0, "unreadable": 0, "seen": 2})
        self.assertEqual(len(self.rows()), 2)

    def test_a_new_price_is_history_of_the_same_listing(self):
        s = self.saved()
        s.add([seen()])
        s.add([seen(minutes=10, price=(4, "divine"))])
        s.add([seen(minutes=20, price=(4, "divine"))])
        self.assertEqual([(r["state"], r["price"], r["base"]) for r in self.rows()], [("listed", "5 divine", "Ancestral Tiara"), ("still", "4 divine", "")])

    def test_a_changed_item_is_written_in_full(self):
        s = self.saved()
        s.add([seen(), seen(minutes=10, life=120)])
        self.assertEqual([r["mods"] for r in self.rows()], ["+100 to maximum Life {P1}", "+120 to maximum Life {P1}"])
        self.assertEqual(self.saved().add([seen(minutes=20, life=120)])["saved"], 0)

    def test_still_there_is_noted_once_a_day_and_midnight_starts_a_new_file(self):
        s = self.saved()
        for minutes in (0, 600, 1441, 1500):
            s.add([seen(minutes=minutes)])
        self.assertEqual([(r["state"], r["time"]) for r in self.rows()], [("listed", "2026-12-26T20:00Z"), ("still", "2026-12-27T20:01Z")])
        self.assertEqual(len(list(self.dir.glob("*"))), 2)

    def test_gone_counts_only_for_a_known_listing(self):
        s = self.saved()
        s.add([seen(1), seen(1, 10, gone=True), seen(1, 20, gone=True), seen(2, gone=True)])
        self.assertEqual([r["state"] for r in self.rows()], ["listed", "gone"])
        s.add([seen(1, 30)])
        self.assertEqual([r["state"] for r in self.rows()], ["listed", "gone", "still"])

    def test_one_bad_listing_does_not_lose_the_others(self):
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(self.saved().add([seen(1), {"key": "x", "at": 1}, seen(3, indexed=None), seen(2)]), {"saved": 2, "unreadable": 2, "seen": 0})


    def test_the_whole_item_is_kept_once_beside_the_rows(self):
        self.saved().add([seen()])
        self.saved().add([seen(minutes=5), seen(2, 6)])
        with gzip.open(self.dir.parent / "browsed" / "whole" / "2026-12-26.jsonl.gz", "rt", encoding="utf-8") as fh:
            self.assertEqual([json.loads(line)["id"][-1] for line in fh], ["1", "2"])


class Used(Case):
    def test_marks_that_came_later_do_not_break_the_price_history(self):
        old = seen()
        new = seen(minutes=10, price=(4, "divine"), item={"explicitMods": [{"description": "+100 to maximum Life", "flags": {"crafted": True}, "mods": [{"tier": "P1"}]}]})
        self.saved().add([old, new])
        with mock.patch.object(prices, "PRICES", self.dir), mock.patch.object(listings, "saved_rows", self.rows):
            self.assertEqual([o["item"] for o in listings.history()[0]["looks"]], [0, 0])

    def test_pricing_reads_them_and_sees_one_listing_with_its_history(self):
        self.saved().add([seen(), seen(minutes=10, price=(4, "divine"))])
        with mock.patch.object(prices, "PRICES", self.dir), mock.patch.object(listings, "saved_rows", self.rows):
            found = listings.history()
            self.assertEqual([(i["base"], [o["div"] for o in i["looks"]]) for i in found], [("Ancestral Tiara", [5.0, 4.0])])
            self.assertEqual(listings.movements(found), [])


class OwnSales(Case):
    def add(self, *looks) -> dict:
        return browsed.Sales(self.dir).add(looks)

    def rares(self) -> list[dict]:
        with mock.patch.object(prices, "PRICES", self.dir):
            return sold.saved()

    def test_each_sale_once_also_after_a_restart_and_in_another_time_zone(self):
        self.assertEqual(self.add(sale(), sale()), {"sales": 1, "unreadable": 0})
        self.assertEqual(self.add(sale(time="2026-12-26T16:10:43+01:00"))["sales"], 0)
        self.assertEqual(self.add(sale(2))["sales"], 1)

    def test_an_item_bought_back_and_sold_again_is_two_sales(self):
        self.add(sale(), sale(time="2026-12-26T19:00:00Z", price=(9, "chaos")))
        self.assertEqual([r["price"] for r in self.rares()], ["6 chaos", "9 chaos"])

    def test_a_sale_a_visit_read_too_counts_once(self):
        self.add(sale())
        visit = {"time": "2026-12-26T15:10:43+00:00", "item_id": f"{1:0>64}", "price": {"amount": 6, "currency": "chaos"},
                 "item": {"name": "Doom Crown", "baseType": "Ancestral Tiara", "rarity": "rare", "explicitMods": ["+100 to maximum Life"]}}
        (self.dir.parent / "sales" / "sold.jsonl").write_text(json.dumps(sold.from_history({"result": [visit]})[0] | {"asked": "8 chaos"}) + "\n", encoding="utf-8")
        [r] = self.rares()
        self.assertEqual((r["price"], r["asked"], r["mods"], r["stats"]), ("6 chaos", "8 chaos", ["+100 to maximum Life {P1}"], {"es": 1300.0, "quality": 10.0}))

    def test_every_kind_of_item_is_kept_and_only_this_league_s_rares_price_rares(self):
        self.add(sale(), sale(2, rarity="Unique", name="Headhunter", baseType="Heavy Belt"), sale(3, league="Standard"), sale(4, price=(1, "SELLER NAME")))
        self.assertEqual([(x["item"]["name"], x["item"]["rarity"]) for x in browsed.Sales(self.dir).rows()],
                         [("Doom Crown", "rare"), ("Headhunter", "unique"), ("Doom Crown", "rare")])
        self.assertEqual([r["id"][-1] for r in self.rares()], ["1"])


class Shared(Case):
    def git(self, *args, at):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=at, check=True, capture_output=True)

    def test_from_one_computer_to_another(self):
        origin, first, other = self.dir / "origin.git", self.dir / "pc" / "shared", self.dir / "cloud" / "data"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
        for clone in (first, other):
            clone.parent.mkdir(parents=True)
            self.git("clone", "-q", str(origin), str(clone), at=self.dir)
            if clone is first:
                (clone / "trade" / "searches").mkdir(parents=True)
                (clone / "trade" / "searches" / "x.tsv").write_text("x", encoding="utf-8")
                self.git("add", "-A", at=clone)
                self.git("commit", "-qm", "x", at=clone)
                self.git("push", "-q", "origin", "HEAD:main", at=clone)
        here, there = self.dir / "here" / "prices", self.dir / "there" / "prices"
        s = browsed.Saved(here, now=lambda: NOW)
        for n in (1, 2):
            s.add([seen(n, n)])
            self.assertEqual(browsed.share(first, here), "")
            self.assertIn("1 files", browsed.collect(there, self.dir / "cloud"))
            self.assertEqual(browsed.collect(there, self.dir / "cloud"), "")
        for root in (self.dir / "cloud" / "toolkit", self.dir / "cloud" / "owner" / "toolkit"):  # beside the clone, and one folder deeper
            with mock.patch.object(browsed.paths, "ROOT", root):
                self.assertEqual([x.name for x in browsed.clones_near()], ["data"])
        browsed.Sales(here).add([sale()])
        self.assertEqual(browsed.share(first, here), "")
        self.assertIn("1 files", browsed.collect(there, self.dir / "cloud"))
        self.assertEqual(browsed.Sales(there).rows(), browsed.Sales(here).rows())
        name = Path("2026-12-26") / browsed.FILE
        self.assertEqual((there / name).read_bytes(), (here / name).read_bytes())
        self.assertEqual(browsed.share(first, here), "")
        self.assertIn("can't be reached", browsed.share(self.dir / "pc", here))


class Background(Case):
    def test_shares_again_only_after_a_change_or_a_failure(self) -> None:
        rounds, asked = [], []
        states, answers = iter([1, 1, 2, 2, 2]), iter(["", "no answer", ""])

        class Stop:
            def wait(self, _) -> bool:
                rounds.append(1)
                return len(rounds) == 5

        with mock.patch.object(browsed, "state", lambda: next(states)), mock.patch.object(browsed.map_times, "read_new"), \
             mock.patch.object(browsed, "alone", browsed.contextlib.nullcontext), mock.patch.object(sys, "stderr", io.StringIO()) as said, \
             mock.patch.object(browsed, "share", lambda clone: asked.append(clone) or next(answers)):
            browsed.sharing(self.dir, Stop())
        self.assertEqual(len(asked), 3)
        self.assertEqual(said.getvalue().count("not shared yet"), 1)

    def test_starts_again_once_a_changed_tool_stands_still(self) -> None:
        looks = iter([{"a": 1}, {"a": 1}, {"a": 2}, {"a": 3}, {"a": 3}])      # as loaded, unchanged, an update under way, finished
        rounds = []

        class Stop:
            done = False

            def wait(self, _) -> bool:
                rounds.append(1)
                return self.done

            def set(self) -> None:
                self.done = True

        with mock.patch.object(browsed, "tools_now", lambda: next(looks)):
            browsed.stop_when_changed(Stop())
        self.assertEqual(len(rounds), 5)
        self.assertIn(str(Path(browsed.__file__).resolve()), browsed.tools_now())

    def test_firefox_leaves_the_screen_to_the_one_from_sign_in_only_when_that_runs(self) -> None:
        free, reading = iter([True, False]), mock.Mock()
        with mock.patch.object(browsed, "stop_when_changed"), mock.patch.object(browsed.sys, "platform", "win32"), mock.patch.object(browsed.time, "sleep") as waited, \
             mock.patch.object(browsed.screen_reader, "only_one", lambda what: browsed.contextlib.nullcontext(next(free))):
            browsed.make_way(reading)
        waited.assert_called_once()
        reading.set.assert_called_once()

    def test_starts_itself_again_without_a_window(self) -> None:
        with mock.patch.object(browsed.subprocess, "Popen") as start:
            browsed.cmd_background(mock.Mock(here=False))
        self.assertEqual(start.call_args.args[0][2:], ["background", "--here"])
        self.assertEqual(start.call_args.kwargs["env"]["POE2_VERSION_CHECK"], "0")


if __name__ == "__main__":
    unittest.main()
