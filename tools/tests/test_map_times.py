#!/usr/bin/env python3
"""Tests for tools/map_times.py: maps timed from a made-up game log, trips out, side areas, deaths, other players, and reading on.

  python tools/tests/test_map_times.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import browsed  # noqa: E402
import map_times  # noqa: E402

DAY = datetime(2026, 12, 20, 18, 0)
LATER = DAY + timedelta(days=9)


def line(seconds: float, text: str) -> str:
    return f"{DAY + timedelta(seconds=seconds):%Y/%m/%d %H:%M:%S} 123 2caa061b [INFO Client 1] {text}\r\n"


def enter(seconds: float, code: str, name: str, seed: int = 1, level: int = 79) -> str:
    return (line(seconds, f'Generating level {level} area "{code}" with seed {seed}') + line(seconds, "[SCENE] Set Source [(null)]")
            + line(seconds, f"[SCENE] Set Source [{name}]") + line(seconds, "[SCENE] Set Source [Atlas]"))


def login(seconds: float) -> str:
    return line(seconds, "Connected to ams.login.pathofexile2.com in 16ms.")


def levels(seconds: float, name: str, cls: str = "Titan", first: int = 80, n: int = 5) -> str:
    return "".join(line(seconds, f": {name} ({cls}) is now level {first + i}") for i in range(n))


def home(seconds: float) -> str:
    return enter(seconds, "HideoutTwisted", "Twisted Hideout")


EVENING = (
    line(0, "[HTTP2] User agent: PoE poe2_production/tags/1.0.1 Windows x64") + login(1) + home(10) + levels(20, "Mapper")
    + enter(100, "MapPort", "Port", 7) + home(160) + line(170, "#Stranger: : Mapper has been slain.") + enter(200, "MapPort", "Port", 7)
    + enter(230, "Abyss_Depths1", "Abyssal Depths", 8) + line(240, ": Mapper has been slain.") + enter(250, "MapPort", "Port", 7)
    + line(255, ": Friend has joined the area.") + levels(256, "Friend", n=9) + line(257, ": Friend has been slain.") + home(300)
    + enter(400, "MapForge", "Forge", 9) + line(420, ': AFK mode is now ON. Autoreply "away"') + line(520, ": AFK mode is now OFF.")
    + login(560)                                                            # another character
    + home(570) + levels(580, "Alt", "Witch", 60) + enter(600, "MapPort", "Port", 11) + line(650, ": Alt (Witch) is now level 65")
    + enter(700, "G1_1", "The Riverbank", 3) + enter(720, "Abyss_Depths1", "Abyssal Depths", 4) + home(740)
    + "2026/12/21 09:00:00 ***** LOG FILE OPENING *****\r\n")


class MapTimes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.log = self.dir / "Client.txt"
        patch = mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir / "private"), "TZ": "UTC"})
        patch.start()
        self.addCleanup(patch.stop)
        if hasattr(time, "tzset"):
            time.tzset()

    def read(self, text: str, now: datetime = LATER) -> list[dict]:
        self.log.write_bytes(text.encode())
        map_times.read(self.log, now)
        return map_times.saved()

    def test_an_evening(self):
        port, forge, alt = self.read(EVENING)
        self.assertEqual({k: port[k] for k in ("area", "kind", "level", "character", "class", "character_level", "seconds", "away", "visits", "deaths", "side_areas", "game_version")},
                         {"area": "Port", "kind": "map", "level": "79", "character": "Mapper", "class": "Titan", "character_level": "84", "seconds": "160", "away": "40",
                          "visits": "2", "deaths": "1", "side_areas": "Abyssal Depths", "game_version": "1.0.1"})
        self.assertEqual((forge["area"], forge["seconds"], forge["character"]), ("Forge", "60", "Mapper"))      # 100 of 160 seconds were AFK
        self.assertEqual((alt["character"], alt["class"], alt["character_level"], alt["seconds"]), ("Alt", "Witch", "65", "100"))
        self.assertNotIn("Friend", "".join(p.read_text(encoding="utf-8") for p in map_times.folder().glob("*")))

    def test_a_map_waits_until_it_is_over(self):
        text = login(0) + levels(1, "Mapper") + enter(100, "MapPort", "Port", 7) + home(200)
        self.assertEqual(self.read(text, DAY + timedelta(seconds=300)), [])
        self.assertEqual(len(self.read(text, DAY + timedelta(hours=2))), 1)                  # the same log, an hour later
        still = text + enter(9000, "MapForge", "Forge", 9)
        self.assertEqual(len(self.read(still, DAY + timedelta(hours=9))), 1)                 # still inside

    def test_reading_on_gives_what_reading_at_once_gives(self):
        night = "".join(login(t) + home(t + 5) + enter(t + 10, "MapForge", "Forge", t) + home(t + 90) + levels(t + 95, "Mapper", first=t // 20000 + 84, n=1) for t in range(90000, 200000, 20000))
        full = EVENING + night
        at_once = self.read(full)
        for p in map_times.folder().glob("*"):
            p.unlink()
        for part in range(100, len(full), 700):
            when = full[:part].rfind("\r\n2026/")
            now = datetime.strptime(full[when + 2:when + 21], "%Y/%m/%d %H:%M:%S") if when > 0 else DAY
            self.read(full[:part], now)
        self.assertEqual(self.read(full), at_once)
        self.assertEqual(len(at_once), 9)

    def test_a_new_log_keeps_the_old_maps(self):
        self.read(EVENING)
        self.assertEqual(len(self.read(login(90000) + enter(90010, "MapForge", "Forge", 5) + home(90050))), 4)

    def test_shared_with_another_computer(self):
        origin, first, other = self.dir / "origin.git", self.dir / "pc", self.dir / "cloud" / "data"
        git = lambda *a, at=self.dir: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], cwd=at, check=True, capture_output=True)
        git("init", "-q", "--bare", "-b", "main", str(origin))
        git("clone", "-q", str(origin), str(first))
        (first / "trade" / "searches").mkdir(parents=True)
        (first / "trade" / "searches" / "x.tsv").write_text("x", encoding="utf-8")
        git("add", "-A", at=first)
        git("commit", "-qm", "x", at=first)
        git("push", "-q", "origin", "HEAD:main", at=first)
        other.parent.mkdir()
        git("clone", "-q", str(origin), str(other))
        there = self.dir / "there" / "prices"
        for text in (EVENING, EVENING + login(90000) + enter(90010, "MapForge", "Forge", 5) + home(90050)):
            rows = self.read(text)
            self.assertEqual(browsed.share(first, self.dir / "private" / "prices"), "")
            self.assertIn("1 files", browsed.collect(there, self.dir / "cloud"))
            self.assertEqual(browsed.collect(there, self.dir / "cloud"), "")
            self.assertEqual(map_times.saved(self.dir / "there" / "maps"), rows)


if __name__ == "__main__":
    unittest.main()
