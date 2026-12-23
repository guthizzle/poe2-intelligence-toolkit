#!/usr/bin/env python3
"""Tests of share codes, settings changed in a copy, and the lines PoB can't read (share_code.py, build_settings.py), on a made-up build.

  python tools/pob_headless.py setup && python tools/tests/test_build_settings.py
"""
import base64
import contextlib
import io
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build_settings as bs  # noqa: E402
import share_code as sc  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

BUILD = HERE / "made-up-build.xml"
TEXT = BUILD.read_text(encoding="utf-8")
LATE, EARLY = "Endgame (lvl 90)", "Acts 1-2 (lvl 25)"
RING = """<Item id="1">
Rarity: RARE
Made Up
Iron Ring
Item Level: 82
Implicits: 0
+50 to maximum Life
Hums a tune nobody knows
</Item>"""


class Codes(unittest.TestCase):
    def test_there_and_back(self):
        self.assertEqual(sc.decode(sc.encode(TEXT)), TEXT)
        self.assertEqual(sc.decode("\n ".join(sc.encode(TEXT)[i:i + 70] for i in range(0, 9999, 70))), TEXT)

    def test_the_other_alphabet_and_padding(self):
        code = base64.b64encode(zlib.compress(TEXT.encode("utf-8"))).decode()
        self.assertEqual((sc.decode(code), sc.decode(code.rstrip("="))), (TEXT, TEXT))

    def test_bad_codes_say_why(self):
        code = sc.encode(TEXT)
        for bad, why in (("https://pobb.in/abc", "a link"), ("hello", "not a share code"), ("A" * 60, "damaged"), (code[:len(code) // 2], "cut off|damaged"),
                         (sc.encode("x" * (sc.MOST + 1)), "far more than a build")):
            with self.assertRaisesRegex(sc.CodeError, why):
                sc.decode(bad)

    def test_the_command_never_writes_over_a_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "new.xml"
            for argv in ([sc.encode(TEXT), "-o", str(out)],) * 2:
                with mock.patch.object(sys, "argv", ["share_code.py", "read", *argv]), contextlib.redirect_stdout(io.StringIO()):
                    if out.exists():
                        with self.assertRaisesRegex(SystemExit, "there already"):
                            sc.main()
                    else:
                        self.assertEqual(sc.main(), 0)
            self.assertEqual(out.read_text(encoding="utf-8"), TEXT)


class Meaning(unittest.TestCase):
    OPTIONS = [{"var": "a", "label": "# of Tailwind Stacks:", "type": "count"}, {"var": "b", "label": "Is the enemy Shocked?", "type": "check"},
               {"var": "c", "label": "Is the enemy Shocked by you?", "type": "check"},
               {"var": "d", "label": "Boss:", "type": "list", "choices": [{"value": "None", "number": False, "label": "No"}, {"value": "-60", "number": True, "label": "Endgame (-60%)"}]}]

    def test_a_name_must_fit_one_setting(self):
        self.assertEqual([bs.pick(self.OPTIONS, n)["var"] for n in ("a", "tailwind", "is the enemy shocked", "by you")], ["a", "a", "b", "c"])
        for name, why in (("enemy", "fits 2 settings: b .*, c "), ("rage", "no setting called"), ("", "no setting called")):
            with self.assertRaisesRegex(PobError, why):
                bs.pick(self.OPTIONS, name)

    def test_values_are_checked(self):
        a, b, _, d = self.OPTIONS
        self.assertEqual([bs.typed(*x) for x in ((a, "3"), (b, "yes"), (b, "off"), (d, "none"), (d, "endgame -60%"), (d, "-60"))],
                         [{"number": "3"}, {"boolean": "true"}, {"boolean": "false"}, {"string": "None"}, {"number": "-60"}, {"number": "-60"}])
        for option, value, why in ((a, "many", "is a number"), (b, "3", "is on or off"), (d, "Uber", r"can be: None \(No\)")):
            with self.assertRaisesRegex(PobError, why):
                bs.typed(option, value)


class OnPob(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.build, self.out = self.dir / "made up.xml", self.dir / "new.xml"
        self.build.write_text(TEXT, encoding="utf-8")

    def test_a_code_and_its_file_give_the_same_numbers(self):
        code = sc.encode(TEXT)
        (self.dir / "code.txt").write_text(code + "\n", encoding="utf-8")
        with Pob() as pob:
            answers = []
            for build in (self.build, code, self.dir / "code.txt"):
                answers.append((pob.load(build), pob.loadout(LATE), pob.settings()))
            self.assertGreater(answers[0][1]["base"]["dps"], 0)
            self.assertEqual(answers[0], answers[1])
            self.assertEqual(answers[0], answers[2])

    def test_settings_change_in_a_copy_for_one_loadout(self):
        r = bs.changed(self.build, self.out, {"enemyIsBoss": "None", "enemyLightningResist": "75"}, LATE)
        self.assertEqual(self.build.read_text(encoding="utf-8"), TEXT)
        self.assertNotEqual(r["before"]["dps"], r["after"]["dps"])
        with Pob() as pob:
            pob.load(self.out)
            self.assertEqual(pob.loadout(LATE)["base"], r["after"])
            early = pob.loadout(EARLY)["base"]
            pob.load(self.build)
            self.assertEqual(pob.loadout(EARLY)["base"], early)
            self.assertEqual(pob.loadout(LATE)["base"], r["before"])
        again = bs.changed(self.out, self.dir / "third.xml", {"enemyIsBoss": "default", "enemyLightningResist": "default"}, LATE)
        self.assertNotEqual(again["after"]["dps"], again["before"]["dps"])

    def test_nothing_is_written_over_or_left_behind(self):
        with self.assertRaisesRegex(PobError, "there already"):
            bs.changed(self.build, self.build, {"enemyIsBoss": "None"})
        for changes, loadout in (({"no such thing": "1"}, None), ({"enemyLightningResist": "lots"}, None), ({"enemyIsBoss": "None"}, "No such loadout")):
            with self.assertRaises(PobError):
                bs.changed(self.build, self.out, changes, loadout)
            self.assertFalse(self.out.exists())
        self.assertEqual(self.build.read_text(encoding="utf-8"), TEXT)

    def test_lines_pob_cannot_read_are_listed(self):
        text = TEXT.replace('<ItemSet id="1" title="Default"/>', RING + '<ItemSet id="1" title="Default"><Slot name="Ring 1" itemId="1"/></ItemSet>')
        text = text.replace('<Input name="enemyIsBoss" string="None"/>', '<Input name="enemyIsBoss" string="None"/><Input name="customMods" string="10% increased Damage\nSmells of roses"/>', 1)
        self.build.write_text(text, encoding="utf-8")
        bs.changed(self.build, self.out, {"enemyIsBoss": "Boss"})
        self.build = self.out  # a line break in a setting survives a tool's rewrite
        with Pob() as pob:
            pob.load(self.build)
            self.assertEqual([(u["kind"], u["line"]) for u in pob.unread()], [("custom modifier", "Smells of roses"), ("item", "Hums a tune nobody knows")])


if __name__ == "__main__":
    unittest.main()
