---
id: mechanics/bleed
title: Bleeding
summary: Bleed in 1.0: needs chance; 30% of pre-mitigation phys hit per second; 8 s; x2 vs moving or aggravated.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0029, S-0028, S-0001, S-0215]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Bleeding is a physical damage-over-time ailment. It needs an explicit chance
to bleed (physical damage alone never bleeds). It deals 30% of the hit's
pre-mitigation physical damage per second for 8 s on monsters (5 s on
players), with 100% extra damage while the target moves or if the bleed is
Aggravated. It bypasses energy shield and is not affected by modifiers to
damage you deal [S-0029].

## How it works

- **Chance**: flat chance from sources, `base x (1 + increased) x more`,
  capped at 100%; Ailment Application modifiers apply to bleed chance
  [S-0029]. Every 1.0 source: `mechanics/bleed-sources`.
- **Magnitude**: 30% of pre-mitigation physical hit damage per second (game
  constant 1800% per minute), times increased/more Bleeding Magnitude
  [S-0029].
- **Moving / Aggravated**: x2 damage. An aggravated bleed acts as if the
  target is always moving and stays aggravated until it expires; aggravating
  effects hit every bleed currently on the target unless stated [S-0029].
- **Bloodstained**: after 6 s total bleeding the enemy gains Bloodstained;
  builds 100% faster if moving or aggravated [S-0029].
- **One bleed counts** by default. The client stat "You can inflict
  Bleeding on an Enemy up to {0} times" exists, but no 1.0 item, passive or
  skill grants it; PoB also counts one [S-0029] [S-0215].
- **Mitigation**: bleed is physical DoT. Armour and Armour Break do not apply
  (hit-only); shock, other damage-taken debuffs and damage-over-time taken
  do [S-0028].

## Numbers

| Item | Value |
|---|---|
| Base magnitude | 30% of hit physical per second |
| Duration | 8 s on non-players, 5 s on players |
| Moving or aggravated | +100% extra damage |
| Bloodstained | after 6 s of bleeding |

From [S-0029].

## Worked example (arithmetic)

Hit 5,000 physical before armour. Bleed = 1,500/s, x2 aggravated = 3,000/s,
24,000 over 8 s. The hit itself may lose half to armour; the bleed does not.

## Where PoB differs or assumes

- PoB counts one bleed and, with many applications, assumes the strongest
  roll is kept [S-0029].

## Pitfalls

- Pre-1.0 guides that take bleed chance from the passive tree are outdated:
  1.0 removed passive tree bleed sources (`mechanics/poison`, S-0001).
- Bleed ignores armour on the target, but armour break bonuses also do
  nothing for it.

## Open questions

None open. Stack limit is 1 (likely: client stat wording, no 1.0 source of
extra bleeds, PoB) [S-0215].

- In-game check: bleed a stationary dummy with a big hit, then a small one;
  with a limit of 1 the bleed DPS shown stays at the big bleed's value.
