---
id: S-0003
title: Skill and support gem changes in 1.0.0
summary: Gem-level 1.0.0 changes (new, removed, renamed, reworked) and why PoB 0.25.0 gem numbers are still pre-1.0.
domain: skills
from: [R-0005, R-0649]
game_version: 1.0.0
status: curated
---

## Claims

- PoB 0.25.0 (launch day) ships the 0.5 skill data: only 12 gems differ from
  PoB 0.24.0, none of them the 1.0 balance changes. (1.0.0) [R-0005; checked by
  diffing PoB v0.24.0 vs v0.25.0 Gems.lua and Skills/*.lua, see data/skill-gems-1_0]
- 1.0.0 adds 52 class skills (23 Duelist, 29 Shadow), 5 other skills (Molten
  Forge, Blood Rage, Spirits of Solerai, Soul Extraction, Soul Rend) and 84
  supports including 13 lineage supports. (1.0.0) [R-0005]
- About 51 gems can no longer be obtained, including Poison I/II/III, Bleed
  I-IV, Armour Break I-III, Pin II/III, Volatility (deleted on login) and
  Catharsis (deleted on login). Cold/Fire/Lightning Penetration convert to the
  new Elemental Penetration support. (1.0.0) [R-0005]
- Renames include a swap: Galvanic Shards -> Shockburst Shards and Shockburst
  Rounds -> Galvanic Rounds; Mirage Archer -> Projected Mirage; Ambush -> Find
  Weakness; Rupture -> Compound Fracture. (1.0.0) [R-0005]
- Total Attack Time is replaced by Added Attack Time on every skill that had it;
  cooldowns start when the effect begins. (1.0.0) [R-0005]
- Crossbow ammo skills pay cost on use; new level 1/20 mana costs are listed
  in R-0005. (1.0.0) [R-0005]
- Twister was cut: 65-171% attack damage at levels 1-20 (was 80-232%), and Twisters fired together hit the same target at
  most once per 1 s (was 0.66 s); its quality is 20% more duration (was projectile speed). The Dance with Death keystone was
  removed (items with it now grant Withering Disintegration) and The Taming rebalanced. (1.0.0) [R-0090]

## Conflicts

- Rapid Attacks III: "can no longer be obtained" vs "renamed to Frantic Rapid
  Attacks", both in the official notes. [R-0005]

## Gaps

Closed 2026-12-23:

- The new values are in D-skill-gems-1_0 since PoB 0.27.0: 1,189 gems with 1.0 numbers, new gems included.
- Break Endurance and Break Posture have their 1.0 text from poe2db; Dreamer's Knell is marked unused in the client [R-0649].
- Old names lead to the new gem in that dataset; the notes' bug-fix lines are in the notes themselves [R-0005].
