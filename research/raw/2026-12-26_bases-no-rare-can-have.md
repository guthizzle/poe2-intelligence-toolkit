---
id: R-0713
title: Bases the client calls released that no rare item can have
summary: Verisium Anvil recipes that need a named unique, and base groups with no rare on the ladder or in saved listings.
source_type: client-files
source_url: "https://github.com/repoe-fork/dat-export (current/poe2/heuristics/csv: Expedition2VerisiumCrafts, Words, BaseItemTypes); https://poe.ninja (base counts, 2026-12-20 and 2026-12-24)"
retrieved: 2026-12-26
game_version: 1.0.1
captured_by: harness thread on bases no rare can have
---

## Capture

- `Expedition2VerisiumCrafts` has one row per recipe of the Verisium Anvil: OriginalBaseType, UniqueName (a row of `Words`), NewBaseType. Word 18 is
  "Void", used where any item is accepted; every other row names one unique, and those also cost a Kalguuran Crest.
- Every Runeforged weapon and every Runemastered base has only rows with a named unique, except Runemastered Grasping Mail ("Void"). Examples:
  Runemastered Felled Greatclub (Hoghunt), Runemastered Dyad Crossbow (Double Vision), Runeforged Zealot Bow (Slivertongue), Runeforged Steelpoint
  Quarterstaff (Nazir's Judgement), Runemastered Stacked Sabatons (Obern's Bastion), Runemastered Guarded Helm (Erian's Cobble), Runemastered Grand
  Manchettes (Sine Aequo).
- Runeforged armour, gloves, boots, helmets, shields and foci have a "Void" row, so any rare on the plain base can be turned into one. Checked by name:
  Runeforged Sirenscale Gloves, Sekhema Sandals, Ancestral Tiara, Tasalian Focus, Tournament Mail, Conjurer Mantle, Blacksteel Gauntlets, Secured Wraps.
- poe.ninja, 24 December, rares by base: 901,266 worn on 999 bases. On rune-made bases with a "Void" row: 26,189. On rune-made bases that need a unique: 0.
- The same count on plain bases, by the client's id. "Cruel" ids (level 45 to 62): 0 rares on 233 bases, among them Disintegrating Maul, Militant Bow and
  Heavy Greathammer. Other plain bases of level 45 to 64: 105,894 rares on 187 of 215 bases. "Unique" ids (Temporal Blade, Heartwood Shortbow, Aberrant
  Sledge): 0 on 31 of 32; the other is Shrine Sceptre with 2,656. Two-Stone Ring 0, against 38,369 Gold Rings. Shrouded Mail, plain or Runeforged, 0.
  Grand Regalia, Grand Cuisses, Grand Manchettes, Grand Visage 0.
- 3,857 saved trade listings: 0 on any of these bases, 24 on rune-made bases with a "Void" row.
- Runeforged Fists of Stone has no recipe but 67 wearers: the Martial Artist passive turns worn gloves into it.

## Capture notes

The recipes are the client's own. That the other groups don't drop is inferred from nobody having one; the 1.0.0 notes don't name them. The ladder holds
few characters under level 65, so a low-level base with no wearers proves little by itself: only whole groups were used.
