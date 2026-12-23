---
id: S-0026
title: Charges, Infusions and Remnants
summary: Base charge rules, Infusion limits and 1.0 changes, Remnant support gems and the gems that make or eat them.
domain: mechanics
from: [R-0057, R-0059]
game_version: 1.0.0
status: curated
---

Labels: [T] game text or client data, [I] inference.

## Claims

### Charges

- [T] Charges "do not grant any inherent benefits, but can be consumed to fuel
  many skills and other effects"; last 15 s by default, refreshed on gaining
  another of the same type; three types (Endurance, Frenzy, Power); 3 of each
  by default. (1.0.0) [R-0059]
- [T] Client constants: max_power/frenzy/endurance_charges = 3. [R-0057]
- [T] Meta text: "Socketed Skills cannot consume Charges" exists as a meta-gem
  stat. [R-0057]
- [T] 1.0: objects that use your skills (totems) use your skill's cooldown and
  "can also consume your charges or infusions for those skills". [R-0059]
- [T] Gem text (D-skill-gems-1_0, PoB 0.27.0): Charge Regulation consumes one
  of each charge every 10 s for buffs; Perpetual Charge 25% chance not to
  remove charges "but still count as consuming them"; Charged Sparks: gaining a
  Power Charge makes the next 3 spell casts trigger Spark; Power Siphon grants
  Power Charges on cull; Pinnacle of Power consumes all Power Charges, usable
  only at maximum. [R-0057]
- [T] Lingering Illusion: copies destroyed by an enemy drop a Remnant that
  grants a Power Charge. [R-0059]

### Infusions

- [T] Spells use Infusions by consuming them for an extra effect, e.g. Candlemaker's
  Incinerate "Consumes a Fire Infusion if possible to gain massively increased
  Range and apply Exposure". (1.0.0) [R-0059]
- [T] Client constants: BaseMaximumInfusionCount 3, BaseInfusionDurationMs
  20000 (20 s), InfusionRemnantBaseDuration 12000 (12 s). [R-0057]
- [T] 1.0: Living Bomb, Frost Bomb and Orb of Storms Infusions are collected
  automatically from any distance; 1.0.0C: those disappear if you move very far
  away; picking one up at max Infusions no longer resets the buff timer, and
  the Remnant stays. Ice Nova 20% chance not to consume (was 40%). Fire
  Infusion grants 100% more Damage to Firestorm. [R-0059]
- [T] Siphon Elements (30 Spirit): 5% chance per Power to spawn a Cold Remnant
  on Freeze; 5% for Fire on Igniting a non-Ignited target; 5% for Lightning on
  Shocking a non-Shocked target. Snakepit: 5-10% chance not to remove Elemental
  Infusions. [R-0057, R-0059]

### Remnants

- [T] Remnants are collected ("Picking up a Mana Remnant grants you Mana";
  "Remnants can be collected from 38% further away"). [R-0057]
- [T] Remnant supports: Abundant Remnants I/II 25%/35% chance for an
  additional Remnant; Remnant Potency 25% increased effect; Remnant Resonance
  40% increased effect but effects occur 5 s after collection; Harmonic
  Remnants collect from further away; Selfless Remnants give the effect to
  allies in your Presence instead. [R-0057]
- [T] Mana Remnants (30 Spirit): a Remnant on crit vs a target with an
  Elemental Ailment (at most once per 2 s) and 25% on killing an ailing enemy;
  281 Mana each at gem 20; last 8 s. [R-0057]

## Conflicts

- None found.

## Gaps

- Whether meta-triggered spells consume Infusions or charges (no text seen).
- Remnant keyword definition text (poe2db page shows no definition).
