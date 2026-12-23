---
id: S-0027
title: Hit damage calculation (increased, more, added, conversion, gain, crit)
summary: Order of the hit damage sum: base, added, conversion, gain, increased vs more by final type, crit, lucky.
domain: mechanics
from: [R-0060, R-0063]
game_version: 1.0.0
status: curated
---

## Claims

- Damage types are Physical, Fire, Cold, Lightning, Chaos; Fire, Cold and Lightning are elemental (1.0.0) [R-0063].
- PoB adds all matching "increased/reduced" mods into one sum and multiplies the base by (1 + sum/100) (1.0.0) [R-0060].
- PoB multiplies every matching "more/less" mod separately, (1 + v/100) each, then rounds the product of one mod store to 2 decimals (1.0.0) [R-0060].
- PoB hit base = (weapon or skill base + added damage x added-damage multiplier) x the gem level's base multiplier (the attack's "% of base damage") (1.0.0) [R-0060].
- Conversion makes damage deal the new type, scale only with the new type's modifiers and cause the new type's ailments; skill conversion first, then all other sources; damage over time cannot be converted (1.0.0) [R-0063].
- PoB converts in type order Physical, Lightning, Cold, Fire, Chaos; total over 100% from one stage is scaled down to 100%; global conversion also applies to damage the skill already converted; each final share is rounded to a whole percent (1.0.0) [R-0060].
- Damage gained as extra X is taken from the source's value before modifiers and scales only with modifiers to X (unless the same type); same two-step order as conversion; damage over time cannot gain damage (1.0.0) [R-0063] [R-0060].
- PoB applies increased/more for a type to its summed base (own unconverted + converted in + gained), using `Damage`, `<Type>Damage` and `ElementalDamage` (elemental types) mods only; modifiers of the source type do not carry over (1.0.0) [R-0060].
- Critical hits deal +100% extra damage by default (player characterConstants base_critical_hit_damage_bonus 100); monsters 30; player minions 100 (30 + 70) (1.0.0) [R-0063] [R-0060].
- Crit damage bonus in PoB = (sum of flat "+X% to critical damage bonus") x (1 + increased/100) x more; crit multiplier = 1 + bonus (1.0.0) [R-0060].
- Attacks use the weapon's base crit chance; spells use the skill's; most crit chance mods are increased (7% base + 100% increased = 14%) (1.0.0) [R-0063].
- PoB crit chance = (base + flat added base) x (1 + inc/100) x more + enemy "Critical Weakness"-style flat, rounded to 0.01%, capped at 100% (1.0.0) [R-0060].
- Critical Weakness: +1% to total crit chance per stack against the target, up to 10, 8 s each (1.0.0) [R-0063].
- PoB multiplies crit chance by the hit chance, modelling a second accuracy roll on crits; the cited source is a PoE1 forum post (1.0.0) [R-0060].
- Lucky: rolled twice, better result used; PoB lucky hit average = min/3 + 2max/3 (1.0.0) [R-0063] [R-0060].
- PoB double damage adds chance/100 to a multiplier, triple adds 2 x chance/100, triple overrides double, chances capped at 100% (1.0.0) [R-0060].
- Damaging ailments from a hit calculate their damage from that hit and do not get damage modifiers applied to them; raising hit damage raises them (1.0.0) [R-0063].

## Conflicts

- None between sources. The crit accuracy re-roll in PoB has no PoE2 game-text support (only a PoE1 forum post); unverified for PoE2.

## Gaps

- Whether the game rounds "more" products to 2 decimals as PoB does.
- Added-damage effectiveness for spells (how flat added spell damage scales per skill) not captured.
