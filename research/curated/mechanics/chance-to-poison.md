---
id: mechanics/chance-to-poison
title: Chance to poison sources
summary: Every 1.0 source of chance to poison on hit (to 1.0.0c), its conditions, what 1.0 removed, and what Repulsion can use.
domain: mechanics
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0004, S-0001]
updated: 2026-12-22
reviewed: 2026-12-22 by Claude (separate session, not the owner)
---

## In short

1.0 left very few sources of chance to poison. The Poison I-III supports,
every tree small node, jewel mods and corrupted implicits are gone, and no
regular item affix, rune, soul core or charm grants it [S-0004]. What is left is a
handful of uniques, a bow Bloodmark, two conditional notables and skills that
poison by themselves. Checked against 1.0.0c (Atsak's Sight change). A skill
with no poison of its own, like Repulsion, gets 20-30% from gloves, or
20-30% more from Murkshaft if you wield a bow.

Labels: **confirmed** = 1.0 game text or data says so; **likely** = client
skill types and PoB 0.27.0 agree, not tested in game.

## Sources that work on any hit

| Source | Slot | Value | Condition | Label |
|---|---|---|---|---|
| Plaguefinger | gloves | 20-30% | none; also "Cannot inflict Elemental Ailments" | confirmed |
| Snakebite | gloves | 20-30% | none; +1 poison limit | confirmed |

All from [S-0004]. Both are gloves, so only one counts.

Icefang Orbit no longer has chance to poison: its 1.0 mods are 25-35%
increased Magnitude of Poison and chill-from-poison lines. Only pre-1.0 rings
that were never Divined keep the old 10-20% line (confirmed) [S-0004].

## Conditional sources

| Source | Where | Value | Condition | Label |
|---|---|---|---|---|
| Atsak's Sight | helmet | always | "Ambushing Hits inflict Poison": Hits of an Attack used from Stealth that breaks Stealth (1.0.0c) | confirmed |
| Apep's Supremacy | focus | 100% | Spell Damage hits only | confirmed |
| Murkshaft | quiver | 20-30% | "with Attacks"; quivers need a bow | confirmed |
| Splinter of Lorrata | weapon | always | hits with this weapon; poison is Necrotic | confirmed |
| Lycosidae | tower shield | poisons on block | as if 200 base Chaos damage; not on hit | confirmed |
| First Sting | tree notable | 50% | non-Poisoned targets; Oracle (Druid) only via The Unseen Path | confirmed |
| Bond of the Viper | tree notable, anointable | 10% | companions only | confirmed |
| "of Blood" Bloodmark | bow suffix, level 65 | always | "with Attacks"; Conquerors of Wraeclast Bloodmark (bows only) | confirmed |

All from [S-0004]. The "of Blood" mod is the one poe2db filed under the
"PrimordialAltar" domain; it is the Conquerors league Bloodmark pool
(crafting/desecration-and-forgemarks).

## Skills that poison by themselves

Plague Bearer and Serpent Bearer novas (100%, Necrotic), Toxic Domain and
Toxic Growth pustules (100%), Poison Spores' Toxic Pustule on Plant skills
(100%), Bursting Fen Toad (100%, also granted by Murkshaft), Viper Strike
(hits inflict poison), and Tame Beast companions with poison monster mods.
These apply only to that skill [S-0004].

## Conversions (need a base chance to Bleed)

- Malady support: the skill's base chance to Bleed becomes base chance to
  Poison [S-0004]. Bleed I-IV are also gone in 1.0, so few skills have a
  base Bleed chance to convert.
- The glove "of Ulaman" bleed/poison conversion suffixes (Fists of Stone
  desecrated pool) have spawn weight 0 in 1.0 client data: not obtainable
  (confirmed) [S-0004].
- "Increased chance to Poison" mods (Lightless, of Ulaman) only multiply an
  existing chance and all have spawn weight 0 in 1.0 [S-0004].

## Removed in 1.0

- Poison I (40%), II (60%), III (60%) supports: no longer obtainable.
- Passive tree: 13 small nodes (8-10% each) and Coated Knife lost chance to
  poison; First Sting and Bond of the Viper were cut back.
- Jewels (6-9%, radius 1%), unique jewel, Abyss jewels, corrupted weapon
  implicit (10-15%): weight 0 or absent from 1.0 mod lists.
- Icefang Orbit's 10-20% (see above); Atsak's Sight's crit poison (1.0.0c);
  the Toxic Quiver implicit's 20-30% with Attacks (now Magnitude of Poison).

From [S-0004] and [S-0001].

## What Repulsion can use

Repulsion's curse is a Spell that deals no damage. The damage comes from
**Repulsion Wave**: client types Attack, Hit, Triggered, UseGlobalStats,
NonWeaponAttack; Physical damage not based on your weapon, 6% base crit, no
poison chance of its own [S-0004].

| Source | Works on Repulsion Wave? | Label |
|---|---|---|
| Plaguefinger or Snakebite | yes, generic "on Hit" (PoB: 25% average) | confirmed wording; PoB agrees |
| Murkshaft (with a bow) | yes: the Wave is an Attack (PoB: 25% average) | likely |
| "of Blood" bow Bloodmark | yes, same "with Attacks" wording | likely |
| Splinter of Lorrata | no: a NonWeaponAttack is not a hit "with this weapon" (PoB: 0) | likely |
| Apep's Supremacy | no: Attack damage, not Spell Damage (PoB: 0) | likely |
| Atsak's Sight | no in practice: the Wave is triggered, not used from Stealth | likely |
| Icefang Orbit | no: line removed in 1.0 | confirmed |
| First Sting | no: Monk can't take The Unseen Path | confirmed |
| Malady | no: Repulsion has no base Bleed chance | likely |

Best gear case: Plaguefinger or Snakebite 30% plus Murkshaft 30% with a bow
add to 60% (PoB 0.27.0 sums them: 25% + 25% average = 50%; likely). A bow with
the "of Blood" Bloodmark makes it 100%. Without a bow: 30% [S-0004].

## Pitfalls

- Pre-1.0 guides and PoB builds assume Poison III, tree chance, Icefang's
  10-20% and Atsak's crit poison; all are gone.
- PoB's mod list has 30-60% chance to Poison lines for Silver Wolves Heirloom
  (was Domhan's Despair). GGG pulled that unique from 1.0 [S-0004].
- PoB 0.25.0 still has Poison I-III in its gem list; it does not mean you can
  get them.
- "with Spell Damage", "with Attacks", "with this weapon" and "Ambushing" are
  separate conditions; check which kind of hit your damaging skill is.

## Open questions

None open.

- In-game check (Murkshaft, Splinter on Repulsion Wave): equip only the item
  under test (Murkshaft needs a bow), curse a pack with Repulsion, trigger the
  Wave 20 times on fresh enemies and count poisoned targets. About 20-30%
  poisoned means the item applies; none means it does not. Expected: Murkshaft
  yes, Splinter no.
- In-game check (stacking two chance sources): Plaguefinger plus Murkshaft,
  same test over 50 Waves; near the sum of both rolls means they add
  (expected); near 1 − (1 − a)(1 − b) means separate rolls.
