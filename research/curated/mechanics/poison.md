---
id: mechanics/poison
title: Poison
summary: Poison in 1.0: 20% of hit Phys+Chaos per second, 4s base, default limit 1, Necrotic Poison, harder to inflict.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0001, S-0215, S-0568]
updated: 2026-12-23
reviewed: 2026-12-22 by Claude (separate session, not the owner)
---

## In short

Poison is a Chaos damage-over-time ailment. Its per-second damage (its
magnitude) is 20% of the inflicting hit's pre-mitigation Physical and Chaos
damage, and in 1.0.0 it lasts 4 seconds base (was 2). Only a limited number of
poisons count on a target at once; Necrotic Poison ignores that limit. 1.0 made
poison harder to inflict and stronger per application [S-0001].

## How it works

- Magnitude: 20% of the hit's Physical + Chaos damage per second, before
  enemy mitigation, then multiplied by increased/more Magnitude. 1.0 did not
  change it: the 1.0 client constant is 1200% per minute (= 20%/s) and the
  1.0 glossary says 20% [S-0001] [S-0215].
- Poison is not affected by modifiers to damage you deal; it scales through the
  hit's damage, Magnitude, duration and "faster" effects. Enemy debuffs that
  lower mitigation still raise the damage taken [S-0001].
- Duration: 4s base in 1.0.0 (2s before), modified by duration modifiers [S-0001].
- Stack limit: a target counts **1** of your regular poisons by default.
  Raisers: "Targets can be affected by +N of your Poisons at the same time"
  (Snakebite, Tribal Bow, Idol of Thruldana in a martial weapon, passives,
  Escalating Poison, Master at Arms) and Pathfinder's
  "Double the number" [S-0001]. Skills with "stack infinitely": Plague Bearer and
  Serpent Bearer novas, Viper's Bite serpent, Acidic Concoction [S-0215].
  Cobra Lash was one until 1.0.1: now it inflicts no Necrotic Poison and only
  spreads regular Poison to the targets it hits next [S-0568].
- Necrotic Poison: behaves like poison but does not count towards the limit
  and cannot be Spread. Sources in 1.0: Gas Clouds (one per target while in
  the cloud), Splinter of Lorrata, Pathfinder Acidic Concoction, Plague Bearer's
  and Serpent Bearer's novas [S-0001].

## 1.0.0 changes at a glance

- Base duration 2s -> 4s.
- Chance to Poison removed from the passive tree, corrupted implicits and
  jewels; Poison I-III supports no longer obtainable.
- Passive tree Poison and Bleed sources removed (First Sting and Bond of the
  Viper keep a cut-back chance: `mechanics/chance-to-poison`).
- Herald of Plague spreads all regular poisons on a killed enemy, each to one
  other enemy. Contagion now works the same way. Since 1.0.1 both spread to 3-5
  enemies (Herald of Plague at gem levels 8-20, Contagion at 1-20) [S-0568].
- Gas Clouds no longer re-apply poisons repeatedly.

All from [S-0001]; the patch summary is in `patches/1.0.0`.

## See also

- `mechanics/chance-to-poison`: every 1.0 source of chance to poison.

## Pitfalls

- Build guides and PoB numbers from before 1.0 assume 2s duration and easy
  chance to poison; re-check both.
- Necrotic poisons don't spread, so spread-based clears (Herald of Plague,
  Contagion) only move regular poisons.

## Open questions

None open.

- Default limit 1: likely (client "+1" stat wording, PoB default 1,
  Mobalytics 2026-12-10 "limited to 1 stack"; no client line says "1")
  [S-0215]. In-game check: with no limit raisers, record a boss's life bar
  while you poison it with a big hit then a small one; the loss per second
  stays at the big poison. Add one "+1 Poisons" source and repeat: it becomes
  the sum of both.
- 20% base magnitude unchanged in 1.0: confirmed (client constant and
  glossary) [S-0215].
