#!/usr/bin/env python3
"""Tests that the tables of data/pob-facts/ hold what Path of Building's files say, on made-up pieces written as it writes them.
Run: python tools/tests/test_pob_facts.py"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pob_facts  # noqa: E402

GEMS = '''return {
\t["Metadata/Items/Gems/One"] = {
\t\tname = "Zap",
\t\tgameId = "Metadata/Items/Gem/OldZap",
\t\tgrantedEffectId = "ZapPlayer",
\t\tadditionalGrantedEffectId1 = "ZapEcho",
\t\tTier = 7,
\t\tgemFamily = "Zap",
\t},
\t["Metadata/Items/Gems/Two"] = {
\t\tname = "Louder",
\t\tgameId = "Metadata/Items/Gem/Louder",
\t\tsupport = true,
\t\tgrantedEffectId = "SupportLouder",
\t},
\t["Metadata/Items/Gems/One"] = {
\t\tname = "Zap",
\t\tgameId = "Metadata/Items/Gem/Zap",
\t\tgrantedEffectId = "ZapPlayer",
\t\tTier = 9,
\t},
}
'''
SKILLS = '''
skills["ZapPlayer"] = {
\tname = "Zap",
\tskillTypes = { [SkillType.Attack] = true, },
\tlevels = {
\t\t[1] = { baseMultiplier = 0.5, levelRequirement = 1, },
\t\t[2] = { baseMultiplier = 0.75, levelRequirement = 6, },
\t},
\tstatSets = {
\t\t[1] = {
\t\t\tconstantStats = {
\t\t\t\t{ "movement_speed_+%_final_while_performing_action", -70 },
\t\t\t},
\t\t},
\t\t[2] = {
\t\t},
\t}
}
'''


class Facts(unittest.TestCase):
    def test_a_gem_written_twice_keeps_every_id_it_had(self):
        zap, louder = pob_facts.gems(GEMS)
        self.assertEqual((zap["tier"], zap["game_ids"], zap["skills"]), (9, ["Metadata/Items/Gem/OldZap", "Metadata/Items/Gem/Zap"], ["ZapPlayer"]))
        self.assertTrue(louder["support"])

    def test_a_gem_that_cannot_be_read_stops_the_build(self):
        with self.assertRaises(SystemExit):
            pob_facts.gems(GEMS.replace('\t},\n\t["Metadata/Items/Gems/Two"]', '\t}\n\t["Metadata/Items/Gems/Two"]'))

    def test_a_skills_levels_forms_and_slowness(self):
        r, = pob_facts.skills(SKILLS, "act")
        self.assertEqual((r["name"], r["attack"], r["forms"], r["slows"]), ("Zap", True, 2, -70))
        self.assertEqual(r["levels"], [{"level": 1, "needs": 1, "damage": 0.5}, {"level": 2, "needs": 6, "damage": 0.75}])

    def test_a_crossbows_bolts_take_their_level_from_the_other_gems(self):
        def gem(name, needs):
            return {"name": name, "kind": "act", "levels": [{"level": n, "needs": needs(n)} for n in range(1, 21)]}
        every = [gem("Zap", lambda n: n * 4), gem("Mudball", lambda n: n * 4), gem("Ice Bolts", lambda n: 0)]
        pob_facts.usual_levels.cache_clear()
        self.addCleanup(pob_facts.usual_levels.cache_clear)
        with mock.patch.object(pob_facts, "rows", lambda kind: every):
            self.assertEqual(pob_facts.skill("Ice Bolts")["levels"][4]["needs"], 20)
            self.assertEqual(pob_facts.skill("Zap"), every[0])

    def test_jewel_sockets_and_limits_of_uniques(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "jewel.lua").write_text("return {\n[[\nLone Gem\nRuby\nLimited to: 1\n]],[[\nOld War\nDiamond\nLimited to: 1 Historic\n]],[[\nPlain\nRuby\n]],[[\nShell\nGarb\nSockets: J J\n]],\n}", encoding="utf-8")
            (Path(d) / "Made.lua").write_text('\tlocal made = {\n\t\t"By Code",\n\t\t"Diamond",\n\t\t"Limited to: 3",\n\t}\n', encoding="utf-8")
            got = {r["name"]: (r["jewels"], r["most"], r["most_of"]) for r in pob_facts.jewel_uniques(Path(d))}
        self.assertEqual(got, {"By Code": (0, 3, None), "Lone Gem": (0, 1, None), "Old War": (0, 1, "Historic"), "Shell": (2, None, None)})

    def test_a_weapon_and_a_flask(self):
        text = '''
itemBases["Hot Club"] = {
\tname = "Hot Club",
\tsocketLimit = 3,
\tweapon = { PhysicalMin = 5, PhysicalMax = 9, FireMin = 1, FireMax = 2, AttackRateBase = 1.2, },
}
itemBases["Big Mana Flask"] = {
\tname = "Big Mana Flask",
\tflask = { mana = 100, duration = 3, chargesUsed = 10, chargesMax = 75, },
}
itemBases["Plain Hat"] = {
\tname = "Plain Hat",
}
'''
        club, flask = pob_facts.bases(text)
        self.assertEqual((club["sockets"], club["attacks_per_second"], [(h["type"], h["low"], h["high"]) for h in club["hits"]]), (3, 1.2, [("Physical", 5, 9), ("Fire", 1, 2)]))
        self.assertEqual(flask["flask"], {"gives": "mana", "amount": 100, "seconds": 3, "charges_used": 10, "charges": 75})

    def test_the_tree_comes_back_from_its_rows_as_it_was(self):
        places, parts = pob_facts.tree('return { nodes = { [7] = { name = "A", connections = { [1] = { id = 8, orbit = 0 } } } }, groups = { [3] = { x = 1.5 } }, size = 4 }')
        kept = json.loads(json.dumps({"tree": places, "tree-parts": parts}))      # as a file and the database keep them
        with mock.patch.object(pob_facts, "rows", kept.get):
            got = pob_facts.tree_file()
        self.assertEqual(got["nodes"][7]["name"], "A")
        self.assertEqual((got["groups"], got["size"]), ({3: {"x": 1.5}}, 4))

    def test_a_copy_without_path_of_building_has_no_rows(self):
        with mock.patch.object(pob_facts, "ready", lambda: False):
            self.assertEqual(pob_facts.rows.__wrapped__("tree"), [])


if __name__ == "__main__":
    unittest.main()
