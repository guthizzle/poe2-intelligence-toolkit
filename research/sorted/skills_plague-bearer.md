---
id: S-0002
title: Plague Bearer
summary: Plague Bearer storage, nova and scaling before and after the 1.0.0 rework; 1.0 client data; PoB 0.27.0 model checked.
domain: skills
from: [R-0001, R-0002, R-0003, R-0260, R-0261, R-0262, R-0351, R-0594]
game_version: 1.0.0
status: curated
---

Labels from R-0003 are kept: [C] confirmed (official or game data), [Cm]
community, [I] inference.

## Claims: identity (unchanged across versions unless noted)

- Dexterity skill gem, Tier 4, max level 20; Persistent buff reserving 30
  Spirit at every level. Tags: Buff, Persistent, AoE, Physical, Chaos, Nova. (pre-1.0) [R-0002] [C]
- Two granted effects: `PlagueBearerPlayer` (buff that stores) and
  `PlagueBearerNovaPlayer` (the release, originally named Plague Nova). (pre-1.0) [R-0002, R-0003] [C]
- Using the skill releases a nova dealing Physical damage equal to the stored
  amount; it always Poisons on hit, has 80% less Stun buildup, radius 1.8 m. (pre-1.0) [R-0002, R-0003] [C]
- Nova area grows linearly: 6% more area per 1% of the store filled, up to
  600% more at full. (pre-1.0) [R-0002, R-0003] [C]
- 600% more area is about 2.65x radius if PoE2 uses the square-root rule. [R-0003] [I]
- The nova's own poisons are not stored. (pre-1.0) [R-0002, R-0003] [C]
- Cost: "0 Mana" before 1.0, "no Cost" in 1.0.0. [R-0001, R-0003] [C]
- Not a Spell: "+X to Chaos Spell Skills" does not raise its level; gem
  level and +level sources scale it strongly. [R-0003] [Cm]
- Supports can be socketed with the nova by skill type (Damage, Area, Chaos);
  0.3.0 explicitly kept supports working for Plague Bearer's manual part. [R-0003] [C]

## Claims: before 1.0 (0.1 to 0.5.x)

- Stored 4% of "Expected Poison damage" (+0.1% per quality, so 6% at 20q), up
  to a cap by gem level: 43 (L1), 197 (L4), 1320 (L10), 15257 (L20),
  17245 (L22), 19654 (L23), 26320 (L25), 54716 (L40). [R-0002, R-0003] [C]
- Credit was a lump sum when a poison was applied (expected full-duration
  damage), pre-mitigation; packs filled it fast, poison duration sped filling. [R-0003] [Cm/I]
- The nova's damage was scalable (implied by 1.0 calling it "now unscalable");
  which modifiers applied was never published. [R-0003] [C by implication]
- Version history: 0.2.0 cap 158-14989 -> 197-15257 (L4-20); 0.2.0g nova
  made area damage; 0.3.0 support rule exception; 0.4.0b Astral Projection fix;
  0.5.x no changes. [R-0003] [C]

## Claims: 1.0.0

- Official note: "Now stores Poison over time based on the magnitudes of the
  Poisons you have inflicted which are affecting their targets. Damage dealt by
  Plague Bearer is now unscalable, since it is calculated from the Damage of
  Poisons, which has already been scaled once. Now stores 6% of Expected Poison
  Damage (previously 4%), up to 296-22886 at gem levels 4-20 (previously
  197-15257). Now inflicts Necrotic Poison." [R-0003] [C]
- Storage now accrues over time from live poisons' magnitude (damage per
  second); poisons on dead monsters stop contributing; duration no longer
  speeds filling, only extends it. [R-0003] [I]
- Cap and rate both rose x1.5, so fill speed relative to the cap is unchanged.
  Extrapolated L22 about 25868, L23 about 29481 (unpublished). [R-0003] [I]
- The nova's hit is the stored amount: damage modifiers, gain-as-extra and
  conversion no longer apply. [R-0003] [I]
- Enemy-side effects (armour, Armour Break, exposure, damage taken) probably
  still apply, by PoE1 precedent and PoE2 ailment rules. [R-0003] [I]
- The nova's poison is Necrotic: outside the poison limit and cannot be Spread
  (so Herald of Plague will not spread it). [R-0003] [C/Cm]

## Claims: 1.0.0 client data and game text (added 2026-12-21)

- Gem text: "Stores 6% of damage per second of Poisons, up to (296—22886)"; "Deals unscalable
  Physical damage equal to the stored Poison"; nova "100% chance to Poison on Hit", "Poison
  inflicted is Necrotic", "80% less Stun buildup", radius 1.8 m, "up to 600% more Area of Effect". (1.0.0) [R-0262] [C]
- Client stat sets match: storage 6, nova radius 18, 6% more area per 1% stored, -80% stun, 100%
  poison chance, `active_skill_poisons_are_not_stored_by_plague_bearer`,
  `poisons_you_inflict_can_stack_infintely` (Necrotic). Nova skill types still include Physical and
  Chaos; the hit is Physical. (1.0.0) [R-0261, R-0260] [C]
