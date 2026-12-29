"""get_build on the owner's own build files, which only their PC and the project's cloud threads can read, so GitHub can't run this.

  python tools/tests/run.py local
"""
from __future__ import annotations

import re
import sys
import unittest
from html import escape, unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "tools" / "tests")]
from harness import core  # noqa: E402
from harness.components import builds  # noqa: E402
import build_numbers  # noqa: E402
import charge_budget  # noqa: E402
import pob_headless  # noqa: E402
from own_data import needs  # noqa: E402

TOOL = builds.TOOLS[0]
REAL = builds.project_root()


@needs("own builds")
class RealBuilds(unittest.TestCase):
    """The owner's own files, checked against their raw text read without the component's parser."""
    @classmethod
    def setUpClass(cls):
        cls.files = builds.project_files(REAL)

    def ask(self, name, **args):
        out = core.call(TOOL, {"name": name, "numbers_from": "saved", **args}, log=False)
        self.assertEqual(out["status"], "ok", (name, args, out["error"]))
        return out

    def test_every_file_and_part_opens(self):
        self.assertGreaterEqual(len(self.files), 20)
        for f in self.files:
            for part in ("summary", "skills", "gear", "tree"):
                with self.subTest(file=f.ref, part=part):
                    out = self.ask(f.ref, part=part)
                    self.assertLessEqual(core.size(out), core.HARD_CAP)
                    self.assertFalse(part == "gear" and out["more"], "gear was cut")
                    self.assertIn("pob_not_game", {w["code"] for w in out["warnings"]})

    def test_the_known_gloves_result(self):
        """build_numbers.py slots gives what was measured by hand for one build: its gloves add 75% damage."""
        file = next((f.path for f in self.files if f.path.name == "Frenzy Spiral - dev.xml"), None)
        self.assertIsNotNone(file)
        with pob_headless.Pob() as pob:
            pob.load(file)
            base = pob.loadout("High investment (lvl 96)")["base"]
            gloves = next(r for r in build_numbers.slots(pob, base) if r["slot"] == "Gloves")
        self.assertEqual(build_numbers.adds(base["dps"], gloves["m"]["dps"]), "+75%")

    def test_the_known_charges_of_frenzy_spiral(self):
        """charge_budget.py finds what was worked out by hand: two Engages fill all six Frenzy Charges, and the quiver outruns the life flask."""
        file = next((f.path for f in self.files if f.path.name == "Frenzy Spiral - dev.xml"), None)
        self.assertIsNotNone(file)
        with pob_headless.Pob() as pob:
            pob.load(file)
            info = pob.loadout("High investment + flask charges, Hinekora (lvl 96)")
            b = charge_budget.budget(pob, info, "Engage*2, Spiral Volley", [])
        frenzy, flask = b["charges"]["Frenzy"], next(f for f in b["flasks"] if f["kind"] == "Life")
        self.assertEqual(frenzy["most"], 6)
        self.assertGreater(frenzy["low"]["at_use"]["Spiral Volley"][6], 0.98)
        self.assertEqual({n for n, _ in flask["income"]}, {"Alchemist's Boon", "Refills", "Hale Traveller", "Uhtred's Rite"})
        self.assertAlmostEqual(flask["gain"], (0.75 + 0.33 + 0.25 + 2) * 1.52, places=2)
        self.assertEqual(flask["takes"][0]["each"], 9)

    def test_saved_numbers_match_the_raw_file(self):
        seen = 0
        for f in self.files:
            raw = f.path.read_text(encoding="utf-8")
            spec = int(re.search(r'<Tree[^>]* activeSpec="(\d+)"', raw)[1])
            title = re.search(r'title="([^"]*)"', re.findall(r"<Spec [^>]*>", raw)[spec - 1])
            tag = next((t for t in re.findall(r"<PlayerStat [^>]*>", raw) if 'stat="FullDPS"' in t), None)
            saved = float(re.search(r'value="([^"]*)"', tag)[1]) if tag else 0
            with self.subTest(file=f.ref):
                titled = title and title[1] != "Default" and len(re.findall(r"<Spec ", raw)) > 1
                d = self.ask(f.ref, **({"loadout": unescape(title[1])} if titled else {}))["data"]
                got = (d["numbers"] or {}).get("full_dps")
                if not tag and got:  # a file written by a script holds no numbers: they can only be the gallery page's
                    g, _ = builds.gallery(f)
                    self.assertTrue(g.fresh)
                    saved = g.versions[unescape(title[1]) if title else "Default"]["st"]["dps"]
                if got != (round(saved, 2) or None):  # a script changed the file after PoB saved it, or the page is wrong: PoB decides
                    with pob_headless.Pob() as pob:
                        pob.load(f.path)
                        now = pob.loadout(unescape(title[1]))["base"] if titled else pob.eval()
                    self.assertAlmostEqual(got, now["dps"], places=1, msg=f"the file says {saved}")
                seen += bool(got)
        self.assertGreater(seen, 10)

    def test_other_loadouts_never_get_the_saved_number(self):
        for f in self.files:
            root = builds.parse(f)
            g, _ = builds.gallery(f)
            for x in builds.loadouts(root):
                if not x.active and not (g and g.fresh and x.title in g.versions):
                    with self.subTest(file=f.ref, loadout=x.title):
                        self.assertIsNone(builds.numbers(root, f, x, g)[0])

    def test_gear_matches_the_raw_file(self):
        f = next(f for f in self.files if f.name == "Toad Stormweaver")
        raw = f.path.read_text(encoding="utf-8")
        titles = [unescape(t) for t in re.findall(r'<ItemSet [^>]*title="([^"]*)"', raw) if t.startswith(("Super high", "Midgame"))]
        self.assertGreaterEqual(len(titles), 2)
        for title in titles:
            block = re.search(rf'<ItemSet [^>]*title="{re.escape(escape(title))}".*?</ItemSet>', raw, re.S)[0]
            want = {}
            for slot in re.findall(r"<Slot [^>]*>", block):
                i = re.search(r'itemId="(\d+)"', slot)[1]
                if i != "0":
                    text = re.search(rf'<Item id="{i}"[^>]*>\s*(.*?)</Item>', raw, re.S)[1]
                    want[unescape(re.search(r' name="([^"]*)"', slot)[1])] = unescape(text.splitlines()[1].strip())
            got = {i["slot"]: i["name"] for i in self.ask(f.name, loadout=title, part="gear")["data"]["gear"]}
            self.assertEqual({k: v for k, v in got.items() if not k.startswith("Jewel")}, want)

    @unittest.skipUnless(pob_headless.LUAJIT.exists(), "Path of Building is not set up on this machine")
    def test_live_numbers_of_frenzy_spiral(self):
        """The same figures as asking PoB for each loadout directly, each at its loadout's own level. Typed numbers would go stale with the owner's next edit."""
        file = next(f.path for f in self.files if f.name == "Frenzy Spiral Deadeye")
        for title, level in (("High investment (lvl 96)", 96), ("Acts 5-6 (lvl 62)", 62)):
            with pob_headless.Pob() as pob:
                pob.load(file)
                want = pob.loadout(title)["base"]
            d = self.ask("Frenzy Spiral Deadeye", loadout=title, numbers_from="live")["data"]
            self.assertEqual((d["level"], round(d["numbers"]["full_dps"])), (level, round(want["dps"])))
            self.assertGreater(want["dps"], 100_000)

    def test_names_people_use(self):
        for asked, name in (("lich-mana-stacker", "Mana Stacking Lich"), ("frenzy-spiral-deadeye", "Frenzy Spiral Deadeye"),
                            ("banner bomber", "Banner Bomber Knight"), ("storm bell", "Storm Bell Invoker")):
            self.assertEqual(self.ask(asked)["data"]["name"], name)


if __name__ == "__main__":
    unittest.main()
