#!/usr/bin/env python3
"""Tests for tools/screen_reader.py, without a screen: finding a sign, places on any screen, and the loop that serves the tools.

  python tools/tests/test_screen_reader.py
"""
from __future__ import annotations

import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import screen_reader

SHAPE = bytes((i * i) % 251 for i in range(48 * 9))
SIGN = screen_reader.Sign((500, 140, 192, 280), SHAPE)


def seen(strip: bytes) -> mock.Mock:
    return mock.Mock(grey=mock.Mock(return_value=strip))


class Signs(unittest.TestCase):
    def test_found_at_any_height_and_brightness(self) -> None:
        for at in (0, 15, 61):
            strip = bytearray((7 * i) % 40 for i in range(48 * 70))
            strip[at * 48:(at + 9) * 48] = bytes(20 + v // 2 for v in SHAPE)
            sure, top = SIGN.find(seen(bytes(strip)))
            self.assertGreater(sure, 0.99)
            self.assertEqual(top, 140 + 4 * at)

    def test_nothing_else_is_it(self) -> None:
        for strip in (bytes(48 * 70), bytes(255 if i // 48 % 9 in (3, 4) else 0 for i in range(48 * 70))):
            self.assertLess(SIGN.find(seen(strip))[0], 0.5)


class Places(unittest.TestCase):
    def test_places_are_those_of_a_1080_screen(self) -> None:
        screen, reader = mock.Mock(), mock.Mock()
        screen.pointer.return_value = 1380, 740
        screen.grab.return_value = b"", 1, 1
        reader.words_in.return_value = [["Orb", 200.0, 100.0, 20.0, 180.0]]
        look = screen_reader.Look(screen, (100, 20, 2560, 1440), lambda: reader)
        self.assertEqual(look.pointer(), (960, 540))
        self.assertEqual(look.words((300, 60, 90, 30)), [["Orb", 150.0, 75.0, 15.0, 135.0]])
        screen.grab.assert_called_with((500, 100, 120, 40))


class Loop(unittest.TestCase):
    def test_a_tool_that_fails_does_not_stop_the_others(self) -> None:
        stop, said, looks = threading.Event(), [], []

        class Bad:
            name = "bad"

            def step(self, look):
                raise ValueError("no")

        class Good:
            name = "good"

            def step(self, look):
                looks.append(look)
                if len(looks) == 3:
                    stop.set()
                return 0.0

        with mock.patch.object(screen_reader, "Screen", return_value=mock.Mock(game=mock.Mock(return_value=None))):
            screen_reader.watch([Bad(), Good()], stop, said.append)
        self.assertEqual((looks, said), ([None] * 3, ["bad not read: ValueError: no"]))

    def test_the_background_program_does_nothing_elsewhere(self) -> None:
        with mock.patch.object(sys, "platform", "linux"):
            screen_reader.keep_watching([], threading.Event(), print)


if __name__ == "__main__":
    unittest.main()
