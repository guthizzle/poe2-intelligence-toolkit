---
id: mechanics/mitigation
title: Enemy mitigation: resistances, penetration, exposure, armour, damage taken
summary: Resist, penetration, exposure, armour, armour break and damage taken on hits vs skill DoT vs ailments, 1.0.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0028, S-0023, S-0217]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

After the hit sum (`mechanics/damage-calculation`), each damage type is
multiplied by `(1 - resistance) x (1 + increased damage taken) x more damage
taken`; physical uses armour instead of resistance. **Penetration and armour
break only work on hits.** **Exposure, resistance curses and damage-taken
debuffs (shock) also lower ailment and DoT damage**, because they change the
target, not the hit [S-0028].

## How it works

- **Resistances**: fire, cold, lightning, chaos; monsters' base maximum is
  75%. Negative resistance increases damage taken [S-0028].
- **Penetration**: on hits only, the resistance counts as lower by the
  amount, but not below 0% by default. Against 0% or negative resistance it
  does nothing (PoB: `max(resist - pen, 0)` only when resist > 0) [S-0028].
- **Ignore resistance**: the target's resistance has no effect at all [S-0028].
- **Exposure**: a debuff, -30% to the element's resistance for 4 s by
  default (sources can override), 15%/30%/50% less effect on Magic/Rare/Unique
  monsters. Only the strongest exposure per element applies (debuffs of one
  type don't stack) [S-0028]. Each source uses -30% unless its own text gives
  a number (1.0 patch note: "-30% ... if not otherwise specified") [S-0217].
- **Exposure sources with their own number (1.0)**: The Whispering Ice
  -50 to -60% elemental; Primal Strikes final strike -50%; Frost Bomb -30%
  +2% per pulse up to -50%, 8 s; Oil Grenade / Oil Barrage oil -30% (quality
  adds up to 10% / 5%); Subjugation banner 2% per 1000 armour up to 50%.
  Duration only (still -30%): Fire/Lightning/Cold Exposure supports 8 s on
  Ignite/Shock/Freeze, Exposing Cry 5 s, Window to Paradise 4 s. Everything
  else is -30%/4 s: Candlemaker's Incinerate, Shattering Concoction, Molten
  Blast quality, Ruzhan, Fury of the King and Shaman presence, Saitha's
  Spear, Rune of Nobility, Wylund's Stake, Blessed Bonds, Sapphire jewel
  suffix, Oil. Raise it with "additional 5%" (Stripped Defences) or
  increased Exposure Effect (Potent Exposure 30%, anoints 40%) [S-0217].
- **Damage taken**: increased damage taken effects add together (Shock 20%,
  Intimidate 10%, Withered 5% DoT taken per stack up to 10); more/less
  multiply [S-0028].
- **Armour (physical hits)**: monster DR% = `armour / (armour + 10 x damage)`,
  capped at 75% for monsters (90% for players). Bigger hits are reduced less
  [S-0028].
- **Armour Break**: lowers armour; at 0 the target is Fully Broken for 15 s
  (4 s on players) and non-players take 25% increased physical hit damage.
  Players break 3x armour vs Normal, 2x vs Magic. Breaking below 0 gives
  negative armour (more physical hit damage), capped by base armour [S-0028].

## Hit vs damage over time

| Effect | Hits | Skill DoT | Damaging ailments |
|---|---|---|---|
| Resistance, exposure, resist curses | yes | yes | yes |
| Penetration | yes | no | no |
| Armour, armour break | yes (physical) | no | no |
| Increased/more damage taken (Shock) | yes | yes | yes |
| Damage over time taken (Withered) | no | yes | yes |

Sources: [S-0028]. Physical skill DoT is reduced only by flat physical damage
reduction, not armour (PoB) [S-0028].

## Worked example (arithmetic)

Boss at 75% fire resistance. Hit with 30% penetration: `1 - 0.45 = 0.55`.
Exposure (-30%, 50% less on Unique = -15%): resist 60%, with penetration 30%
-> 0.70 multiplier; the ignite from it gets only the exposure: `1 - 0.60 =
0.40`. Shocked (20% taken) multiplies both by 1.2.

## Where PoB differs or assumes

- PoB's exposure config value is 20, the pre-1.0 value; game text says the
  default is now -30% (`mechanics/resistances`) [S-0028] [S-0023].
  Check PoB exposure numbers by hand.
- PoB clamps enemy resistance between -200% and 90% [S-0028].

## See also

- `mechanics/resistances` and `mechanics/armour`: the same rules from the
  defender's side (your resistances, campaign penalty, your armour).

## Pitfalls

- Stacking penetration does nothing once the target is at 0% or below; lower
  the resistance (exposure, curses) instead.
- Bleed, ignite and poison builds gain nothing from penetration.

## Open questions

None open. Exposure magnitude is per source: -30% unless the source states
a number (confirmed: 1.0 patch note, glossary, source texts) [S-0217].