- Quality: +0.1% stored per quality (8% at 20q). Alternative quality: 2.5% increased Magnitude of
  Poison on non-Poisoned targets per quality (50% at 20q). (1.0.0) [R-0261, R-0262] [C]
- Cap above 20: L21 23858, L22 25868, L23 29481, L24 33951, L25 39480, L30 50388, L40 82074. (1.0.0) [R-0261, R-0260] [C]
- Client keyword: Necrotic Poison "behaves identically to regular Poison" apart from the limit and
  Spread; Poison magnitude is 20% of pre-mitigation Physical and Chaos hit damage per second and "is
  not further affected by any modifiers to the damage you deal". No keyword defines "unscalable". (1.0.0) [R-0261] [C]
- Client has a stat `plague_bearer_nova_poison_damage_+%`, but no mod, passive or gem uses it. (1.0.0) [R-0261] [C]

## Claims: PoB 0.27.0 (added 2026-12-21)

- PoB 0.27.0 models Plague Bearer: storage/s = strongest single poison source's unmitigated poison
  DPS x 6% (+quality); the nova hits for the full cap as unscalable Physical (no damage or crit
  multipliers; enemy mitigation applies); the nova's Necrotic Poison takes Magnitude and duration
  modifiers; area +600% (full store assumed). (1.0.0) [R-0260] [C for PoB's model, not game behaviour]
- Headless run at L20/20q with Gas Arrow (poison DPS 114.45): storage 9.156/s, 2499.6 s to fill,
  hit 22886 (22107 after default enemy armour), Necrotic Poison 18308.8 per release over 4 s,
  radius 4.7 m. A hand calculation (20%/s x 22886 x 4 s; 1.8 m x sqrt 7) gives the same numbers. (1.0.0) [R-0260] [C]
- +100% Poison Magnitude quadruples nova poison DPS in PoB (x2 refill, x2 on the nova's poison);
  +100% Poison Duration doubles the nova poison's damage but not storage; "more Damage" leaves the
  nova hit unchanged. (1.0.0) [R-0260]

- Supports on the Plague Bearer gem count for the nova's poison in PoB: removing Deadly Poison II
  halves it (magnitude 7.88 -> 3.94). A higher cap (Chaos Mastery, +1 level) does not change average
  nova DPS, because releases get rarer by the same factor: average poison DPS ~ 0.08 x feeder poison
  DPS x 0.2 x magnitude x rate x duration. (1.0.0) [R-0351]
- A poison Monk file re-scored: Plague Bearer L24 averages 45,509 DPS (hit 3,465 +
  poison 42,044), fed by Spear Stab's 44,344 poison DPS, full every 9.57 s. Model only. (1.0.0) [R-0351]

## Claims: tools

- Path of Building (PoE2) does not calculate Plague Bearer at all: nova damage
  0, the storage stat is unused, the "Incubating/Infecting" config does
  nothing. Issue #2075 "Fully implement Plague Bearer" is open. [R-0003] [C]
- PoB 0.25.0 (1.0 release, pinned) still carries pre-1.0 Plague Bearer values. [R-0002] [C]
- Superseded for PoB 0.27.0 (pinned 2026-12-21): see "Claims: PoB 0.27.0". [R-0260]

## Conflicts

- Does "unscalable" cover the nova's Necrotic Poison (magnitude, duration)?
  For: GGG's double-scaling reason applies equally; PoE1 precedent; 1.0 uses
  "unscalable" for poison properties elsewhere. Against: PoE2 poison is never
  affected by "damage" modifiers anyway; the Chinese notes say "damage
  modifiers". Chat estimate: about 50/50. [R-0003] [I]
- Pre-1.0 support effects on the nova: forum reports said damage supports did
  nothing; guides and Reddit imply they applied. [R-0003] [Cm]
- A 0.5.5 report of Poison III on Plague Bearer refilling it instantly
  contradicts the "not stored" stat. Single report. [R-0003] [Cm]
- Unscalable vs the nova's Necrotic Poison: game text ties "unscalable" to the hit ("Deals unscalable
  Physical damage") and the Necrotic Poison keyword says it "behaves identically to regular Poison",
  so Magnitude/duration modifiers should apply; PoB 0.27.0 models it that way [R-0262, R-0261, R-0260].
  Against: the pre-launch chat reading that GGG's double-scaling reason covers the poison too [R-0003].
  Size of the disagreement on a poison Monk file: about 45.5k average if Magnitude applies, about 8.8k
  if it doesn't [R-0351, R-0594]. Not settled by any source; needs the in-game test.

## Gaps

- Storage feed (1.0): text says it stores a share of the "damage per second" your poisons "are applying
  to targets" [R-0262]. Poisons over the limit apply no damage, so likely do not feed; your Necrotic
  poisons from other skills do apply damage, so likely feed; "faster" poison effects raise damage per
  second, so likely feed faster. Not tested in game.
- Does stored poison decay while not refilled? Not in client data.
