---
id: R-0058
title: How PoB 0.27.0 models meta-gem Energy and trigger rates (CalcTriggers.lua)
summary: PoB's meta-gem model: max Energy from cast time, excess lost, crit Energy cap, cooldown caps, refunds.
source_type: pob-data
source_url: https://raw.githubusercontent.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/fe64d19f40608af7595d4a737441c7651aa33e2f/src/Modules/CalcTriggers.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Curate triggers and energy mechanics (thread session)
---

## Capture

This is PoB's **model** (calculator code written by PoB authors), not client
data. It is not part of the sparse vendor checkout (`src/Modules/` is not
synced); fetched at the pinned commit. Quotes are code comments verbatim;
other lines paraphrase the code next to them.

1. Module header comment (lines 46-51): "A meta gem accumulates Energy from its
   own condition and triggers every skill socketed alongside it once Energy
   reaches maximum while discarding excess energy. Maximum Energy is the sum of
   the Energy cost of each socketed skill, which is derived from that skill's
   total cast time."
2. `calcSocketedSkillEnergy`: "Modifiers to Total cast time count double towards
   the cost." Code: energy = baseCastTime x (1000 / energyPerCastTimeMs) +
   addedCastTime x (1000 / energyPerCastTimeMs) x 2. With energyPerCastTimeMs =
   10 this is 100 Energy per second of base cast time.
3. `calcMaxEnergy`: for Invocations, max Energy is the meta gem's own
   `maxEnergy` (500, times MaximumEnergy modifiers) used as capacity; each
   trigger spends the sum of the socketed spells' costs. "Invocations store up
   to their own maximum Energy and spend the socketed skills' total on each
   trigger". If the socketed total exceeds capacity: "cannot store enough Energy
   to trigger its socketed skills".
4. `calcHitEnergy` (Cast on Critical, Fire/Lightning Spell on Hit): energy per
   hit = min(energyPerPower x MonsterPower x unmitigated hit damage / enemy
   Ailment Threshold, MonsterPower). Comment: "Base Energy per hit is capped at
   Monster Power". Rate for Cast on Critical is hits per second x crit chance.
5. Config tooltip (ConfigOptions.lua line 663, same commit): "Power is assumed
   to be 20, the Power of a Unique enemy ... Each enemy's Power is its base
   Power multiplied by a rarity coefficient. Base Power is usually between 0.5
   and 3 ... The rarity coefficient is 1, 2 or 5 for Normal, Magic or Rare
   enemies. Unique enemies always have 20 Power. The total Power of a full pack
   is usually also around 15 to 20, but only if you hit every monster in it."
6. `calcAilmentEnergy` (Cast on Elemental Ailment, Elemental Invocation): shock
   = energyPerPowerOnShock x power; ignite = min(energyPerPowerOnIgnite x power
   x unmitigated ignite damage / threshold, power); freeze =
   energyPerPowerOnFreeze x power. Freeze rate model: "A Frozen target gains no
   buildup. Each Freeze resets buildup and adds a penalty that lasts its full
   duration".
7. `isUseSource`: "Only skills used by the player themselves, with the weapon
   set the triggered skill is used in, can trigger things". Excludes skills
   that are triggered (unless allowTriggered), used by totems/traps/mines or
   by proxy, and "Skills whose calculation is waiting on this one can't trigger
   it, so triggers can't feed each other forever".
8. `roundEnergy`: "Energy gains round down to 0.01".
9. `hitEnergy`: "Energy beyond maximum is discarded, so sources are compared by
   trigger rate". Events per trigger = ceil(maxEnergy / energyPerEvent) unless
   keepExcessEnergy (Invocations, and Cast on Elemental Ailment by comment).
10. `blockEnergy`: "Hits that are evaded or dodged can't be blocked".
11. Cast on Dodge: "Roll distance scales with the square root of movement
    speed ... Energy is gained at each whole metre, and metres left in a roll
    after a trigger count towards the next one". "Roll distance is truncated to
    0.1 metres".
12. Cast on Charm Use: energy rate = energyPerCharmCharge x configured charm
    charges used per second.
13. Energy Retention / consume-half: "Each triggered skill separately rolls to
    refund half of the Energy it spent, and for Invocations to only consume
    half of its Energy cost".
14. Cooldowns: "A triggered skill's own cooldown still caps how often it can go
    off" (trigger rate cap = 1 / cooldown, rounded up to the server tick).
    "Each use of an Invocation can only trigger as many times as the Energy it
    can store pays for": triggers per use = floor(capacity / average cost),
    capped by the Invocation's own cooldown.
15. `metaGemConfigs` covers Cast on Critical, Fire Spell on Hit, Thundergod's
    Wrath (Lightning Spell on Hit), Cast on Elemental Ailment, Elemental
    Invocation, Cast on Block, Curse on Block, Cast on Dodge, Cast on Charm
    Use. Spellslinger, Barrier/Reaper's/Feral Invocation, Cast on Minion Death
    and Cast on Melee Kill/Stun have no entry, so PoB reports them as self-cast
    ("DPS reported assuming Self-Cast").

## Capture notes

- Read lines 1-560 and 675-830 of a 1169-line file. The rest is PoE1-era
  trigger code (unique triggers, Mirage Archer...).
- Where this model goes beyond the stat text (the Monster Power cap per hit,
  excess discarded), it is PoB's reading, not a game statement.
