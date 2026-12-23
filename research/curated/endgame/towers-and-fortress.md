---
id: endgame/towers-and-fortress
title: Precursor Towers, the Fortress and atlas points (1.0)
summary: Precursor Towers, Fortress sections and bosses, which maps give atlas points, the 1.0 atlas tree node list.
domain: endgame
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0045, S-0235]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

**Precursor Towers** are special maps scattered over the Atlas. Beat the boss, activate the
Precursor Beacon, and the tower reveals a big area and gives a **tablet**. Finishing the first
tower raises the **Fortress** (an overhaul from before 1.0), a fixed region whose maps, opened
section by section through **Gateway** maps, give **atlas passive points**. In 1.0 the core
atlas tree needs **75 points**, and they come only from Fortress maps with icons and quest
objectives, far more than needed, so most of those maps are optional. [S-0045] [S-0235]

## Towers and ancient modifiers

- Tower maps: area level 65 base map, bosses **Precursor Displacer** and **Precursor
  Extractor**, one version per biome; most biome versions need the Ancient Gateway first.
- Endgame quest "Precursor Towers" rewards an **Irradiated Tablet**; unique Irradiated tablets
  work only on tower maps.
- **Ancient Modifiers** add bonus effects to maps in the Fortress and elsewhere, never in
  cities. Atlas options extend them (Spires of the Precursors: towers add 3 ancient modifiers to
  3 nearby maps; Precursor Influence). [S-0045]

## The Fortress

| Part | What it is |
|---|---|
| Ancient Gateway, then Western and Eastern Gateway | open the first section; Gateway bosses Precursor Separator (Western) and Precursor Refiner (Eastern) |
| Citadels | Copper (Faridun cities), Iron (Ezomyte), Stone (Vaal), each a T15+ map whose boss drops a Crisis Fragment |
| Western and Eastern Enigma Chambers | quest versions of the Crisis Fragments (Count Geonor, Doryani) |
| The Burning Monolith | Arbiter of Ash; needs the three Crisis Fragments |
| The Patriarch Halls / The Matriarch Halls | bosses Phyx, Sentinel of the Spark / Phya, Sentinel of the Cradle drop the Origin Spark / Origin Cradle |
| The Origin Tower | the pieces combine in its Precursor Reactor into the Origin Core; Arbiter of Divinity at the apex |

The client's atlas layout gates the Fortress in three sections: White (Ancient Gateway, then the
Western/Eastern Gateways), Yellow (Burning Monolith, Enigma Chambers) and Red (Origin Tower,
Patriarch/Matriarch Halls). This replaces the earlier name-based inference about the Halls;
quest text confirms it. [S-0235]

## Atlas points in 1.0

- Core tree: rebuilt into fewer, bigger nodes; **75 points** fill it; difficulty nodes are
  optional multi-choice nodes; no respec needed (choices can be switched). [S-0045]
- **Which maps give points**: in the client, exactly **270 Fortress maps** spawn an atlas point
  after their boss dies: 100 in the White (Ancient Gateway) section, 50 + 50 in the Yellow
  (Burning Monolith) section, 70 in the Red (Origin Tower) section. These are the icon maps. No
  map outside the Fortress, and no Precursor Tower, has this. Each gives **1 point** (stat value
  1; a community guide agrees, another says "about 3" without a source; `likely`). [S-0235]
- **Quest points**: 12 **Crystalline Cores of Knowledge**, each "Grants five Atlas Passive Skill
  Points" (60 total), right-click to claim. **Arbiter of Ash and Arbiter of Divinity** kills give
  points every kill (1.0.0b fix; community: 3 each). [S-0235]
- Total on offer: at least 270 + 60 = 330 points against 75 needed. The pre-1.0 way of having
  maps completed for you (killing the Arbiter of Divinity to clear sections) was removed. [S-0045]
- League trees (Breach, Ritual, Delirium, Expedition, Abyss, Incursion): each league **pinnacle
  kill gives 3 points** in its tree (was 6); Expedition unchanged. Atlas skill books from mechanic
  quests and maps near each league hub also feed these trees. [S-0045]

## Atlas tree nodes (1.0)

What the nodes do, the multi-choice options, league trees and atlas masters: endgame/atlas-tree.

The full node list (name, kind, multi-choice options, stats) is in raw R-0271's companion file
`research/raw/2026-12-21_dat-export-atlas-passives-1.0.tsv`. Core tree: 178 named nodes in the
client, grouped by the Fortress section that unlocks them (White 46, Yellow 82, Red 45) plus five
free nodes from unique maps (Greater Gifts, Mysteries of Silence, Verdant Growth, Shattered
Questions, Distant Origins). Examples: Eons of Domination / Contamination / Escalation (tablets),
The Journey Ahead and The Chosen Path (multi-choice), Spires of the Precursors and Precursor
Influence (towers, ancient modifiers), Divine Power, Matriarch's Power and Patriarch's Power (Red
section), History of the Faridun / Ezomytes / Vaal / Precursors (city choices). League trees:
37-47 rows each. All 72 node names in a 1.0 community guide are in the file. [S-0235]

## Pitfalls

- poe2db's wiki still describes the pre-1.0 Arbiter of Divinity auto-complete; it is gone.
- The client still ships about 1,570 pre-1.0 `Atlas*` passive rows; they are not the 1.0 tree.
  Use the White/Yellow/Red rows of the companion file.

## Open questions

None open.

- In-game check (points per icon map): note unspent atlas points, finish one icon map inside the
  Fortress, pick up the point it spawns after the boss; +1 confirms the client value.
