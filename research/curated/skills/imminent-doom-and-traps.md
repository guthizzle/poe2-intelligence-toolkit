---
id: skills/imminent-doom-and-traps
title: Imminent Doom and traps as main damage
summary: Imminent Doom is 5M per blast a cast (toads do more); PoB trap DPS ignores cooldowns, real best about 3M.
domain: skills
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0257, S-0569]
updated: 2026-12-23
reviewed: pending
---

## In short

Neither beats the project's 20M builds. Imminent Doom can carry a build at 5 to
16M; traps top out near 3M once their cooldowns count [S-0257].

## Imminent Doom

- Triggers Doom Blast when a supported curse you cast is removed, so recasting
  on the same target sets one off each time (two players and a 0.5 guide say so) [S-0569].
- Spell Echo's repeat sets off a blast of its own: a 0.1 builder counted it as 1.4 times
  the damage after its slower cast [S-0569].
- Overlapping Spell Cascade areas also replace each other's curse. Two 0.5 guides rely on it,
  one 0.1 builder found it inconsistent [S-0569]. Copies from Mystic Avalanche or an Offering:
  nobody reports on them.
- Damage is blasts a second times hit. One blast a cast is 5M on Toad
  Stormweaver gear, three is 16M. Use one as the safe figure: extra blasts need
  Spell Cascade's areas to overlap one target, which 0.5 guides report only on
  large enemies.
- Constant casting costs more Mana than that gear gains.
- With Doedre's Undoing PoB counts one blast a cast, and the support slot it
  takes from toads cancels the gain. Toads alone do 24.7M.

## Traps

- PoB 0.27.0 trap DPS assumes a trap every attack. Real rate is the cooldown:
  Poison Trap 3 s base, others 5 to 8 s. Multiply PoB's figure by
  (1 / cooldown) / (PoB's attack rate).
- Poison Trap's explosion also needs a Detonator skill.
- **1.0.1 changed traps, so the 3M figure is older than the patch:** traps thrown together use one cooldown and
  land apart in an arc (not Weaver's Trap), the base limit is 7 (was 5), Multitrap and Contingency Plan throw
  +2 each. More area cleared, not much more on one target, which is what the notes say they are for [S-0568].
- Infiltrator's trap nodes were not tested on endgame gear.

## Pitfalls

- PoB's "Curse overlaps" option multiplies Doom Blast directly; quote the value used.
- Parry damage needs an enemy to hit you and is tiny. Use Parry for its debuff.

## Open questions

- Blasts per cast on a boss: best answer one on normal-sized bosses, up to three on large ones.
  In-game check: record one boss, cast the supported curse five times 3 s apart
  with Spell Cascade and five without, and read the life-bar drop per recast
  with `projects/burst-meter`. Spell Cascade's hits are 30% weaker, so equal
  blasts give a ratio of 0.7, two give 1.4 and three 2.1.
