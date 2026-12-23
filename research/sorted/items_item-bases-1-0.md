---
id: S-0558
title: What an item base decides in 1.0
summary: Base stats, implicits, slots of the client's 1.0 bases; highest plain armour bases; unfinished and rune-made bases.
domain: items
from: [R-0601, R-0599, R-0038, R-0090]
game_version: 1.0.0c
status: curated
---

## Claims

- The client has 1,952 equippable or craftable bases and 318 socketables (1.0.0.5.3). 797 of the bases are rune-made
  (Runeforged, Runemastered, one Runefather's) and share a plain base's class and mod pool (1.0.0c) [R-0601].
- 26 bases carry "[DNT]" in their name (8 flails, 8 one-hand axes, 8 two-hand axes, a staff, a targe). They are marked
  released in the export, but the name is a developer's "do not translate" placeholder (1.0.0c) [R-0601]. That they do
  not drop is an inference (likely).
- Dusk, Gloam, Penumbra and Tenebrous rings and amulets trade prefixes for suffixes, one or two at a time (1.0.0c) [R-0601].
- Many body armours from level 54 carry an implicit; the ones with the highest defences have
  none (Abyssal Cuirass 570 armour against Warlord Cuirass 496 with an implicit) (1.0.0c) [R-0601].
- The export's defence numbers are fixed per base; no base has a range (1.0.0c) [R-0601].

## Conflicts

- Infernal Crossbow: the export says 29-164 physical, listed items about 18-106 physical plus 10-57 fire. See S-0540.

## Gaps

- None in the client data. Drop weights per base are not in it, and no source publishes them.
