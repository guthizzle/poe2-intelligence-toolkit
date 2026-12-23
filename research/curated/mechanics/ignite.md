---
id: mechanics/ignite
title: Ignite and Flammability
summary: Ignite in 1.0: 20% of hit fire damage per second for 5 s; chance from stacking Flammability; aggravate, compound.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0029, S-0028, S-0215]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Ignite is a fire damage-over-time ailment lasting 5 s. It deals 20% of the
igniting hit's fire damage per second, using the hit's final damage before
the target's mitigation, and is **not** affected by modifiers to damage you
deal; scale it through hit damage, ignite magnitude, duration and "faster"
effects. The chance to ignite comes from **Flammability** stacked on the
target [S-0029].

## How it works

- **Magnitude**: 20% of the hit's fire damage per second (game constant
  1200% per minute), times increased/more Ignite Magnitude [S-0029].
- **Flammability**: each fire hit adds flammability equal to 1% chance to
  ignite per 5% of the target's ailment threshold dealt as fire. It is added
  before that hit's own ignite roll, instances stack up to 100%, each lasts
  8 s. Increased chance to inflict ailments raises flammability magnitude
  [S-0029].
- **Non-hit ignites** (Ignited Ground) add flammability but never roll; they
  ignite once total flammability reaches 50% [S-0029]. See
  `mechanics/ignited-ground` where present.
- **One ignite counts**: a target holds one of your ignites. The client
  stat "You can inflict an additional Ignite on an Enemy" exists, but no 1.0
  item, passive or skill grants it; PoB also counts one [S-0029] [S-0215].
- **Aggravated ignite** deals 100% extra damage until it expires; each
  ignite is aggravated independently [S-0029].
- **Compounding ignite** (skills that say so): re-igniting with the same use
  removes the old ignite and multiplies the new one's magnitude by the number
  compounded [S-0029].
- **Mitigation**: fire resistance, exposure, shock and damage-over-time-taken
  apply; penetration does not [S-0028].

## Numbers

| Item | Value |
|---|---|
| Base magnitude | 20% of hit fire damage per second |
| Base duration | 5 s |
| Flammability | 1% per 5% of ailment threshold; 8 s (4 s on players) |
| Non-hit ignite trigger | 50% total flammability |

From [S-0029].

## Worked example (arithmetic)

Hit deals 10,000 fire before mitigation (after crit). Ignite = 2,000/s x 5 s
= 10,000 total. 50% increased ignite magnitude -> 3,000/s. Against 40%
effective fire resistance and shock: `3,000 x 0.6 x 1.2 = 2,160/s`.

## Where PoB differs or assumes

- PoB adds flammability from other hits within 8 s using your hit rate, and
  averages damage across crit and non-crit; real fights vary [S-0029].
- With many applications PoB assumes the strongest roll is kept and shifts
  the expected roll upward [S-0029].

## Pitfalls

- "Increased fire damage" helps ignite only through the hit.
- Fire converted to another type stops igniting (`mechanics/damage-calculation`).
- Penetration does not raise ignite damage; exposure does.

## Open questions

None open. Stack limit is 1 (likely: client stat wording, no 1.0 source of
extra ignites, PoB) [S-0215].

- In-game check: ignite a target dummy with a big fire hit, then with a
  much smaller one. If the limit is 1, the dummy's ignite DPS stays at the
  big ignite's value (strongest kept) and does not add the small one.
