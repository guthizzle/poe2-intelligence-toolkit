#!/usr/bin/env python3
"""Tests for tools/boss_reader.py and tools/boss_kills.py: the number and the bar read, a real fight added up, fights told apart, the gap with PoB.

  python tools/tests/test_boss_kills.py
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import boss_kills  # noqa: E402
import boss_reader  # noqa: E402

# Count Geonor, then the wolf he turns into, in a tier 13 map (level 77) of patch 1.0, as boss_reader.py read a public video: second, life, number.
FIGHT = (
    "1.45 0.978 -, 1.96 0.973 170, 2.48 0.978 595, 2.99 0.978 646, 3.51 0.964 34312, 4.02 0.967 82121, 4.54 0.967 130413, 5.05 0.962 163153, 5.57 "
    "0.934 199411, 6.08 0.934 230276, 6.59 0.918 262626, 7.11 0.896 327201, 7.62 0.882 408984, 8.14 0.874 472869, 8.65 0.849 538127, 9.17 0.849 "
    "573450, 9.68 0.838 585675, 10.2 0.838 609193, 10.71 0.835 614629, 11.23 0.835 619725, 11.74 0.832 625162, 12.25 0.832 630598, 12.77 0.830 "
    "634769, 13.28 0.827 638112, 13.8 0.819 661381, 14.31 0.805 725496, 14.83 0.799 750534, 15.34 0.783 811287, 15.86 0.769 848058, 16.37 0.742 "
    "902831, 16.88 0.734 996218, 17.4 0.717 1057071, 17.91 0.687 1122497, 18.43 0.687 1164687, 18.94 0.657 1231529, 19.46 0.654 1281024, 19.97 "
    "0.640 1324495, 20.49 0.632 1363976, 21 0.632 1367531, 21.52 0.629 1372058, 22.03 0.629 1374928, 22.54 0.582 1491674, 23.06 0.571 1539222, "
    "23.57 0.552 1563387, 24.09 0.541 1684144, 24.6 0.497 1813830, 25.12 0.495 1867919, 25.63 0.495 1870137, 26.15 0.489 1878609, 26.66 0.489 "
    "1887685, 27.17 0.486 1899219, 27.69 0.486 1902265, 28.2 0.489 1902265, 28.72 0.486 1902265, 29.23 0.486 -, 29.75 0.486 -, 30.26 0.486 -, "
    "30.78 0.486 -, 31.29 - -, 31.81 - -, 32.32 - -, 32.83 - -, 33.35 - -, 33.86 - -, 34.38 0.984 -, 34.89 0.984 -, 35.41 0.981 -, 35.92 0.984 -, "
    "36.44 0.978 -, 36.95 0.978 -, 37.46 0.978 -, 37.98 0.992 -, 38.49 0.986 -, 39.01 0.986 -, 39.52 0.986 -, 40.04 0.986 -, 40.55 0.986 -, 41.07 "
    "0.986 102, 41.58 0.986 984, 42.1 0.984 32081, 42.61 0.973 123378, 43.12 0.956 220322, 43.64 0.953 283108, 44.15 0.951 301759, 44.67 0.951 "
    "303210, 45.18 0.948 106400, 45.7 0.951 -, 46.21 0.951 112781, 46.73 0.951 - "
).rstrip().split(", ")
LEVEL_77 = 1_852_226              # Count Geonor's life there by the game's tables; as a Powerful boss he has twice that


def looks() -> list[tuple[float, float | None, int | None]]:
    return [(float(t), None if life == "-" else float(life), None if n == "-" else int(n)) for t, life, n in (x.split() for x in FIGHT)]


def number(text: str, glow: float = 230, behind: int = 12) -> bytes:
    """A picture of a damage total, set the way the game does: a gap between thousands, the last digit at the right edge."""
    wide, high = boss_reader.NUMBER[2:]
    rows, x = [[behind] * wide for _ in range(high)], wide
    for i, d in enumerate(reversed(text)):
        x -= len(boss_reader.SHAPES[d]) + (3 if i and i % 3 == 0 else 0)
        for dx, col in enumerate(boss_reader.SHAPES[d]):
            for y, v in enumerate(col):
                rows[y][x + dx] = round(behind + v * (glow - behind))
    return bytes(v for r in rows for v in r)


def bar(life: float, shield: float = 0, lost: float = 0) -> bytes:
    wide, out = boss_reader.BAR[2], b""
    for x in range(wide):
        red, blue = x < life * wide, x < shield * wide
        out += bytes((90, 60, 98, 0) if red and blue else (40, 34, 125, 0) if red else (67, 41, 17, 0) if blue else (6, 2, 45, 0) if x < (life + lost) * wide else (1, 1, 2, 0))
    return out


class Look:
    def __init__(self, life: float | None, n: int | None = None, boss: str = "Count Geonor", shield: float = 0) -> None:
        self.life, self.n, self.boss, self.shield = life, n, boss, shield

    def picture(self, place, size=None):
        return (bytes((90, 120, 110, 0)) * boss_reader.BAR[2] if self.life is None else bar(self.life, self.shield)), boss_reader.BAR[2], 1

    def grey(self, place, size):
        return bytes(size[0] * size[1]) if self.n is None else number(str(self.n))

    def words(self, place):
        return [[w, 0, 0, 0, 0] for w in self.boss.split()]


def watch(steps) -> list[dict]:
    rows: list[dict] = []
    w = boss_reader.Watcher(place=lambda: {"area": "Map", "area_level": "77", "character": ""}, save=lambda kind, row: rows.append(row))
    with mock.patch.object(boss_reader.map_times, "game_version", return_value="1.0.1"):
        for t, look in steps:
            w.step(look, now=1_798_000_000 + t)
        for s in range(40):
            w.step(None, now=1_798_000_000 + t + 1 + s)
    return rows


class Reading(unittest.TestCase):
    def test_numbers(self):
        for n in ("7", "59", "407", "1101", "45680", "303210", "1902265", "3846678", "12345678"):
            self.assertEqual(boss_reader.total(number(n)), int(n))

    def test_no_number(self):
        self.assertIsNone(boss_reader.total(bytes([12]) * (121 * 14)))
        self.assertIsNone(boss_reader.total(number("1902265", glow=50)))

    def test_bar(self):
        life, shield = boss_reader.life(bar(0.6, 0.2, lost=0.05))
        self.assertAlmostEqual(life, 0.6, 2)
        self.assertAlmostEqual(shield, 0.2, 2)
        self.assertAlmostEqual(boss_reader.life(bar(0.3, 0.8))[1], 0.8, 2)

    def test_no_bar(self):
        self.assertIsNone(boss_reader.life(bytes((90, 120, 110, 0)) * 727))


class Adding(unittest.TestCase):
    def test_a_real_fight(self):
        got = boss_reader.sums([(t, life, 0, n) for t, life, n in looks() if t < 32 and life is not None])
        self.assertEqual(got["damage"], 1_902_265)
        self.assertAlmostEqual(got["boss_life"] / (2 * LEVEL_77), 1, delta=0.03)
        self.assertGreater(got["dps_best"], got["dps_hitting"])
        self.assertGreater(got["dps_hitting"], got["dps"])

    def test_number_starts_again(self):
        self.assertEqual(boss_reader.damage([(0, 1, 0, 100), (1, 0.9, 0, 5000), (2, 0.9, 0, 5000), (3, 0.89, 0, 300), (4, 0.8, 0, 2000)])[-1][1], 7000)

    def test_misread_numbers(self):
        self.assertEqual(boss_reader.damage([(0, 1, 0, 283_108), (1, 1, 0, 303_210), (1.5, 1, 0, 106_400), (2, 1, 0, 112_781)])[-1][1], 303_210)
        self.assertEqual(boss_reader.damage([(0, 1, 0, 419_653), (1, 1, 0, 3_774_210), (2, 1, 0, 407), (3, 1, 0, 407)])[-1][1], 420_060)

    def test_the_same_misreading_twice_is_no_damage(self):
        looks = [(s, 1 - 0.03 * s, 0, 700 * s) for s in range(1, 8)] + [(8, 0.76, 0, 8_131_649), (8.3, 0.76, 0, 8_131_649)] + [(11 + s, 0.75 - 0.03 * s, 0, 700 * s) for s in range(1, 8)]
        self.assertAlmostEqual(boss_reader.damage(looks)[-1][1], 9800, delta=800)

    def test_one_huge_hit_is_damage(self):
        self.assertEqual(boss_reader.damage([(0, 1, 0, 100), (1, 0.99, 0, 1100), (2, 0.98, 0, 2100), (3, 0.3, 0, 70_000)])[-1][1], 70_000)

    def test_shield_time_is_left_out(self):
        got = boss_reader.sums([(s, 1 - 0.05 * max(0, s - 5), 0.5 if s < 5 else 0, 10 + max(0, s - 5) * 100_000) for s in range(16)])
        self.assertEqual(got["shielded"], 5)
        self.assertAlmostEqual(got["dps_hitting"], 100_000, delta=2000)

    def test_too_little(self):
        self.assertIsNone(boss_reader.sums([(0, 1, 0, None), (1, 1, 0, None)]))


class Watching(unittest.TestCase):
    def test_two_bosses_two_rows(self):
        rows = watch([(t, Look(life, n, "Count Geonor" if t < 32 else "Geonor, the Putrid Wolf")) for t, life, n in looks()])
        self.assertEqual([r["boss"] for r in rows], ["Count Geonor", "Geonor, the Putrid Wolf"])
        self.assertEqual((rows[0]["damage"], rows[0]["area_level"], rows[0]["game_version"]), (1_902_265, "77", "1.0.1"))

    def test_boss_that_hides_is_one_fight(self):
        rows = watch([(0, Look(1, 1000)), (1, Look(0.9, 100_000)), (2, Look(0.8, 200_000)), *((3 + s, Look(None)) for s in range(8)),
                      (12, Look(0.8, 500)), (13, Look(0.7, 100_000)), (14, Look(0.6, 200_000))])
        self.assertEqual([r["damage"] for r in rows], [400_000])

    def test_a_name_misread_a_little_is_the_same_boss(self):
        rows = watch([(0, Look(1, 1000, "Xyclucian, the Chimera")), (1, Look(0.9, 100_000)), (2, Look(0.8, 200_000)), *((3 + s, Look(None)) for s in range(8)),
                      (12, Look(0.8, 500, '"Xyclucian, the Chimera')), (13, Look(0.7, 100_000)), (14, Look(0.6, 200_000))])
        self.assertEqual([r["damage"] for r in rows], [400_000])

    def test_scenery_is_no_fight(self):
        self.assertEqual(watch([(s, Look(None)) for s in range(20)]), [])

    def test_log_says_where(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "Client.txt"
            log.write_text('2026/12/29 05:00:00 1 abc [DEBUG Client 7] Generating level 79 area "MapSpring" with seed 5\n', encoding="utf-8")
            self.assertEqual(boss_reader.where(log), {"area": "MapSpring", "area_level": "79", "character": ""})


    def test_a_name_that_fades_in_is_read_later(self):
        rows = watch([(s, Look(1 - s / 10, 10_000 * (s + 1), "" if s < 2 else "Krutog")) for s in range(7)])
        self.assertEqual([r["boss"] for r in rows], ["Krutog"])


class Known(unittest.TestCase):
    ROWS = [{"name": "Geonor, the Putrid Wolf", "life": "100", "energy_shield": "20", "resistances": ""}, {"name": "The Prisoner", "life": "100", "energy_shield": "0", "resistances": ""}]

    def test_shield_is_no_life_and_a_half_read_name_needs_the_life(self):
        import monsters
        with mock.patch.object(monsters, "tables", return_value=(self.ROWS, [], {10: 100})):
            self.assertEqual(boss_kills.known("Geonor, the Putrid Wolf", 10, 2320)["life"], 2320)
            self.assertEqual(boss_kills.known("GEONOR, THE PCjiQib'W0LF", 10, 2300)["name"], "Geonor, the Putrid Wolf")
            self.assertIsNone(boss_kills.known("GEONOR, THE PCjiQib'W0LF", 10, 900))


class Gap(unittest.TestCase):
    def rows(self, *shares):
        return [{"fight": f"BF-{i}", "skill": "Worldcutter", "game_version": "1.0.1", "real_dps": str(s * 1000), "pob_dps": "1000"} for i, s in enumerate(shares)]

    def test_used_only_when_enough_agree(self):
        self.assertIsNone(boss_kills.gaps(self.rows(0.5, 0.5, 0.5, 0.5))[0]["use"])
        self.assertAlmostEqual(boss_kills.gaps(self.rows(0.5, 0.55, 0.5, 0.45, 0.5))[0]["use"], 0.5)
        self.assertIsNone(boss_kills.gaps(self.rows(0.1, 0.9, 0.5, 1.4, 0.3))[0]["use"])

    def test_compared_again_counts_once(self):
        twice = self.rows(0.5) + self.rows(0.6)
        self.assertEqual((boss_kills.gaps(twice)[0]["fights"], boss_kills.gaps(twice)[0]["share"]), (1, 0.6))

    def test_only_a_whole_reading_of_the_played_character_counts(self):
        fight = {"id": "BF-1", "boss": "Krutog", "area_level": "48", "dps_hitting": "9000", "boss_life": "1", "game_version": "1.0.1"}
        for times, as_played, counted in ((1.0, True, 1), (2.05, True, 1), (0.74, True, 0), (1.5, True, 0), (1.0, False, 0)):
            boss = {"name": "Krutog", "life": 100, "times": times, "resist": {"cold": 0}}
            a = mock.Mock(fight="BF-1", build=Path("x.xml"), loadout=None, skill=None, as_played=as_played)
            with mock.patch.object(boss_kills.records, "monthly", return_value=[fight]), mock.patch.object(boss_kills.records, "add") as add, \
                 mock.patch.object(boss_kills, "known", return_value=boss), mock.patch.object(boss_kills, "predicted", return_value=(10000, "Slam")), \
                 contextlib.redirect_stdout(io.StringIO()):
                boss_kills.cmd_compare(a)
            self.assertEqual(add.call_count, counted, (times, as_played))

    def test_a_new_copy_of_a_character_is_held_against_its_own_fights_near_it_once(self):
        fight = {"id": "BF-1", "at": "2026-05-20T12:00:00Z", "character": "Slam", "hitting": "9", "boss": "Krutog", "area_level": "48", "dps_hitting": "9000", "boss_life": "1", "game_version": "1.0.1"}
        others = [{**fight, "id": "BF-2", "character": "Else"}, {**fight, "id": "BF-3", "at": "2026-05-20T06:00:00Z"}, {**fight, "id": "BF-4", "hitting": "2"}, {**fight, "id": "BF-5"}]
        saved = {"boss-fights": [fight, *others], "boss-predictions": [{"fight": "BF-5"}]}
        with mock.patch.object(boss_kills.records, "monthly", side_effect=saved.get), mock.patch.object(boss_kills.records, "add") as add, \
             mock.patch.object(boss_kills, "known"), mock.patch.object(boss_kills, "trusted", return_value=True), mock.patch.object(boss_kills, "predicted", return_value=(10000, "Slam")):
            (said,) = boss_kills.as_played("slam", Path("slam.xml"), datetime(2026, 5, 20, 13, tzinfo=timezone.utc))
        self.assertEqual((add.call_args.args[1]["fight"], add.call_args.args[1]["pob_dps"]), ("BF-1", 10000))
        self.assertIn("90%", said)


if __name__ == "__main__":
    unittest.main()
