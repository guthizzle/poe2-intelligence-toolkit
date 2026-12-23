"""get_build with Path of Building really running, on the made-up build whose saved numbers are wrong on purpose.

  python tools/tests/run.py pob
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
from harness import core  # noqa: E402
from harness.components import builds  # noqa: E402
import pob_headless  # noqa: E402

BUILD = ROOT / "tools" / "tests" / "made-up-build.xml"


@unittest.skipUnless(pob_headless.LUAJIT.exists(), "Path of Building is not set up on this machine")
class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with pob_headless.Pob() as pob:
            cls.want = {"Acts 1-2 (lvl 25)": pob.load(BUILD)["base"]}
            cls.want["Endgame (lvl 90)"] = pob.loadout("Endgame (lvl 90)")["base"]

    def ask(self, text=None, **args):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "builds" / "Sorceress" / "Made Up" / "made-up.xml"
            file.parent.mkdir(parents=True)
            shutil.copy(BUILD, file)
            if text:
                file.write_text(text, encoding="utf-8")
            before = file.read_bytes()
            with mock.patch.dict(os.environ, POE2_PROJECT_FILES=tmp), mock.patch.object(builds, "local_paths", dict):
                out = core.call(builds.TOOLS[0], {"name": "made up", **args}, log=False)
            self.assertEqual(file.read_bytes(), before, "the build file was changed")
        self.assertEqual(out["status"], "ok", out["error"])
        return out

    def test_each_loadout_gets_its_own_numbers_and_level(self):
        for title, level in (("Acts 1-2 (lvl 25)", 25), ("Endgame (lvl 90)", 90)):
            d = self.ask(loadout=title)["data"]
            self.assertEqual(d["level"], level)
            self.assertAlmostEqual(d["numbers"]["full_dps"], self.want[title]["dps"], 1)
            self.assertAlmostEqual(d["numbers"]["life"], self.want[title]["life"], 1)
            self.assertNotEqual(round(d["numbers"]["full_dps"]), 9999999)
            self.assertEqual(d["numbers"]["full_dps_from"][0]["skill"], "Spark")

    def test_nothing_ticked_is_no_full_dps(self):
        out = self.ask(BUILD.read_text(encoding="utf-8").replace('includeInFullDPS="true"', 'includeInFullDPS="false"'))
        self.assertIsNone(out["data"]["numbers"]["full_dps"])
        self.assertTrue(out["data"]["numbers"]["for_this_loadout"])


if __name__ == "__main__":
    unittest.main()
