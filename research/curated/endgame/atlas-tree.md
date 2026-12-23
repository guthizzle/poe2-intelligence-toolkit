---
id: endgame/atlas-tree
title: The 1.0 atlas passive tree, league trees and atlas masters
summary: 1.0 core atlas tree (75 points), multi-choice difficulty nodes, league trees, atlas masters, juicer picks.
domain: endgame
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0235, S-0239, S-0240, S-0241]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

The 1.0 **core atlas tree** has 178 client nodes in three Fortress sections (White, Yellow, Red)
plus five unique-map nodes; **75 points** fill it, so in practice you take everything you want
[S-0235]. Difficulty was moved into **multi-choice nodes** (pick one option, switch freely): the
juice choices are The Journey Ahead: Effectiveness (+25% monster Effectiveness), Nemesis Rising,
Evolving Throngs and Blood on the Stones [S-0240]. Each league mechanic has its **own tree**
(points from maps near its hub and 3 per pinnacle kill) [S-0235] [S-0241]. On top sit the
**atlas masters** (Doryani, Hilda, Jado), one option per tier, which hold the biggest boss
scalers [S-0240]. Full node dump: R-0271's `.tsv` (grep a name; don't read it whole).

## Core tree: what each part does

| Section | Nodes that matter | Effect (client stat values) |
|---|---|---|
| White (Ancient Gateway) | Eons of Contamination / Escalation / Domination | magic packs +110% and Irradiated tablet drops / rare packs +75%, +10% rarity per tablet type, a rare duplicated / boss tablets drop, boss rarity +20%; each +10% boss waystone chance |
| White | Adaptive Biology, Mutating Monsters | rare monster modifier cap +1 each, 65% chance for more mods |
| White | content pairs (Essence, Rogue Exile, Shrine, Strongbox, Summoning Circle, Azmeri Spirit) | +150-300% chance of the content and a reward bonus; choices pick a sub-type (e.g. Essence Dowsing: Flames) |
| White | Blood on the Stones (choice) | Bosses: Summoning Circle bosses are Powerful / Guardians: 2 extra packs |
| Yellow (Burning Monolith) | The Journey Ahead (choice) | Pack Size +10% / **Effectiveness +25%** / Rarity +15% |
| Yellow | Nemesis Rising (choice) | rares: Effectiveness +25% / +50% mod chance / +75% extra rare / +15% rarity |
| Yellow | Evolving Throngs (choice) | magic: 25% chance of an extra mod / +30% pack size |
| Yellow | The Chosen Path (choice) | +300% chance of one content type |
| Yellow | Environment of the Exceptional | tablets can be rare (+1 mod), exceptional armour/weapons, +15% boss waystone chance |
| Yellow | Overlord's Influence / Domain | maps with Powerful bosses get +1 strongbox, shrine, spirit / essence, circle, exile |
| Yellow | Biome masteries (choice each) | e.g. Grass: Effectiveness +20%, Desert: Effectiveness +10%, Swamp: pack size +8% |
| Red (Origin Tower) | Divine Power | tablets can be rare (+1 mod), 8% chance not to use a tablet charge, extra deadly boss lineage |
| Red | Matriarch's Power / Patriarch's Power | +5% tablet effect per tablet, +15% boss quantity, +12% rarity / +3% map mod effect per tablet, +2% rarity per map mod |
| Red | History of the Precursors (choice) | Cartography: 4th tablet slot in cities, -25% tablet effect there / Citadels: city Powerful bosses improve the citadel / Outskirts |
| Red | History of the Ezomytes / Faridun / Vaal (choices) | that faction's cities also count as a second biome |
| Red | Civil Turmoil / Contentment, Lord of the Runes | city packs and rares; 20% invaded and 20% to add the citadel boss; 5% circle citadel boss |
| Red | Spires of the Precursors, Precursor Influence | towers add 3 ancient modifiers nearby; 50% to add one on completion (none in cities) |
| Red | Heart of Corruption, Cataclysm's Wake, Gift of the Cleansed | corrupted/cleansed content; Powerful-boss areas 20% to be corrupted |

All values from the client node dump [S-0235] [S-0240].

## Atlas masters

One option per tier (1-4) from one master [S-0240]:

- **Doryani**: Evolutionary Pressure (**+2% Effectiveness per explicit map mod**, +1% rarity and
  +3% rare-mod chance per mod), Improved Calibration (+25% final prefix or suffix map-mod
  effect), Disengaged Safeties (all opened maps Irradiated), Volatile Connection (15% extra
  corrupt/cleansed mod), Head of the Snake (pinnacles 1 portal).
- **Hilda**: Mighty Prey (25% map boss Powerful), Soul Eaters, Ancient Inscriptions (+8% tablet
  effect per different tablet), Lethal Adaptation (unique monsters +40% Effectiveness if
  modified), Patient Battue, Claimed Territories.
- **Jado**: Unexpected Missions (corrupted waystones +1 mod), In The Wrong Hands, Partial
  Translations (tablet effect random up to +40%), Ancient Activations.

## League trees

Delirium 37 nodes, Breach 43, Ritual 42, Abyss 47, Expedition 42, Incursion (Temple) 42. What
each does is on the mechanic's page: endgame/delirium, endgame/breach, endgame/ritual,
endgame/abyss, endgame/expedition, endgame/temple [S-0241]. Nodes that make monsters stronger:
Breach Shape the Chains (rares +30% Effectiveness), Ritual Invigorated Sacrifices: Attrition
(+20% tankiness per revive), Abyss Lord of the Pit: Agitation (+10% Effectiveness per pit),
Delirium I'm not afraid of you! (Delirium bosses +50% life).

## What juicers take

No 1.0 source lists a full streamer tree; this is the best-evidenced read [S-0240]:
every reward node (the tree is small), Effectiveness on The Journey Ahead and Nemesis Rising
(Effectiveness also adds item quantity: 1% per 2%), both rare-tablet nodes, Matriarch's and
Patriarch's Power, Cartography for the city 4th slot, and the league tree of the farmed
mechanic. Masters: Doryani for many-mod maps, Jado for corrupted waystones, Hilda for mixed
tablets. The full-juice boss model takes these (endgame/juiced-map-boss).

## Pitfalls

- About 1,570 pre-1.0 `Atlas*` rows are still in the client; use only the section rows in the
  R-0271 dump [S-0235].
- Guides naming "Reverse Transcription" or "Partial Translation" as the rare-tablet nodes are
  pre-1.0; the 1.0 nodes are Divine Power and Environment of the Exceptional [S-0240].

## Open questions

None open. Whether more than one master can be active is not in client text; the masters are
separate classes in the table, so the model uses one.
