---
id: items/item-bases
title: Item bases: what the base decides and which to pick
summary: What a base fixes, which bases a rare can have, the top base per armour type and slot, useful implicits, traps.
domain: items
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0558, S-0018, S-0230, S-0540, S-0601]
updated: 2026-12-26
reviewed: pending
---

## In short

The base fixes five things no currency changes: its own damage or defences, its implicit, the level and attributes it asks
for, its augment sockets, and which modifiers it can roll (its **mod pool**). Pick by defence or weapon type first, then
choose between the highest numbers and a useful implicit. The highest armour bases have no implicit [S-0558].

One base: `python tools/ask.py`, or its line in `data/item-bases/names.md`. What it can roll: `python tools/mods.py "<base>"`.

## How it works

- **Mod pool.** The base's tags decide it. Two bases of one pool roll exactly the same modifiers, so within a pool only the
  numbers and the implicit differ [S-0018]. Armour pools split by attribute: a Dexterity glove can't roll what only an
  Intelligence glove can.
- **Local modifiers multiply the base.** "Increased Physical Damage" on a weapon and "increased Armour" on armour scale the
  base's own number, so a low base stays low however well it rolls.
- **Level.** Higher bases drop later and ask for more: [level-requirements](level-requirements.md).
- **Rune-made bases.** Runeforged and Runemastered versions come from the Verisium Anvil and share the plain base's
  class; many add Runic Ward or a second implicit [S-0558]. The list per class: `data/item-bases/by-class/`.
- **A rare can only have some of them.** Runeforged armour, helmets, gloves, boots, shields and foci: yes, from any rare on the plain
  base. Runeforged weapons and Runemastered bases: no, each is made from one named unique (Runemastered Felled Greatclub only from
  Hoghunt); Runemastered Grasping Mail is the one exception [S-0601].

## Numbers

Highest plain base per armour type, defences before quality and modifiers (level it asks for) [S-0558]:

| Type | Body armour | Helmet | Gloves | Boots |
|---|---|---|---|---|
| Armour | Abyssal Cuirass 570 (73) | Imperial Greathelm 374 (80) | Massive Mitts 187 (80) | Tasalian Greaves 280 (80) |
| Evasion | Slipstrike Vest 519 (70) | Freebooter Cap 340 (80) | Polished Bracers 170 (80) | Drakeskin Boots 255 (80) |
| Energy shield | Vile Robe 171 (65) | Ancestral Tiara 109 (80) | Sirenscale Gloves 54 (80) | Sekhema Sandals 83 (80) |
| Armour, evasion | Death Mail 313, 285 (75) | Gladiatorial Helm 206, 187 (80) | Blacksteel Gauntlets 103, 94 (80) | Blacksteel Sabatons 154, 140 (80) |
| Armour, energy shield | Zenith Vestments 313, 87 (73) | Cryptic Crown 206, 57 (80) | Adherent Cuffs 98, 27 (80) | Warlock Leggings 134, 37 (75) |
| Evasion, energy shield | Assassin Garb 285, 87 (73) | Grinning Mask 187, 57 (80) | Secured Wraps 94, 29 (80) | Daggerfoot Shoes 140, 43 (80) |

Implicits that change a build [S-0558]:

| Want | Base |
|---|---|
| Item rarity | Gold Ring 6-15%, Gold Amulet 12-20% |
| Spirit | Solar Amulet +10-15, Conjurer Mantle +20-30, Temple Spear +20 |
| Resistance | Prismatic Ring 7-10% all, Amethyst Ring 7-13% chaos, Biostatic Ring +1% to all maximums |
| Life or mana | Vitalic Ring 4-6% life, Mnemonic Ring 4-6% mana, Bloodstone Amulet +30-40 life |
| Attack or cast speed | Primed Quiver 7-10% attack, Pearl Ring 7-10% cast, Invoking Belt 8-12% cast |
| Movement on a body armour | Falconer's Jacket and Corsair Coat 5%; Exquisite Vest ignores armour movement penalties |
| Elemental hits with armour | Warlord Cuirass: 15-25% of armour applies |
| An extra modifier of one kind | Dusk, Penumbra (prefixes); Gloam, Tenebrous (suffixes), each paid for with the other kind |
| Another slot's modifiers | Grasping Mail rolls ring modifiers and takes catalysts |

Cheaper to wear, same numbers: War Wraps (65) for Secured Wraps, Faithful Leggings (65) for Warlock Leggings. Dastard Armour (65)
is nearly Death Mail: 303 armour, 276 evasion and +60-80 life (D-item-bases).

What people wear and pay for: [rare-mods-by-slot](rare-mods-by-slot.md) (Vile Robe, Ancestral Tiara, Gold Ring lead).

## Pitfalls

- Names starting "[DNT]" (axes, flails) are in the client but look unfinished: don't plan on one [S-0558] (likely).
- Bases named after one unique never drop on their own: [unique-sources](unique-sources.md).
- The client and Path of Building still offer bases nobody has a rare on: the old Cruel-difficulty ones (Disintegrating Maul, Militant
  Bow), Two-Stone Ring, Shrouded Mail and the Grand pieces [S-0601] (likely). `python tools/obtainable.py` refuses them.
- Infernal Crossbow's row in the data is wrong; listed copies have less physical and some fire [S-0540].
- Three bases differ between the 1.0.0 notes and the client, among them Gemini Crossbow's reload. Trust the client [S-0230].

## Open questions

- None open. How often each base drops isn't in the client and nobody publishes it.
