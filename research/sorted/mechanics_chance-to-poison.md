---
id: S-0004
title: Chance to poison sources
summary: Where chance to poison on hit comes from in 1.0 (and what was removed), by source type, with conditions.
domain: mechanics
from: [R-0001, R-0004, R-0010, R-0011, R-0261, R-0262, R-0263, R-0090, R-0594]
game_version: 1.0.0
status: curated
---

## Claims

Removed or unobtainable in 1.0

- Poison I (40%), Poison II (60%) and Poison III (60%) supports can no longer
  be obtained; Bleed I-IV likewise. (1.0.0) [R-0010]
- Chance to Poison was removed from the passive tree, corrupted implicits and
  jewels. (1.0.0) [R-0001]
- The 1.0 tree lost 16 chance-to-poison node lines (13 smalls, Coated Knife);
  First Sting and Bond of the Viper kept reduced or conditional versions.
  (1.0.0) [R-0011]
- No regular, essence, desecrated, corrupted, socketable (rune, soul core,
  idol), bonded or league-craft mod on any item class grants chance to
  Poison; charms have none. (1.0.0, poe2db) [R-0010]
- Jewel "of Poisoning" (6-9%), its radius version, the unique jewel (3-5%),
  the Abyss unique (5-10%), "Lightless" and "of Ulaman" increased chance
  to Poison all have spawn weight 0. (1.0.0, poe2db) [R-0010]

Passive tree and ascendancy

- First Sting: 50% chance to Poison on Hit against non-Poisoned enemies;
  reachable only through Oracle's The Unseen Path (Druid). Not anointable.
  (1.0.0) [R-0010] [R-0011]
- Bond of the Viper: Companions have 10% chance to Poison on Hit; anointable.
  (1.0.0) [R-0010] [R-0011]
- No ascendancy node grants chance to Poison; Acolyte of Chayula has no
  poison stat. (1.0.0) [R-0010] [R-0011]

Uniques

- Plaguefinger gloves: (20-30)% chance to Poison on Hit; cannot inflict
  Elemental Ailments. (1.0.0) [R-0010]
- Snakebite gloves: (20-30)% chance to Poison on Hit, +1 Poison limit. (1.0.0) [R-0010]
- Atsak's Sight helmet: Critical Hits Poison the enemy; works with spell and
  Thorns crits. (1.0.0) [R-0010]
- Apep's Supremacy focus: 100% chance to Poison on Hit with Spell Damage. (1.0.0) [R-0010]
- Murkshaft quiver: (20-30)% chance to Poison on Hit with Attacks. (1.0.0) [R-0010]
- Splinter of Lorrata: Always Poison on Hit with this weapon (local), Necrotic. (1.0.0) [R-0010] [R-0004]
- Lycosidae tower shield: blocking poisons the attacker as though dealing 200
  base Chaos damage. (1.0.0) [R-0010]
- No newly named 1.0 unique showed chance to Poison as of 2026-12-12. (1.0.0) [R-0010]

Skill-local and conversions

- Skills with their own poison chance: Plague Bearer and Serpent Bearer
  novas (100%, Necrotic), Toxic Domain and Toxic Growth pustules (100%),
  Poison Spores' Toxic Pustule (100%, Plant skills), Bursting Fen Toad (100%),
  Viper Strike (Hits inflict Poison). (1.0.0) [R-0010]
- Malady converts a skill's base chance to Bleed into base chance to Poison.
  poe2db's glove "Cultivated / Stonefists Conversion" table lists a mod with
  the same effect for all skills; how it is obtained is unclear. (1.0.0) [R-0010]
- A "PrimordialAltar" bow suffix "Always Poison on Hit" has weight 1. (1.0.0) [R-0010]

Added 2026-12-21 (1.0.0, after 1.0.0c)

- Icefang Orbit's current mod list has no chance to Poison; it now has (25-35)% increased
  Magnitude of Poison and two chill-from-poisoned lines. (1.0.0) [R-0262]. PoB 0.27.0's Icefang
  Orbit gives Repulsion Wave no poison chance. [R-0263]. The client still has an unused
  `UniqueBaseChanceToPoison3` (10-20%) mod; the client does not say which unique uses it. [R-0261]
  The 1.0 note quoted in D-uniques adds "Existing items can be updated to the new Poison Magnitude
  value with a Divine Orb", so only pre-1.0 (legacy) rings can still carry the old line. [R-0004]
- Atsak's Sight now reads "Ambushing Hits inflict Poison" (no crit line). Ambushing = a Hit from an
  Attack used while in Stealth that breaks Stealth. (1.0.0c) [R-0262, R-0261]
- Repulsion Wave client types: Attack, Hit, Area, Triggered, Physical, UseGlobalStats,
  NonWeaponAttack. (1.0.0) [R-0261]. PoB 0.27.0 treats NonWeaponAttack as Attack and gives the
  Wave poison chance from Plaguefinger (generic) and Murkshaft ("with Attacks", bow equipped), but
  none from Splinter of Lorrata ("with this weapon") or Apep's Supremacy. Plaguefinger plus
  Murkshaft add (25 + 25 = 50 average in PoB). (1.0.0) [R-0263]
- Murkshaft 1.0: "(20—30)% chance to Poison on Hit with Attacks", bow only. Splinter of Lorrata:
  "Always Poison on Hit with this weapon", "Poison inflicted with this weapon is Necrotic". (1.0.0) [R-0262]
- "PrimordialAltar" / domain 30 mod `ConquerorsBowPoisonOnHit1` "of Blood" is a Conquerors of
  Wraeclast Bloodmarked suffix: "Always Poison on Hit with Attacks", level 65, bows only, tag
  conquerors_karui_mod. (1.0.0) [R-0261, R-0263]
- The bleed/poison chance conversion "of Ulaman" mods are Fists of Stone (hand wraps) desecrated
  suffixes with spawn weight 0 for every tag in the client. (1.0.0) [R-0261, R-0262]
- The Toxic Quiver implicit is now (15-25)% increased Magnitude of Poison; it was (20-30)% chance to
  Poison on Hit with Attacks. (1.0.0) [R-0090]
- PoB's client mod list still has 30-60% chance to Poison with Attacks on `UniqueDomhan...` mods. That is
  Silver Wolves Heirloom (was Domhan's Despair), which GGG pulled from 1.0. (1.0.0) [R-0594, R-0090]

Repulsion

- Repulsion's curse is a Spell that deals no damage; Repulsion Wave deals
  Physical Attack damage not based on weapon damage, 6% base crit, and has no
  chance to Poison of its own. (1.0.0) [R-0010]

## Conflicts

- Icefang Orbit: patch-note mirrors say it "No longer has 10-20% chance to
  Poison on Hit" [R-0004] vs the poe2db 1.0 page on 2026-12-12 showing "(10—20)%
  chance to Poison on Hit" [R-0010]. poe2db on 2026-12-21 no longer shows it [R-0262].

## Gaps

- "with Attacks" / "with this weapon" on Repulsion Wave: client types and PoB agree (yes / no);
  not tested in game.
- Stats of 1.0 uniques poe2db listed without mods on 2026-12-12: data/uniques (R-0048) and PoB
  0.27.0 now carry 1.0 uniques; PoB 0.27.0 has no other unique granting Repulsion Wave poison chance
  among those tested (only the sources listed above were run).
