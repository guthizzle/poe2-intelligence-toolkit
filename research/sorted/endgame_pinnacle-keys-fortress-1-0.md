---
id: S-0235
title: Pinnacle keys, Fortress point maps and the 1.0 atlas tree node list
summary: Origin pieces from the Halls, Calamity and Rite keys, Sevira, 1.0 league pinnacles, Fortress point maps, atlas nodes.
domain: endgame
from: [R-0270, R-0271, R-0275, R-0276, R-0277, R-0278, R-0092, R-0093]
game_version: 1.0.0
status: curated
---

## Claims: Arbiter of Divinity keys

- The Patriarch Halls (area level 65) boss is Phyx, Sentinel of the Spark; quest text: defeat
  Phyx, "Pick up the Origin Spark". The Matriarch Halls (65): Phya, Sentinel of the Cradle, "Pick
  up the Origin Cradle". Each Hall has a quest version and a repeatable version made with a
  waystone. (client, 1.0) [R-0270]
- Origin Cradle and Spark "Can be combined ... within the Tower of Origins"; the quest places them
  in the Precursor Reactor there; poe2db lists the Origin Core recipe at "The Origin Tower". The
  Origin Core goes "to the apex" of the Origin Tower (area level 79, Arbiter of Divinity). (client,
  poe2db) [R-0270] [R-0278]
- Western Gateway boss Precursor Separator, Eastern Gateway boss Precursor Refiner (quest text). [R-0270]

## Claims: other keys

- Calamity Fragments (Primary, Secondary, Tertiary): "Insert three Calamity Fragments to gain
  access to the Monolith"; placed in a door in The Burning Monolith; icons "UberPinnacleKey": the
  empowered Arbiter of Ash. Client has no second Arbiter of Ash monster. (client) [R-0270]
- Calamity Fragments "can no longer be obtained" since 0.5.0 (community); poe2db shows no trade
  listing for them in 1.0, unlike Origin Spark. (community, poe2db) [R-0277] [R-0278]
- Call of the Shadows: attach five to the effigy in Caer Tarth to perform the Rite of the
  Nameless; Rite maps each hold Ritual Altars and a Map Boss, and completing all altars drops one
  piece. The Rite ends at The Bodach (Caer Tarth, level 79), the final boss of the Ritual quest
  "Legacy of the Maji". (client) [R-0270]
- Sevira's First/Second/Third Signet go in the mouths of the Bloodbound Guardians in The Sanguar
  Sanctuary (area level 80), boss Sevira, Sovereign of Silas; quest signets come after the
  Rathmire, Lazarin and Morukoa castle lords and the Frozen Lake Warlords (Eldra, Rithva,
  Laukoto). (client) [R-0270]
- Sevira fight: two phases (rooftop with staff combos, bite, bats, bleeding pools, three-stage
  blood beam; then a cross-shaped blood arena with lane bat sweeps and dashes); all physical
  damage; drops Sanguar Vault Key, a Perfect forgemark metal choice, Bloodvial of Sevira from the
  Reliquary; repeat runs need a new set of three non-quest Signets. (community 1.0.0c) [R-0275]
  Official 1.0.0c fixes mention phases, the Blood Ocean and the Reliquary chest. [R-0093]
- League pinnacle quest ends: Delirium "Strange Reflection" ends at The Raven Trickster (Raven's
  Reflection into the Withered Willow's Mirror, the Paracosm); Expedition "The Grand Expedition"
  ends at The Aberration (Triskelion Reforged, Fallen Star / Verisium Crater) after Olroth; Ritual
  has The King in the Mists (Crux of Nothingness) and then The Bodach. (client) [R-0270]

## Claims: Fortress and atlas points

- 270 Fortress interior map nodes carry `map_spawn_atlas_point_doodad_after_boss_kill` = 1:
  Ancient Gateway (White) section 100, Burning Monolith (Yellow) sections 50 + 50, Origin Tower
  (Red) section 70. No node outside the Fortress has it. (client) [R-0271]
- 12 Crystalline Cores of Knowledge, each "Grants five Atlas Passive Skill Points" (60 total), are
  quest items. (client) [R-0271]
- Arbiter of Ash and Arbiter of Divinity grant atlas points every kill (1.0.0b fix); community: 3
  per kill. (official, community) [R-0092] [R-0276]
- 1.0 core tree: 178 named node rows in the client (White 46, Yellow 82, Red 45, unique-map 5);
  league trees 37-47 rows each; full list in the R-0271 companion .tsv. (client) [R-0271]

## Conflicts

- Points per icon map: 1 (outputlag; client stat value 1) [R-0276] [R-0271] vs "usually about 3"
  (conquestcapped, unsourced) [R-0276].
- Precursor Towers give points: "should be 2" (outputlag, unconfirmed) and conquestcapped counts
  wall towers [R-0276] vs client: tower nodes have no point stat [R-0271].
- Origin Core made at the Forgemaster's Bench (earlier library, S-0045) vs client "within the
  Tower of Origins" [R-0270].

## Gaps

- None that client data or the in-game checks on the curated pages can't settle.
