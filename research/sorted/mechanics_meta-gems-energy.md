---
id: S-0025
title: Meta gems, Energy and triggered spells
summary: Meta gem Energy gain and spend, per-gem rates, trigger penalties, cooldowns, Energy modifiers, PoB's model.
domain: mechanics
from: [R-0051, R-0057, R-0058, R-0059]
game_version: 1.0.0
status: curated
---

Labels: [T] game text or client data, [M] PoB's calculator model (not game
text), [I] inference from combining the two.

## Claims

### Energy, general

- [T] Each meta skill has its own Energy count; Energy is spent to trigger
  socketed skills "based on the use time of the triggered Skill"; modifiers to
  total use time count double; "Energy cannot be gained from direct effects of
  Triggered Skills." (1.0.0) [R-0059]
- [T] Cast on X gems: "Has 10 maximum Energy per 0.1 seconds of base cast time
  of Socketed Spells" (100 Energy per second of base cast time); "Triggers all
  Socketed Spells and loses all Energy on reaching maximum Energy". (1.0.0)
  [R-0057, R-0059]
- [T] Invocations (Spellslinger, Elemental, Barrier, Reaper's): "Maximum
  Energy is 500"; "Socketed Spells consume 10 Energy per 0.1 seconds of base
  cast time when Triggered"; using the Invocation spends Energy and "can
  trigger them multiple times if it has enough Energy". Invocations have a
  0.2 s cooldown. (1.0.0) [R-0057, R-0059]
- [M] Added cast time counts double toward the cost; max Energy of a Cast on X
  gem is the sum of all socketed spells' costs. [R-0058]
- [M] Energy beyond maximum is discarded for Cast on X gems; Invocations keep
  unspent Energy up to 500. Energy gains round down to 0.01. [R-0058]
- [T] Socketable meta-triggered skills must be Spell + Triggerable and not
  InbuiltTrigger; they gain the Triggered type. Spellslinger also excludes
  Persistent and UsedByProxy skills; Cast on Minion Death excludes spells that
  create minions. [R-0057]
- [T] "This Skill cannot cause Meta Skills to generate Energy" (Midnight
  Zenith). Hidden stat active_skill_energy_generated_+%_final: Flame Wall and
  Solar Orb -50, Incinerate, Candlemaker's Incinerate, Soul Extraction and
  Flame Breath -98. [R-0057]
- [M] Only skills the player uses directly (not totems, traps, mines, proxies,
  or triggered skills) generate Energy in PoB. [R-0058]

### Per gem (gem level 20, base before quality)

- [T] Cast on Critical: 100 Spirit; 1 Energy per Power of enemies crit,
  "modified by the percentage of the enemy's Ailment Threshold the Critical Hit
  will deal"; 57% increased Energy; socketed skills deal 20% less damage.
  Sources: Absent Amulet implicit, Uncut Spirit Gem level 14+. [R-0057, R-0059]
- [T] 1.0.0 notes: Energy "modified by the percentage of the enemy's Ailment
  Threshold" is "capped at 100%, resulting in the maximum base Energy
  generated per instance of Energy generation being equal to Monster Power of
  the target". Cast on Critical: "Removed a hidden multiplier resulting in more
  energy generated than intended"; its buff now grants 10% increased Critical
  Hit Chance (was 20%). Cast on Elemental Ailment: ignite Energy is now scaled
  by the Ailment Threshold share, so ignite duration and magnitude add Energy.
  [R-0051]
- [M] PoB applies the same cap. Monster Power per PoB's tooltip: Unique = 20;
  others base Power 0.5-3 x 1 (Normal), 2 (Magic), 5 (Rare). [R-0058]
- [T] Cast on Elemental Ailment: 100 Spirit; 1 Energy per Power on Shock, 1 per
  Power on Ignite (scaled by Ailment Threshold share), 10 per Power on Freeze;
  57% increased Energy. [R-0057]
- [T] Elemental Invocation: 60 Spirit, same ailment rates, 68% increased
  Energy, quality +100 maximum Energy. [R-0057]
- [T] Cast on Block (Svalinn) and Curse on Block: 25 Energy per Block; Cast on
  Block's hidden support has no_cost ("Supported Skills Cost nothing"). [R-0057]
- [T] Cast on Charm Use (Bijouborne): "2 Energy per Charge used". [R-0057]
- [T] Cast on Dodge: 100 Spirit; 2 Energy per metre travelled while dodge
  rolling. [R-0057]
- [T] Cast on Minion Death: 30 Spirit; 50 base Energy per Persistent Minion
  killed, modified by the minion's Power; underlevelled minions give less.
  [R-0057]
- [T] Thundergod's Wrath (Mjölner) and Fire Spell on Hit (Smith of Kitava):
  3 Energy per Power of enemies hit with Melee Attacks, scaled by Ailment
  Threshold share; Lightning-only / Fire-only spells; no_cost; damage_+% 200 /
  400 at level 20. 1.0.0 notes: Fire Spell on Hit "grants socketed skills
  20–400% increased Damage at levels 1-20" and quality 0-30% increased Energy.
  [R-0051, R-0057]
- [T] Spellslinger (Dueling Wand implicit, no Spirit shown): 2 Energy per 0.1 s
  of base cast time of spells you cast; 500 max; 57% increased Energy.
  [R-0057, R-0059]
- [T] Barrier Invocation: 30 Spirit; 1 Energy per 10 Energy Shield lost to
  enemy hits. Reaper's Invocation: 30 Spirit; 30 Energy per Power killed with
  Melee Attacks. Feral Invocation: 60 Spirit; 1 Energy per 20 Mana spent;
  makes visages with a Shapeshifting Attack. [R-0057]
- [T] Cast on Melee Kill: 300 Energy per kill with a Melee Hit, socketed 50%
  more damage. Cast on Melee Stun: 2 per Power on Stun, 10 per Power on Heavy
  Stun. Both are tier 0, max level 1 gems with no item, base or node source in
  PoB 0.27.0. [R-0057]
- [T] Absent, Lament and Portent Amulets grant meta gems as implicits with no
  reservation (grantedSkillsHaveNoReservation). [R-0057]

### Modifiers

- [T] Boundless Energy I/II: 35%/45% increased Energy (meta skills). Energy
  Capacitor: 80% increased maximum Energy (Invocations). Energy Retention: 35%
  chance to refund half the Energy cost. [R-0057]
- [T] Item/rune lines: Seeing Stars "Energy Generation is doubled"; Collapsing
  Horizon "Trigger skills refund half of Energy spent"; Idle Hands +25% on Full
  Mana; Idol of the Martyr +40% (with 25% reduced Spirit); runes and
  affinities for increased Energy, consume-half and maximum Energy. [R-0059]
- [M] Each triggered skill rolls refund separately; a cooldown on the
  triggered spell still caps its trigger rate; Invocation triggers per use =
  floor(500 / cost). [R-0058]

- [T] 1.0.0 notes: caster weapon suffixes "of Collecting" (+1) and "of
  Hoarding" (+2) to maximum number of Elemental Infusions were added. Cast on
  Dodge buff now 0.5 m dodge roll distance (was 1 m). Feral Invocation 20%
  increased Reservation Efficiency (was 40%). [R-0051]

### Costs

- [I] Only Cast on Block and the Fire/Lightning Spell on Hit supports carry
  no_cost, so spells triggered by the other meta gems still pay their mana
  cost. Not stated in any text seen; check in game. [R-0057]

## Conflicts

- None. The per-hit cap at Monster Power is both PoB's model [R-0058] and
  official 1.0.0 text [R-0051].

## Gaps

- Whether triggered spells pay costs (inference above).
- Monster Power values per monster: PoB tooltip only [R-0058].
- poe2db lists untiered Cast on Shock/Freeze/Ignite/Death/when Stunned/when
  Damage Taken/while Channelling with no stats; PoB has no gems for them.
- Cooldown of Cast on Melee Kill/Stun's triggered spells (support adds the
  Cooldown type; no value in data).
- PoB does not model Spellslinger, Barrier/Reaper's/Feral Invocation, Cast on
  Minion Death or Cast on Melee Kill/Stun (reports self-cast DPS). [R-0058]
