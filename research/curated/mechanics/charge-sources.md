---
id: mechanics/charge-sources
title: Charge sources
summary: Every 1.0 way to gain Frenzy, Power and Endurance Charges: gems with their conditions, passives, uniques, weapon mods.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0552, S-0044, S-0243]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Charges come mostly from **skills with a condition**: a kill, a Parried enemy, a
Heavy Stun, a Critical Hit on a marked target. Only three passives grant one on
their own. Other passives and the weapon suffix need a charge to be gained first.
Ask first whether the condition happens on a **boss**: a kill or a Cull happens
once. What charges do and what spends them: mechanics/charges-remnants.

All lines are 1.0 game text [S-0552]. The "Boss" column is **inference** from that text.

## Frenzy Charges

| Source | Condition | Boss |
|---|---|---|
| Combat Frenzy (Spirit gem) | you Freeze, Electrocute or Pin; one per 8 s at level 1, 6.1 s at level 20 | only while it can be Frozen, Electrocuted or Pinned |
| Sniper's Mark | a Critical Hit on the marked target; 1, 2 from Rare, 3 from Unique | yes, 3 each time |
| Engage (sword), Disengage (spear) | Hit a Parried enemy; 1 at level 1, 3 at level 20 | yes, if you Parry it |
| Frenzied Riposte (support) | the supported Attack Hits a Parried enemy; 1 | yes, if you Parry it |
| Cull The Weak (spear), Rending Dash (sword) | the skill kills; 1, 2 from Rare, 3 from Unique | only the kill |
| Blood Rage | consumes all Rage; 5% Surpassing chance per Rage; 8 s cooldown | yes, needs Rage |
| Frenzied Slicing (support) | a supported bladed melee Attack Dismembers | not checked |
| Mist Raven (from an item) | each enemy the raven Culls | only the Cull |

## Power Charges

| Source | Condition | Boss |
|---|---|---|
| Siphoning Strike (quarterstaff) | Consumes Shock on the target | yes, if Shocked |
| Guatelitzi's Ablation (Offering support) | one every 4 s while the Offering stands | yes |
| Ailith's Chimes (support) | the supported skill expends Combo | yes |
| Killing Palm (quarterstaff) | the skill kills; 1, 2 from Rare, 3 from Unique | only the kill |
| Devour (talisman) | each corpse or Cullable enemy devoured | needs corpses |
| Profane Ritual | one per corpse, when the ritual ends | needs corpses |
| Wing Blast (talisman) | Heavy Stun on a Primed enemy; chance grows with monster Power | when Primed |
| Lingering Illusion (Spirit gem) | an enemy destroys the copy your dodge roll leaves, then you collect the Remnant | if it hits the copy |
| Power Siphon (from an item) | Culls an enemy | only the Cull |
| Power Leylines (from an item) | stand on one for 1 s; back after 6 s | yes |

## Endurance Charges

| Source | Condition | Boss |
|---|---|---|
| Boneshatter (mace) | Heavy Stun on a Primed enemy; 1, 2 from Rare, 3 from Unique | when Primed |
| Enduring Impact I / II (support) | Heavy Stun; 10% / 15% Surpassing chance per monster Power | on Heavy Stun |
| Armour Break (support) | Fully Break Armour; 10% Surpassing chance per monster Power | yes |
| Perfected Endurance (support) | a Hit with Perfect Timing | yes |
| Magma Barrier (shield, Spirit gem) | Block with the Shield raised once it is imbued (4 s at level 1) | yes |

## Passives, uniques and modifiers

- **Grant one:** Cranial Impact (Endurance, Heavy Stun a Rare or Unique),
  Infusion of Power (Power, per Elemental Infusion consumed), Prospero's Due
  (Power, 20% when your Shades die).
- **Add one to a gain:** Savagery 20% and Deadeye's Avidity 50% (Frenzy); Lust
  for Power 20% and Thirst for Power 25% (Power); Grit 20% and Thirst for
  Endurance 25%.
- **Fill to maximum on a gain, 10%:** Prize of the Hunt (Frenzy), Gift of the
  Plains (Power), Strength of the Deep (Endurance). Small nodes: 2%.
- **Uniques, Frenzy:** Briskwrap (25% per corpse consumed), Oro's Sacrifice (one a
  second at maximum Sacrificial Flame), Valako's Roar (charm use).
- **Uniques, Power:** Voll's Protector (25% on Critical Hit), Redflare Conduit (20%
  on Hit, but you lose them all at maximum), Fellflight (every 3 s while
  Sprinting), Breath of the Mountains (charm use), Powertread (20% of Remnants).
- **Only from a Vaal Cultivation Orb:** Redflare Conduit can roll a Power Charge every second if none was lost Recently;
  Powertread (10%, Power) and Serpent's Egg (50%, random type) an extra one on a gain.
- **Uniques, any:** Hateforge (random, on maximum Rage), Serpent's Egg (one extra
  for every gain).
- **Weapon suffix, item level 50:** (30-50)% chance for an extra charge. Frenzy on
  bows, spears and swords; Power on quarterstaves, talismans, and plain or
  physical staves and wands; Endurance on maces and talismans.
- **Swap the type:** Resonance; **give them away:** Conduit [S-0044]. More
  maximum Frenzy Charges [S-0243]: mechanics/charges-remnants.

## Pitfalls

- PoB assumes the charges are there when "Use Frenzy Charges" is ticked. It never
  asks what makes them.
- A build that spends charges needs income, not a maximum. Compare charges gained
  a second with attacks a second.
- Frenzied Slicing and Armour Break have no gem tier in PoB. How a player gets
  them is **unverified**.

## Open questions

None open.
