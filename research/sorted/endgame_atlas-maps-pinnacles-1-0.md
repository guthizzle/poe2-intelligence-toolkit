---
id: S-0045
title: Atlas, waystones, towers, fortress and pinnacle bosses, 1.0
summary: How the 1.0 atlas works: maps, waystone tiers and drops, tablets, towers, fortress, atlas points, pinnacle bosses, keys.
domain: endgame
from: [R-0051, R-0062, R-0074, R-0090]
game_version: 1.0.0
status: curated
---

Client = game data or keyword text on poe2db. Wiki = poe2db community text. Notes = 1.0.0 notes.

## Claims: maps and waystones

- A waystone in the map device opens a map node on the Atlas; tier sets area level: tier 1 =
  65 ... tier 16 = 80, one level per tier. (client) [R-0074] 1.0: waystone popups show the
  monster level. (notes) [R-0051]
- A map is completed by defeating its Map Boss. A failed map can be retried but loses extra
  content, essences, shrines, strongboxes, corruption, and can't take tablets. (client) [R-0062]
- Limited deaths per map; each waystone modifier reduces revivals. Boss deaths let the owner
  restart the fight in a new instance. (client) [R-0074]
- Only the final Powerful Map Boss can drop a higher-tier waystone; the final Rare slain can drop
  one of the same tier; both chances fall with tier and rise with waystone mods. Powerful Map
  Bosses frequently drop waystones one tier higher. Cartographer's Strongboxes drop waystones.
  (client) [R-0074] [R-0062]
- Landmark areas can be entered repeatedly without a waystone. Unique maps can't gain extra
  content. (client) [R-0062] [R-0074]
- Resistance penalty by area level: 0 / -10 / -20 / -30 / -40 / -50 / -60 at levels 1 / 16 / 33 /
  45 / 54 / 60 / 65, so all maps (65+) carry -60%. (client table) [R-0074] Inference: maps start
  at 65, so the penalty there is the 65 row.
- Waystone tier 16 only from corrupting a tier 15 (wiki). [R-0074] (also crafting S-0031)
- Some maps have fixed rewards or rules (Castaway: all items become gold; Untainted Paradise: XP,
  no items; Vaults of Kamasa: rarity; Silent Cave: essences; Fractured Lake: mirrored rares).
  (client) [R-0074]
- 1.0 Conquerors league: endgame Missions on the Atlas use a waystone; commanders take troops and
  waystones to clear maps for you; faction castles across the Atlas. (notes, client) [R-0051] [R-0074]

## Claims: tablets, towers, ancient modifiers, corruption

- Tablets go in the map device and add a mechanic to maps: Breach, Expedition, Delirium, Ritual,
  Abyss, Temple (Vaal Beacons), Irradiated (+1 monster level), Overseer (empowers the Map Boss);
  normal ones have 10 uses. (client) [R-0074]
- Precursor Tower maps (bosses Precursor Displacer and Extractor) reveal a large area and give a
  tablet once the Precursor Beacon is activated after the boss. (client) [R-0062] [R-0074]
- Ancient Modifiers add bonus effects to maps in the Fortress and beyond; not in cities (client);
  1.0: no longer in City Biomes. Atlas options: Spires of the Precursors (towers add 3 Ancient
  Modifiers to 3 nearby maps, needs the Burning Monolith, level 75+ areas), Precursor Influence.
  (client) [R-0074] [R-0051]
- Corruption: corrupted areas make slain monsters coalesce into strong monsters; a Corrupted Nexus
  holds a Corrupted Boss (client). Nexus needs a 4+ mod waystone and cleanses nearby maps (wiki,
  early access). [R-0062] [R-0074]

## Claims: fortress and atlas points

- Pre-1.0 overhaul (wiki): first tower completion raises the Fortress; Fortress maps give atlas
  points; three Gateway maps open sections; Burning Monolith moved into it; two Citadel maps with
  bosses that drop keys to the Arbiter of Divinity; quest Crisis Fragments in two Enigma chambers
  inside it; the whole tree can be filled, so no respec, multi-choice nodes switch any time. [R-0074]
- 1.0: Core Atlas Tree rebuilt into fewer nodes, 75 points to fill; difficulty nodes became
  optional multi-choice. Points only from Fortress maps with icons or quest objectives, far more
  than needed. The old "complete fortress maps for you" mechanic removed. League pinnacle bosses
  give 3 points in their tree (was 6), Expedition unchanged. (notes) [R-0051]
- 1.0: Jade Isles, Sacred Reservoir, Derelict Mansion, Sealed Vault, Patriarch Halls, Matriarch
  Halls can now be failed. (notes) [R-0051]
- Phya, Sentinel of the Cradle is in The Matriarch Halls. (client) [R-0074] Inference: the two
  Citadel maps are the Patriarch and Matriarch Halls, and Phya and the Spark sentinel drop Origin
  Cradle and Origin Spark (names match; not proven).

## Claims: pinnacle bosses and keys

- The Arbiter of Ash in The Burning Monolith (area level 74): three Crisis Fragments (Faded from
  Copper, Ancient from Iron, Weathered from Stone Citadel; T15+ waystone each). (client) [R-0074]
- Arbiter of Divinity: Fortress pinnacle; Origin Cradle + Origin Spark make Origin Core
  (Forgemaster's Bench recipe, R-0061 via S-0031). Quest "Collect Divine Power". (client, wiki) [R-0074]
- League pinnacles: Xesht, We That Are One (Breach; Breachstone), The King in the Mists (Ritual;
  An Audience with the King opens the Crux of Nothingness through the Realmgate), Kosis, The
  Revelation (Delirium; after a Simulacrum), Olroth, Origin of the Fall (Expedition; Triskelion),
  Vessel of Kulemak (Abyss; Kulemak's Invitation, The Well of Souls). (client) [R-0074]
- Conquerors league: quest The Sovereign of Silas gives Sevira's three Signets, listed as pinnacle
  keys. (client) [R-0074] Inference: they open a Sevira fight; not proven.
- Pinnacles have deterministic quest versions plus harder repeatable versions (wiki). [R-0074] "Players
  may not Revive during Pinnacle Boss Encounters" is the text of Doryani's Head of the Snake atlas
  master option, not a general rule. (notes) [R-0090]
- The Arbiter of Ash drops Ab Aeterno, Morior Invictus, Prism of Belief, Sacred Flame, Sine Aequo,
  Solus Ipse; Vessel of Kulemak drops The Master's Reach. (client) [R-0074]
- 1.0: Crisis Fragments and Origin Cradle/Spark no longer scale with the tablet "increased
  Waystones found" mod, only with waystone chance on waystones. (notes) [R-0051]

## Conflicts

- Wiki: Arbiter of Divinity kills can auto-complete Fortress sections [R-0074] vs 1.0 notes:
  that mechanic removed [R-0051]. 1.0 notes are newer.
- Wiki (EA): clear all rares to complete a map [R-0074] vs client keyword: defeat the boss [R-0062].

## Gaps

- Atlas tree nodes (page not capturable); Calamity Fragments and Call of the Shadows uses;
  Sevira fight details; Trialmaster/Zarokh treated in classes (trials), not here.
