---
id: skills/plague-bearer
title: Plague Bearer
summary: 30-Spirit buff storing 6% (8% at 20q) of poison damage per second; releases an unscalable Physical Necrotic nova.
domain: skills
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0002, S-0001]
updated: 2026-12-22
reviewed: 2026-12-22 by Claude (separate session, not the owner)
---

## In short

Plague Bearer is a Dexterity Persistent buff (30 Spirit) that stores a share
of the poison damage you deal, then, when you use it, releases the store as a
Physical nova that inflicts Necrotic Poison. In 1.0.0 it "Stores 6% of damage
per second of Poisons" (8% at 20 quality), caps at 22,886 at gem level 20, and
"Deals unscalable Physical damage equal to the stored Poison" [S-0002].
Path of Building 0.27.0 models it, and its numbers match a hand calculation
[S-0002].

## How it works (1.0.0)

- Storage accrues over time: a share of the damage per second your poisons
  are applying to targets. Poisons on dead enemies stop contributing [S-0002].
- What feeds it (likely, from the wording "damage your Poisons are applying"):
  poisons over the poison limit deal no damage, so they do not feed it; your
  Necrotic poisons from other skills do; "faster" poison effects raise damage
  per second, so they fill it faster. The nova's own poisons are never stored
  (client stat) [S-0002].
- Rate: 6% (was 4%), +0.1% per quality (8% at 20). Alternative quality: 2.5%
  increased Magnitude of Poison on non-Poisoned targets per quality [S-0002].
- Cap by gem level (client data): 296 (L4), 1,980 (L10), 22,886 (L20),
  23,858 (L21), 25,868 (L22), 29,481 (L23), 33,951 (L24), 39,480 (L25) [S-0002].
- Release (1.0 client data and text): nova, 1.8 m base radius, up to 600%
  more area at full (linear in fill %; about 4.7 m at full), Physical damage
  equal to the store, always poisons, 80% less stun buildup. Skill types are
  still Physical and Chaos [S-0002].
- The nova's poison is Necrotic: no poison-limit slot, cannot be Spread
  [S-0002, S-0001].
- No cost to release (was 0 Mana) [S-0002].

## What scales it in 1.0

| Lever | Effect |
|---|---|
| Gem level (+level to all / Chaos / Plague Bearer skills, Prism of Belief, Chaos Mastery) | Raises the cap. Not Spell, so "+Chaos Spell Skills" does nothing. |
| Your other poisons' damage per second | Faster filling. |
| Poison duration | Does not fill faster; keeps poisons contributing longer. Lengthens the nova's own Necrotic Poison. |
| Damage modifiers, crit, gain-as-extra, conversion on the nova | Do nothing to the hit: "unscalable". |
| Enemy-side effects (armour, Armour Break, exposure, damage taken) | Apply (PoB applies enemy mitigation; likely). |
| Magnitude on the nova's own Necrotic Poison | **Disputed**, see Conflict below. PoB 0.27.0 applies it. |

[S-0002]

## Worked numbers (L20, 20 quality, full store)

- Hit: 22,886 Physical before mitigation.
- Necrotic Poison: 20% x 22,886 = 4,577 per second for 4 s = 18,309 per
  release, before Magnitude and duration modifiers.
- Fill time = 22,886 / (8% x your strongest poison DPS on the target). With
  115 poison DPS that is about 2,500 s; you need very large poison DPS to
  refill it in a fight.
- PoB 0.27.0 gives the same hit, poison and fill numbers [S-0002].
- Average nova DPS does not depend on the cap: a bigger store is released
  less often. In PoB it is about 0.08 x your best poison DPS x 0.2 x poison
  magnitude x "faster" rate x poison duration, plus the hit. Magnitude
  counts twice (faster fill and a bigger nova poison), and supports on the
  Plague Bearer gem such as Deadly Poison II count [S-0002].
- Example (a poison Monk file, PoB 0.27.0): magnitude x7.88, 5.3 s
  duration, fed by 44k poison DPS gives about 45k average Plague Bearer
  DPS, roughly as much again as the feeding skill's poison. If Magnitude does
  not apply to the nova's poison it is about 8.8k [S-0002].

## Conflict: does Magnitude scale the nova's poison?

- Yes (more likely): the text puts "unscalable" on the hit only, the client says
  Necrotic Poison "behaves identically to regular Poison", and PoB models it so.
- No: GGG's stated reason (the poison "has already been scaled once") applies to
  the nova's poison as well.
- No source settles it, so quote both numbers for any build that relies on it
  [S-0002].

## Before 1.0 (0.1 to 0.5.x)

Stored 4% (6% at 20 quality) of expected poison damage, credited in a lump
when each poison was applied; cap 15,257 at L20. The nova hit was scalable by
damage modifiers, so builds stacked gem levels, physical/chaos damage and
supports on it [S-0002].

## Pitfalls

- PoB 0.27.0 assumes one target, the single strongest poison skill as the
  only source and a full store each release; it ignores packs, several poison
  sources and partial releases [S-0002].
- PoB 0.25.0 had pre-1.0 values and calculated 0 damage [S-0002].
- Losing chance to poison from the tree and Poison I-III in 1.0 can cut the
  poisons that feed the store (mechanics/chance-to-poison) [S-0001, S-0002].

## Open questions

The Magnitude conflict above is open. The other two are "likely" until tested.

- In-game check (nova poison scaling): fill the store, release on a boss
  with no other poison on it, and record its life bar for the poison's length.
  Remove one "increased Magnitude of Poison" source,
  refill fully, release again. Slower life loss means Magnitude applies
  (expected); equal means "unscalable" covers the poison too.
- In-game check (storage feed): with a skill whose poisons exceed the limit,
  time a fill from empty to full with the limit at 1, then with Snakebite (+1
  limit). Faster with Snakebite means only applying poisons feed it (expected).
- In-game check (faster effects): time a fill with and without a "poisons
  deal damage faster" source; faster refill is expected.
