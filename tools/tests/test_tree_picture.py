"""Tests the picture of passive trees: names of the build's own class, colours by stage, loose dots left out. Needs no PoB process."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import tree_path as tp  # noqa: E402
import tree_picture as pic  # noqa: E402

BUILD = """<PathOfBuilding2><Build className="{cls}" ascendClassName="None"/><Tree>
<Spec title="Act 1 (lvl 10)" nodes="56910"/><Spec title="Act 2 (lvl 20)" nodes="56910,28510"/><Spec title="Spare" nodes="34061"/></Tree></PathOfBuilding2>"""


@unittest.skipUnless(tp.TREE.exists(), "needs python tools/pob_sync.py")
class Picture(unittest.TestCase):
    def stages(self, cls="Duelist", wanted=None):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "made up.xml"
            f.write_text(BUILD.format(cls=cls), encoding="utf-8")
            return pic.trees(f, wanted)

    def tearDown(self):
        tp.seen_as("")

    def test_a_passive_is_named_as_the_class_sees_it(self):
        for cls, name, other in (("Duelist", "Untouchable", "Battle-hardened"), ("Mercenary", "Battle-hardened", "Untouchable")):
            svg = pic.draw(*pic.staged(self.stages(cls)))[0]
            self.assertIn(f">{name}</text>", svg)
            self.assertNotIn(other, svg)

    def test_every_passive_has_the_colour_of_its_first_stage(self):
        stages = self.stages()
        self.assertEqual([n for n, _ in stages], ["Act 1 (lvl 10)", "Act 2 (lvl 20)"])
        colour, legend = pic.staged(stages)
        self.assertEqual(colour, {56910: pic.COLOURS[0], 28510: pic.COLOURS[1]})
        self.assertEqual([t for _, t in legend], ["Act 1 (lvl 10): 1 new", "Act 2 (lvl 20): 1 new"])

    def test_the_class_start_is_no_point_and_ascendancy_choices_and_jewels_are_named(self):
        start = next(i for i, n in pic.places()[0].items() if isinstance(n, dict) and n.get("classesStart"))
        self.assertEqual(pic.staged([("one", {start, 56910})])[1][0][1], "one: 1 new")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.xml"
            f.write_text("""<P><Build className="Ranger" ascendClassName="Deadeye"/><Items><Item id="1">
Rarity: RARE
Searched
Emerald
</Item><Item id="2">
Rarity: UNIQUE
Against the Darkness
Time-Lost Diamond
</Item></Items><Tree><Spec title="A (lvl 90)" nodes="56910,42416,59913,6230,28475"><Sockets><Socket nodeId="6230" itemId="1"/><Socket nodeId="28475" itemId="2"/><Socket nodeId="31683" itemId="1"/></Sockets>
<Overrides><VariantOverride nodeId="42416" effectId="41875"/></Overrides></Spec></Tree></P>""", encoding="utf-8")
            (_, taken), = pic.trees(f)
            jewels, more = pic.named(f, "A (lvl 90)")
        self.assertEqual(jewels, {6230: "Emerald", 28475: "Against the Darkness"})
        self.assertEqual([t.strip() for _, t in more], ["Ascendancy:", "Projectile Proximity Specialisation: Point Blank", "Called Shots"])
        self.assertIn(">Against the Darkness</text>", pic.draw(pic.staged([("A", taken)])[0], more, "", jewels)[0])

    def test_more_stages_than_colours_still_draw(self):
        self.assertEqual(len(pic.staged([(f"stage {n}", {56910}) for n in range(30)])[1]), 30)

    def test_two_trees_are_compared(self):
        colour, legend = pic.compared({56910, 28510}, {56910, 34061})
        self.assertEqual(colour, {56910: pic.KEPT, 34061: pic.NEW, 28510: pic.GONE})
        self.assertEqual([t for _, t in legend], ["1 kept", "1 new", "1 given back"])

    def test_the_legend_covers_no_passive_and_the_start_is_marked(self):
        nodes, near, at = pic.places()
        start = next(i for i in at if nodes[i].get("classesStart"))
        first = min(near[start])
        svg, _, _ = pic.draw({first: pic.NEW}, [(pic.NEW, f"line {n}") for n in range(12)], "A title")
        band = 24 + 28 * 12 + 34
        self.assertGreater(min(float(y) for y in re.findall(r'<circle cx="[\d.]+" cy="([\d.]+)" r="(?!9")', svg)), band)
        self.assertIn(">START<", svg)

    def test_choices_that_hang_on_nothing_are_not_drawn(self):
        nodes, near, at = pic.places()
        self.assertTrue(all(near[i] for i in at))
        self.assertFalse(any(nodes[i].get("ascendancyName") for i in at))

    def test_an_unknown_loadout_is_named(self):
        with self.assertRaises(SystemExit):
            self.stages(wanted=["Act 9"])


class WeaponSets(unittest.TestCase):
    def test_a_passive_of_one_weapon_set_has_its_number(self):
        a, b = [i for i in pic.places()[2] if not pic.places()[0][i].get("classesStart")][:2]
        svg = pic.draw({a: "#ffffff", b: "#ffffff"}, [], sets={b: 2})[0]
        self.assertIn(">2</text>", svg)
        self.assertIn("weapon set 2 only, 1 points", svg)
        self.assertNotIn("weapon set 1 only", svg)


if __name__ == "__main__":
    unittest.main()
