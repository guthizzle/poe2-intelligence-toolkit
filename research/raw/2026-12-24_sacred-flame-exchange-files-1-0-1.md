---
id: R-0698
title: Sacred Flame exchange: Burning Monolith objects, output art and map rooms in the 1.0.1 client
summary: 1.0.1 client: The Fourth Edict starts the Arbiter fight; exchange 5's output is a 2H sword; no room is built for it.
source_type: client-files
source_url: 1.0.1.1.2 bundles (Metadata/Terrain/Gallows/EndGame/SacredFlame, Maps/Sanctuary, Maps/Sinkhole, Maps/OrbalasCrossing, Maps/SevenWaters); dat-export f583c80
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets hunt session
---

## Capture

- Only `Metadata/Terrain/Leagues/Breach/Hub/Objects/BackroomObject.ot` uses `item_inserted` or `UniqueExchange` in the
  bundle text; no other object, room or tile does.
- `SacredFlameInteractionLocation.ot` (display text OrbOfFlameName, minimap icon FlameSeed): state `interactable`
  turns targeting on; state `dramatic_camera_tilt` plays `Audio/Music/Endgame/Boss/SacredFlameBoss/SacredFlameEvent`,
  zooms and pans the camera, and `InterruptPlayer` holds the player idle for 12 s. Preloads a quest indicator and
  `WyvernDistantAudio.ao`.
- `CorpseSheath.ot`: a blocking corpse holding `SacredFlameArena_01_HollowKnightBlade.ao`, deleted "by the boss when it
  emerges". Not targetable.
- `HideoutSacredFlameObelisk.ot` (Maps/Arenas/SacredFlame): targetable, state `opened`; referenced by no room. Hideouts
  row 51 `Monolith Hideout` has MtxType 8323.
- Unique art: Sacred Flame `FourUniquePinnacle5_` (one-hand sceptre). Edge of Confluence `FourUniqueTwoHandSword15`,
  Art/.../TwoHandSwords/Unique/EdgeOfConfluence.dds. Flavour: "Orbala was a shining jewel, moulded by the sands; a woman
  worthy of her ascension to Garukhan. Thereafter, the winds shaped her; each gust taking with it grains of who Orbala
  once was." Sacred Flame flavour: "Fire destroys, but fire also purifies. Life always springs anew."
  Hiltless `FourUniqueTwoHandSword6` (flavour: the Black Sekhema tearing blade from hilt); Makoto `FourUniqueTwoHandSword14_`.
- Two-hand unique art with no UniqueStashLayout row: every one that has a Words name is [DNT] (Astral Arbiter,
  Broken Elegy, Beckoning Death, Wing of the Wyvern, Sanson's Pillars) or a retired unique.
- Room markers: Sinkhole has a dedicated room `rooms/unique/hinekora_01.arm` (markers "hinekora", "Navali Music
  Sector", "telepad"). Hushed Sanctuary, Orbala's Crossing, Confluence (MapSevenWaters) and the Burning Monolith rooms
  hold only ordinary markers (mapboss, checkpoint, boss_sector, rare, special1, lift, telepad, Computer).

## Capture notes

Text read directly from the extracted 1.0.1 bundles and CSV export. Server-only objects can be placed without any
client room marker, so the absence of a marker does not rule a place out.
