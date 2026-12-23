---
id: endgame/atlas-and-waystones
title: The Atlas, maps and waystones (1.0)
summary: 1.0 maps: waystone tiers and area levels, completing/failing maps, revives per mod count, sustain, tablets.
domain: endgame
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0045, S-0236, S-0240, S-0560]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

After the campaign, the endgame is the **Atlas**: a world map of map nodes. Put a
**waystone** in the map device to open a node next to ones you have done. The waystone's
**tier sets the area level** (tier 1 = 65 up to tier 16 = 80). **Kill the Map Boss to complete
the map.** Die too often and the map fails. Higher tiers come mainly from the last Powerful Map
Boss in a map; waystone modifiers make maps harder, more rewarding, and better at dropping
waystones, but cost revivals. **Tablets** add league mechanics to maps. [S-0045]

The structure on top (towers, fortress, atlas points): endgame/towers-and-fortress.
Pinnacle bosses: endgame/pinnacle-bosses.

## Waystone tiers

| Tier | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Area level | 65 | 66 | 67 | 68 | 69 | 70 | 71 | 72 | 73 | 74 | 75 | 76 | 77 | 78 | 79 | 80 |

Tier 16 comes only from corrupting a tier 15 (crafting/corruption). 1.0 waystone tooltips show
the monster level. By the table, atlas options that say "Applies to Level 75+ Areas" need tier 11 or higher.
All maps carry the **-60% resistance penalty** (the client table's row for area level 65+). [S-0045]

## Running a map

- **Complete**: defeat the Map Boss. Some maps are **Landmarks**: re-enterable, no waystone.
- **Revivals**: deaths are limited, and waystone modifiers lower the number; the waystone
  tooltip shows "Revives Available". If you die in a boss fight the map owner can restart the
  fight in a new instance. In a party everyone gets that number. [S-0045] [S-0236]

| Waystone modifiers | 0 | 1 | 2 | 3 | 4 | 5 | 6+ |
|---|---|---|---|---|---|---|---|
| Revives | 5 | 5 (inferred) | 4 | 3 (inferred) | 2 | 1 | 0 (one life) |

  0, 2, 4 and 6+ are from two community guides (one 1.0, one 0.5.5); 5 = 1 from a third; 1 and 3
  fill the same pattern (`likely`). One guide says 6 at 0 mods. Doryani's Stitch the Flesh adds 1
  revive (cap 6). The count is not in client data. [S-0236]
- **Failed** map: can be tried again, but without extra content, essences, shrines,
  strongboxes or corruption, and tablets can't be used on it. 1.0 made Jade Isles, Sacred
  Reservoir, Derelict Mansion, Sealed Vault and the Patriarch and Matriarch Halls failable.
- **Unique maps** have fixed rules and can't gain extra content (Castaway turns all drops into
  gold; Untainted Paradise gives XP but no items; Vaults of Kamasa adds rarity; Silent Cave is
  essences; Fractured Lake mirrors rares). [S-0045]

## Waystone sustain

- Only the **final Powerful Map Boss** in a map can drop a waystone of a **higher** tier.
  Powerful Map Bosses "frequently" do.
- The **final Rare** monster killed can drop a waystone of the **same** tier.
- Both chances fall as tiers rise and rise with more waystone modifiers.
  Cartographer's Strongboxes drop waystones. [S-0045]
- Each waystone modifier prints "N% more Waystones found in Area": 25 for the hardest (monster
  speed, lower max player resistances), 20, 15 or 10 for milder ones: [waystone-modifiers](waystone-modifiers.md) [S-0560].
  Base drop percentages are not in client data and no source publishes them. [S-0236]
- Forgemaster's Bench: 3 waystones of a tier make 1 of the next (crafting/desecration-and-forgemarks).

## Tablets

Used in the map device to add a mechanic to maps: **Breach, Expedition, Delirium, Ritual, Abyss,
Temple** (Vaal Beacons), **Irradiated** (+1 monster level) and **Overseer** (empowers the Map
Boss). Normal tablets have 10 uses. Precursor Towers give tablets. [S-0045]
Rarity, mods, currency, slots (1/3/6 waystone mods + a city slot) and how a juiced map reaches
~14-19 map mods: endgame/tablets-and-juice. Each mechanic has its own page (endgame/delirium,
breach, ritual, abyss, expedition, temple).

## Corruption on the Atlas

Corrupted areas make slain monsters coalesce into stronger monsters. A **Corrupted Nexus** has a
Corrupted Boss; clearing it cleanses the corrupted maps around it (early-access wiki: needs a
waystone with 4+ modifiers). [S-0045]

## Conquerors of Wraeclast (1.0 league)

Endgame **Missions** on the Atlas take a waystone; **commanders** take troops and waystones and
clear maps for you in real time; factions fight over 100+ castles. [S-0045]

## Pitfalls

- Early-access text says to "defeat all rares" to complete a map; the 1.0 client says defeat
  the boss.
- Every waystone modifier with its reward: [waystone-modifiers](waystone-modifiers.md); Vaal
  corruption to 5+5 mods: endgame/tablets-and-juice.

## Open questions

None open.

- In-game check (revives): roll a waystone to 1, then 3 modifiers (Augmentation, Exalted) and
  read "Revives Available" on the tooltip; 5 and 3 confirm the table.
- In-game check (base drop chance): run 50+ maps of one tier with 0-modifier waystones and count
  waystones from the final Rare and the final Powerful Map Boss; repeat with 4-modifier
  waystones. Report counts per map, not a percentage guess.
