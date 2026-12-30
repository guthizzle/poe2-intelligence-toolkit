#!/usr/bin/env python3
"""Gloves under Way of the Stonefist: the page's rows, and a pair of gloves changed over with its rolls.

    python tools/tests/test_stonefist.py
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stonefist as sf  # noqa: E402

V = '<span class="mod-value">%s</span>'
P = '<span class="badge text-bg-secondary">Prefix</span>'
S = '<span class="badge text-bg-secondary">Suffix</span>'
PAGE = ('<table><tr><td>not this</td><td>one</td></tr></table><h5 class="card-header">Modifiers /3 </h5><table><tr><th>Cultivated</th><th>Conversion</th></tr>'
        f'<tr><td>+{V % "(20—29)"} to maximum Life {P}</td><td>{V % 6}% less damage {P}</td></tr>'
        f'<tr><td>{V % "(5—9)"}% increased Armour<br>+{V % "(8—12)"} to maximum Life {P} <a href="x">Lesser Essence</a></td><td>{V % 5}% Recouped {P}</td></tr>'
        f'<tr><td>+{V % "(31—33)"} to Strength {S}</td><td>{V % "(20—24)"}% increased Area<br/>+{V % "(1.5—2)"}% to Crit {S}</td></tr></table>')


class Stonefist(unittest.TestCase):
    known = sf.read(PAGE)

    def test_the_page(self):
        self.assertEqual(self.known, [
            sf.Change("+(20-29) to maximum Life", "6% less damage", "prefix", ""),
            sf.Change("(5-9)% increased Armour\n+(8-12) to maximum Life", "5% Recouped", "prefix", "Lesser Essence"),
            sf.Change("+(31-33) to Strength", "(20-24)% increased Area\n+(1.5-2)% to Crit", "suffix", "")])
        self.assertEqual(sf.read("<html>a page of another shape</html>"), [])

    def test_gloves_change_over(self):
        got = sf.change(["+25 to maximum Life", "7% increased Armour", "+10 to maximum Life", "+32 to Strength", "+40 to Strength", "Odd line"], self.known)
        self.assertEqual(got, [(["7% increased Armour", "+10 to maximum Life"], "5% Recouped"), (["+25 to maximum Life"], "6% less damage"),
                               (["+32 to Strength"], "22% increased Area\n+1.75% to Crit"), (["+40 to Strength"], None), (["Odd line"], None)])

    def test_runes_stay_and_the_old_base_goes(self):
        item = {"name": "Made Up", "raw": "Rarity: RARE\nMade Up\nStocky Mitts\nQuality: 20\nSockets: S\nRune: Iron Rune\nImplicits: 2\n{rune}+5 to Mana\nOld implicit\n+25 to maximum Life",
                "lines": [{"kind": "rune", "text": "+5 to Mana"}, {"kind": "implicit", "text": "Old implicit"}, {"kind": "explicit", "text": "+25 to maximum Life"}]}
        with mock.patch.object(sf.db, "rows", return_value=[{"name": sf.BASE, "implicits": [{"text": ""}, {"text": "Has +3"}]}]):
            raw = sf.transformed(item, self.known)[0].splitlines()
        self.assertEqual(raw, ["Rarity: RARE", "Made Up", sf.BASE, "Quality: 20", "Sockets: S", "Rune: Iron Rune", "Implicits: 2", "{rune}+5 to Mana", "Has +3", "6% less damage"])


if __name__ == "__main__":
    unittest.main()
