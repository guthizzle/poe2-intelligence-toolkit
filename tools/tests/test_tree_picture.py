"""Tests the picture of passive trees: names of the build's own class, colours by stage, loose dots left out. Needs no PoB process."""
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

    def test_more_stages_than_colours_still_draw(self):
        self.assertEqual(len(pic.staged([(f"stage {n}", {56910}) for n in range(30)])[1]), 30)

    def test_two_trees_are_compared(self):
        colour, legend = pic.compared({56910, 28510}, {56910, 34061})
        self.assertEqual(colour, {56910: pic.KEPT, 34061: pic.NEW, 28510: pic.GONE})
        self.assertEqual([t for _, t in legend], ["1 kept", "1 new", "1 given back"])

    def test_choices_that_hang_on_nothing_are_not_drawn(self):
        nodes, near, at = pic.places()
        self.assertTrue(all(near[i] for i in at))
        self.assertFalse(any(nodes[i].get("ascendancyName") for i in at))

    def test_an_unknown_loadout_is_named(self):
        with self.assertRaises(SystemExit):
            self.stages(wanted=["Act 9"])


if __name__ == "__main__":
    unittest.main()
