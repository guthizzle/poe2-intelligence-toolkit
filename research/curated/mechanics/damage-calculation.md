---
id: mechanics/damage-calculation
title: Hit damage calculation
summary: 1.0 hit sum order: base, added (no effectiveness stat), conversion, gain, increased vs more, crit (attack re-roll).
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0027, S-0222]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

A hit is built in this order: base damage (weapon for attacks, skill for
spells) plus added damage, times the skill's "% of base" multiplier; then
conversion, then "gain as extra", which copies what conversion left (so
converting damage away also shrinks any gain based on it); then for each
final damage type, all its **increased** modifiers are added into one
multiplier and every **more** modifier multiplies separately; then crit,
then enemy mitigation (`mechanics/mitigation`). Converted or gained damage
uses only the final type's modifiers [S-0027].

## How it works

1. **Base + added.** `(base + added x added-damage multiplier) x base multiplier`.
   The base multiplier is the gem's per-level "Attack damage: X% of base"
   (e.g. 0.6 = 60%) [S-0027]. There is no per-gem "added damage
   effectiveness" in 1.0: no skill carries such a stat, so the added-damage
   multiplier is 1 and flat added damage counts in full, times the base
   multiplier (only Concoctions show an "Added Attack Damage effectiveness")
   [S-0222]. Spells get no flat added damage from gear in 1.0: no "Adds X to
   Y Damage to Spells" mod can roll and no unique has one [S-0222].
2. **Conversion.** Skill conversion first, then every other source. Converted
   damage *is* the new type: it scales with the new type's modifiers only and
   inflicts the new type's ailments (fire converted to lightning shocks, does
   not ignite) [S-0027].
3. **Gain as extra X.** Taken from the source's value before modifiers, added
   on top, scales only with modifiers to X. Same two-step order as conversion
   [S-0027].
4. **Increased vs more**, per final type, over `Damage`, `<Type> Damage` and
   (for fire, cold, lightning) `Elemental Damage` modifiers:
   `damage = base x (1 + sum of increased/100) x product of (1 + more/100)` [S-0027].
5. **Crit.** Chance = base crit (weapon or skill) plus flat base additions,
   times increased and more, plus flat "to total" chance (Critical Weakness),
   capped at 100%. For **attacks** a crit most likely needs a second hit
   roll (same chance to hit), else it lands as a normal hit, so effective
   attack crit chance = crit chance x chance to hit; spells never roll
   accuracy, so this never touches them [S-0222]. A crit multiplies the hit by `1 + bonus`, bonus = +100%
   by default for players, scaled by increased/more crit damage bonus [S-0027].
6. **Double/triple damage, lucky.** Chance to deal double damage averages to
   `x (1 + chance)`; triple overrides double; lucky rolls twice, keeps the
   better [S-0027].

Damage over time is not converted and gains nothing from "gain as extra"
[S-0027].

## Numbers

| Item | Value |
|---|---|
| Player base crit damage bonus | +100% |
| Player minion crit damage bonus | +100% (30 monster + 70 minion) |
| Monster crit damage bonus | +30% |
| Crit chance cap | 100% |
| Conversion order (PoB) | Physical, Lightning, Cold, Fire, Chaos |

All from [S-0027].

## Worked example (arithmetic, not a game test)

Spell base 100 fire. 50% + 30% increased fire, 40% more, 20% more:
`100 x 1.8 x 1.4 x 1.2 = 302.4`. A third "+50% increased" adds 0.5 to 1.8
(+28%); a third "50% more" multiplies everything by 1.5. Increased loses
value as the sum grows; each more is always its full size.

Gain 20% of damage as extra cold: `20` cold from the 100 base, scaled by cold
and elemental modifiers only, not the fire ones.

## Where PoB differs or assumes

- PoB rounds the product of more modifiers from one source store to 2
  decimals. No source says the game does; the game's tooltip is known to
  keep decimals in base damage where PoB rounded (243.4, not 243). Best
  answer: the game does not round more products to 2 decimals; PoB's
  rounding moves each store's product by up to 0.005 (0.5% at x1)
  (unverified) [S-0222].
- PoB rounds each final conversion share to a whole percent and scales a
  stage over 100% down to 100% [S-0027].
- PoB multiplies attack crit chance by hit chance (a second accuracy roll on
  crits), citing a PoE1 staff post. PoE2 guides (Mobalytics, Dec 2026) say
  the same, but no PoE2 developer statement or test exists: **likely**
  [S-0222].

## Pitfalls

- "Increased fire damage" does nothing for fire you converted *away*, and
  "increased physical damage" does nothing for physical gained as fire.
- Ailments are computed from the finished hit, so hit modifiers (increased,
  more, crit) raise them; generic damage modifiers are not applied again to
  the ailment (`mechanics/ignite`, `mechanics/bleed`, `mechanics/poison`).
- Mitigation (resist, armour, penetration) comes after this page.

## Open questions

None open.

- In-game check (crit re-roll, attacks): bow attack supported by Cast on
  Critical, on monsters whose whole Ailment Threshold one crit exceeds: only
  then is the Energy per crit fixed (capped at Monster Power,
  mechanics/meta-gems-energy) and its bar a crit counter,
  about 50% crit chance, vs one monster type at more than 9 m (accuracy
  penalty) so chance to hit is near 50%. Count
  attacks that hit and crits over 200 attacks. Crits / hits near 25% = the
  second roll exists; near 50% = it doesn't.
- In-game check (more rounding): read a spell's tooltip damage with Spell
  Cascade (30% less) alone, then with a second more/less support whose
  product is not a round 2-decimal number (e.g. 15% more: 0.7 x 1.15 =
  0.805). Tooltip = base x 0.805 means no rounding; base x 0.81 (or 0.80)
  means PoB-style rounding. Use a base of 1000+ so the 0.6% shows.
