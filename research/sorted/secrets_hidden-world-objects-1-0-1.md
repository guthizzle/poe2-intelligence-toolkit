---
id: S-0585
title: Hidden world objects in 1.0.1 - live chains, the new statue-puzzle switch, and off switches
summary: 1.0.1 secret-shaped objects: Act 5/6 and Act 1 chains still live, a new server-spawned Ring of Statues switch, off list.
domain: secrets
from: [R-0694, R-0695]
game_version: 1.0.1
status: open
---

Labels: [CONFIRMED] = shown by a cited client row/file or two community sources; [COMMUNITY] = one web or
player report; [INFERENCE] = reasoning.

## Claims

### What 1.0.1 changed
- The only new puzzle-shaped world object is `Puzzle_Switch` (MiscObjects 962 `StatuePuzzleSwitch`), a "Switch"
  panel in the Ring of Statues art set, spawned by the server; no room places it. (1.0.1) [R-0694] [CONFIRMED]
- Its purpose is unknown. Best reading: a reset or re-arm switch for the ring, since the panel can be
  "disabled" and the statue room itself did not change [R-0694] [INFERENCE] unverified, about 50%.
  Alternative: a second-stage switch that appears after the chest is opened. The 1.0.1 notes say nothing about
  the puzzle. [R-0694]
- No NPCTalk row was switched on or off with NEVER_SET in 1.0.1 (226 rows in both). (1.0.1) [R-0694] [CONFIRMED]
- Other new secret-shaped objects belong to the Kalandra chain (AbyssWell2 "Throw Coalesced Essence" in
  Abyss_Hub "The Well of Souls", ThrowInteraction1-4), so they share Echo of Kalandra's off state. (1.0.1)
  [R-0694] [CONFIRMED] objects; [INFERENCE] purpose.

### Live chains, unchanged in 1.0.1 (off-switch check: no NEVER_SET, no DNT, no disabling code found)
- Ring of Statues (Eternal Pantheon, minimap "Virtuous Statues"): 8 statues around a sarcophagus. Each use
  flips that statue and its two neighbours; raise all eight and the sarcophagus opens (gold plus one item).
  Fix: three lowered in a row -> use the middle; one lowered -> call it 1 and use 1, 3, 4, 6, 7. (1.0.0, room
  unchanged in 1.0.1) [R-0694, R-0695] [CONFIRMED]
- Sin lift: the altar "Switch" (4 s) in a Temple of Agriculture room lowers a lift to Sin's basement shrine (Sin
  cleric rare, The Book of Sin). The shrine NPC `TemplesSinShrine` is disabled in code ("ready for dialogue").
  (1.0.1) [R-0694] [CONFIRMED] client
- Den of Pleasure: "Secret Panel" bookshelf in the Undercroft tunnel tile opens the way to the Den. (1.0.1)
  [R-0694] [CONFIRMED] client
- Cisterns: a brick "Switch" opens the waterfall entrance; two smugglers' stash rooms (special_01/02) hold
  1 rare and 2 magic `CisternHiddenRoomChest1` chests, targetable only once you are inside. (1.0.1) [R-0694] [CONFIRMED] client
- Estate of the High Templar: the Golden Bust opens the secret door; the map device is inoperative ("for now").
  (1.0.1) [R-0694] [CONFIRMED] client
- Noble Terraces bells: Bell of Felicity, Hope and Auspice each give one reward and then disable. Unused flags
  Reward2/3 and `BellsComplete` exist; nothing in the client reads them. (1.0.1) [R-0694] [CONFIRMED] objects;
  [INFERENCE] the extra flags are unused or server-only.
- Kaladi (Act 6 Asala's Dream): "Take Gift" from the Water Priestess, once. (1.0.1) [R-0694] [CONFIRMED] client
- Act 1 Shadow crypt and Prospero's Offer: every file and row is byte-identical to 1.0.0c and has no off switch;
  1.0.1 changed Prospero's Coin mods (new coins only), which implies coins are live. (1.0.1) [R-0694] [CONFIRMED] client
- Crypt map secret rooms: a pillar "Switch" opens a hidden wall to a room of 10-11 magic chests, in the
  secret_gallery/secret_deadend room variants. (1.0.1) [R-0694] [CONFIRMED] client; whether a given map rolls one is layout-random.

### Makoto-shaped objects (unlabelled, `targetable = false`, server-driven)
- Only 22 objects have this shape. Apart from Makoto's statue and the Breach back-room object (exchange 2),
  none is an unexplained secret: they are story NPCs, Ritual/Conquerors doors, and the Ritual map-boss altar
  (Aoife's body). (1.0.1) [R-0694] [CONFIRMED] client

### Ruled out / off
- Ghetto map "house with NPC, rare drops a key for a loot crate": the client has no NPC, key or locked chest in
  any Ghetto room or the Slums tiles it uses; key-gated chests exist only in the campaign (Act 5 Harbour
  boatshed, Act 1/3/4 landmarks) and Conquerors missions/castles. (1.0.1) [R-0694] [CONFIRMED] absence in client; a
  server-spawned encounter can't be excluded.
- Off: Hunting Grounds bird stones (NEVER_SET, "[DNT-UNUSED] Avian Sigel"), Estate map device, Sin shrine NPC,
  fishing (Fish NPCTalk 4-6), Queen in the Mists line (2158), Eye of Chayula gift (2225), Navali card trade.
  (1.0.1) [R-0694] [CONFIRMED] client

## Conflicts

- None. (The library's "Act 2 Well of Souls" agrees: `AbyssWell2` sits in `abysshub.arm`, WorldArea 470
  Abyss_Hub "The Well of Souls", Act 2, level 22 [R-0694].)

## Gaps

- What `Puzzle_Switch` does and when the server spawns it. In-game test in the lead report.
- Whether Noble Terraces Reward2/3 or BellsComplete pay anything.
