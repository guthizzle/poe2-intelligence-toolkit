---
id: R-0728
title: Every source of maximum Endurance, Frenzy and Power Charges in the 1.0 client data
summary: Search of the 1.0 tables for lines that raise a maximum charge count: tree, uniques, corruption, idols, runes.
source_type: client-files
source_url: data/passives-1_0/passives.jsonl; data/uniques/uniques.jsonl; data/item-mods/mods.jsonl; data/item-bases (idols and runes), as read by tools/mechanic.py
retrieved: 2026-12-29
game_version: 1.0.0
captured_by: toolkit repair session
---

## Capture

`python tools/mechanic.py "charges" --does maximum` finds these lines that raise a maximum:

- Passives: Endurance, Fervour and Overflowing Power, "+1 to Maximum" Endurance, Frenzy and Power Charges. Each has an anoint recipe.
- Corrupted implicit "+1", corruption upgrade "+2": Endurance on belts, Frenzy on gloves, Power on helmets.
- Uniques: Darkray Vectors (boots) "+1 to Maximum Frenzy Charges"; Powertread (boots) "+1 to Maximum Power Charges"; Adonia's Ego
  (wand) "+(-1—1) to Maximum Power Charges"; Redflare Conduit (body armour) "+3 to Maximum Power Charges" and "Lose all Power Charges on
  reaching maximum Power Charges".
- Grip of Kulemak (ring), among the modifiers only some copies have: "+1 to Maximum Endurance Charges", "+1 to Maximum Frenzy Charges",
  "+1 to Maximum Power Charges".
- Idols, "Bonded" lines only: Idol of Oak in boots +1 Endurance, Idol of Kraityn in gloves +1 Frenzy, Idol of Alira in helmets +1 Power.
- Rune: Legacy of Adonia's Ego in wands "+1 to Maximum Power Charges".

## Capture notes

A search for the words, so a line worded otherwise would be missed. The table for Grip of Kulemak carries no "Limited to" line.
Which copies of it exist for sale was not looked up.
