---
id: endgame/atlas-tree
title: The 1.0 atlas passive tree, league trees and atlas masters
summary: 75 points take the whole core tree, so farms differ in order and options; league trees, conditions, masters, no import.
domain: endgame
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0235, S-0239, S-0240, S-0241, S-0607]
updated: 2026-12-28
reviewed: pending
---

## In short

The 1.0 **core atlas tree** draws 75 nodes that cost a point, in three Fortress sections (White, Yellow, Red),
plus five free unique-map nodes; **75 points** take them all [S-0607]. So two farms' core trees differ only in the
**order** and in the **options** picked. Difficulty was moved into **multi-choice nodes** (pick one option, switch freely): the
juice choices are The Journey Ahead: Effectiveness (+25% monster Effectiveness), Nemesis Rising,
Evolving Throngs and Blood on the Stones [S-0240]. Each league mechanic has its **own tree**
(points from maps near its hub and 3 per pinnacle kill) [S-0235] [S-0241]. On top sit the
**atlas masters** (Doryani, Hilda, Jado), one option per tier, which hold the biggest boss
scalers [S-0240]. Every node with its text, options and links: `python tools/ask.py get_atlas_tree Main` (or Temple, Breach...).

## What to take first

`python tools/atlas_trees.py plan` prints an order, the options, tablets and maps for each farm (temple, Breach, fast Irradiated maps, a Delirium
add-on). The Temple order follows a guide; the Breach and Delirium ones partly; the core orders are our own judgement from the node texts, since nobody has
published a measured one. **The game can't import an atlas tree**: a `.build` file has no field for it [S-0607], so points are taken by hand.

What has to be done before a core node opens [S-0607]: nothing for 28; the Eastern or Western Gateway for 15 (The Journey Ahead, Nemesis Rising and
Evolving Throngs among them); the Burning Monolith for 27; an Enigma Chamber, a Hall or the Fortress boss for the last ones. A small character therefore
fills the 28 open nodes first.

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

Points that take a whole tree: Temple 36, Ritual 36, Abyss 35, Breach 32, Delirium 31, Expedition 24 [S-0607]. What
each does is on the mechanic's page: endgame/delirium, endgame/breach, endgame/ritual,
endgame/abyss, endgame/expedition, endgame/temple [S-0241]. Nodes that make monsters stronger:
Breach Shape the Chains (rares +30% Effectiveness), Ritual Invigorated Sacrifices: Attrition
(+20% tankiness per revive), Abyss Lord of the Pit: Agitation (+10% Effectiveness per pit).
Leave out Delirium's "I know your childhood fears…": it turns 20% of Liquid Emotions into Ancient ones, 0.135 div each on 28 December
against 3.94 div for the dearest Concentrated one [S-0607]. Options picked on the Delirium tree are said to be final (one guide) [S-0607].

## What juicers take

No 1.0 source lists a full streamer tree; this is the best-evidenced read [S-0240]:
every reward node (the tree is small), Effectiveness on The Journey Ahead and Nemesis Rising
(Effectiveness also adds item quantity: 1% per 2%), both rare-tablet nodes, Matriarch's and
Patriarch's Power, Cartography for the city 4th slot, and the league tree of the farmed
mechanic. Masters: Doryani for many-mod maps, Jado for corrupted waystones, Hilda for mixed
tablets. The full-juice boss model takes these (endgame/juiced-map-boss).

## Pitfalls

- "I'm not afraid of you!" (Delirium bosses +50% life) is a leftover row, not a node of the 1.0.1 tree [S-0607].
- About 1,570 pre-1.0 `Atlas*` rows are still in the client; use only the section rows in the
  R-0271 dump [S-0235].
- Guides naming "Reverse Transcription" or "Partial Translation" as the rare-tablet nodes are
  pre-1.0; the 1.0 nodes are Divine Power and Environment of the Exceptional [S-0240].

## Open questions

None open. Whether more than one master can be active is not in client text; the masters are
separate classes in the table, so the model uses one.
