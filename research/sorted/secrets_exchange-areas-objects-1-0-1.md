---
id: S-0572
title: Exchange areas and secret items in the 1.0.1 client (what changed since 1.0.0c)
summary: 1.0.1 reworks exchange 6 (own inventories, no output slot, lake throw finished, Echo priced), adds exchange 7 (Elysium).
domain: secrets
from: [R-0670, R-0672, R-0520]
game_version: 1.0.1
status: open
---

## Claims

### Exchange 6 / Echo of Kalandra (reworked in 1.0.1)
- In 1.0.0c exchange 6 had no inventory of its own: it borrowed exchange 5's "Temp" input inventory. 1.0.1 gives
  it its own input (134) and output (135) inventories and drops the output slot from the panel. (1.0.1) [R-0672]
- Echo of Kalandra's gold price went 0 -> 50741 in the same patch that turned on Goldshaper, Gatecrasher
  and Zalatl's Ire (each 0 -> non-zero). The stash tab now hides it when empty. Inference, strong: Echo is enabled in
  1.0.1, without a patch note, and kept hidden. (1.0.1) [R-0672]
- Coalesced Essence (`MoltenLump`) is now translated and is the only base whose slot-item flag (bool_225) changed. (1.0.1) [R-0672]
- Fractured Lake `CausewayEnd` is now a real throw: a throw animation, an item in hand, the music cue
  `LakeOfKalandra/Sword_Start`, then the lake goes dark. The gate is still `ConqueorsVarekPostCrafting`. New Kalandra line
  `Misc_WildLine` (herald / "echo"); new Echo of Kalandra skill timeline `mirrored_blade`. (1.0.1) [R-0670, R-0672]
- ForgeController (Molten Vault map) in 1.0.1: `boss_encounter` is now a checkpoint state, and reaching
  encounter 2 (boss dead) no longer turns targeting on by itself. The only remaining way it becomes
  targetable: the server sets `LavaFlowStarted`, then lava_flow reaches 4 while aborted = 0 and
  boss_encounter is 0 (fight not started) or 2 (boss dead). Range 30 (console 40). (1.0.1) [R-0670]
- Gulzal "idle" fix candidates in 1.0.1: (a) the boss lift sector, listed twice in 1.0.0c boss.arm, is now
  listed once and smaller. Gulzal spawns on that lift and the elevator object animates through it.
  (b) boss_encounter now survives death and respawn. Inference: either could have left Gulzal on the lift.
  Gulzal's own .ot is unchanged. There is a new server-only uber Gulzal (`VaalForgemasterMAPUBER_`) with
  marker points in both boss rooms. (1.0.1) [R-0670]
- New `ArbiterMicrowave2` in the Origin Tower's Origin Engine room: invisible, map-owner-only, with states
  seed, lump and keys_socketed. The only "lump" item in the client is MoltenLump (Coalesced Essence).
  Theory: a second Origin Engine use for Coalesced Essence (with an Origin Spark/"seed"). (1.0.1) [R-0670]

### Exchange 7 (new): Elysium -> ? (probably Requiem)
- New `UniqueExchange7`: one 2x3 input that takes only the one-hand sword Elysium, and a 2x3 output. It reuses
  exchange 5's background. No opener in the client and no new reaction line. Inference (strong): the output is Requiem, which
  shares Elysium's art and Zarokh's voice and has a gold price but no drop. Location: theory, Trial of the Sekhemas
  (Zarokh), or the same place as exchange 5 (same art). (1.0.1) [R-0672]

### Exchange 2 (Eye of Chayula): unchanged
- Every Monastery back-room file and the Chayula files are byte-identical to 1.0.0c. The R-0520 chain stands. (1.0.1) [R-0670]

### Exchange 5 (Sacred Flame): unchanged, still no opener
- The slot and condition rows are unchanged. No 1.0.1 .ot adds item-insert states. The Burning Monolith,
  Sacred Flame arena, Orbala's Crossing, Sekhemas bosses, Confluence and demon-claw boss files are unchanged.
  The only objects new in 1.0.1 with the "server-only, no label" shape are ArbiterMicrowave2, AbyssWell2 and
  ThrowInteraction1-4 (placed nowhere). (1.0.1) [R-0670]

### Other new secret-shaped objects
- `AbyssWell2` (Abyss hub, beside the Well of Souls): a hidden throw-item point whose label string is missing. Lead.
  (1.0.1) [R-0670]
- Act 5 Eternal Pantheon got a server-placed statue `Puzzle_Switch`. Lead for the Ring of Statues. (1.0.1) [R-0670]

## Conflicts

- R-0520 (1.0.0c): ForgeController re-enables after the Gulzal kill, read as the smelter. R-0670
  (1.0.1): it no longer re-enables at the kill. It is usable only once the lava flow finishes (before the
  fight, or after the kill if the flow completes later).
- S-0011: "exchanges 5 and 6 share one 8x4 input grid". True only in 1.0.0c, where 6 borrowed 5's
  Temp inventory. 1.0.1 separates them.

## Gaps

- What sets lava_flow, and whether it reaches 4 before or after the kill. Needs an in-game test.
- Where exchange 6 and exchange 7 open. Their output items are not named.
- What GraphicalItemExchange rid_76 = 1449 points at (exchange 6 only).
