---
id: mechanics/spirit-reservation
title: Spirit and reservation
summary: Spirit: 0 base, skulls +30 (Act 1), +30 (Act 3), +40 (Act 5), Uhtred's Boon +10, gear; efficiency divides.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0042, S-0226]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Spirit is a pool that persistent skills (auras, heralds, persistent minions,
buffs like Archmage) reserve while switched on in the Skills Panel. You start
with none: it comes from campaign skulls (Gembloom +30 in Act 1, Gemrot +30
in Act 3, Gemcrust +40 in Act 5, 100 in all), Uhtred's Boon (+10, endgame)
and gear such as Sceptres, body armours and amulets. Reservation never lowers the maximum, it
only locks part of it [S-0042].

## How it works

- **Persistent skills** are toggled, not cast, and most reserve Spirit.
  Persistent minions reserve Spirit while alive [S-0042].
- **Weapon sets.** Each weapon set can have its own Spirit total (Sceptre in
  one set, weapon-set passives, skills active only in one set) [S-0042].
- **Reservation maths (PoB model).** reserved = base Spirit x (1 + increased)
  x more/less x reservation multiplier / (1 + reservation efficiency) [S-0042].
- **Efficiency is a divisor.** 50% increased Reservation Efficiency leaves
  67% of base; 100% leaves 50%; reduced efficiency raises the cost [S-0042].
- **Other pools.** Reservation can also lock Life or Mana. Atziri's Communion
  makes supported skills reserve a % of maximum Life equal to 66% of their base
  Spirit reservation, instead of Spirit [S-0042].
- **Lineage limit.** The same Lineage Support can't be used on several skills,
  nor can supports that give global benefits to persistent reservation skills [S-0042].

## Numbers

| Source | Spirit |
|---|---|
| Base | 0 (PoB) [S-0042] |
| Gembloom Skull: find the King in the Mists, Freythorn (Act 1, area 11) | +30 [S-0042] [S-0226] |
| Gemrot Skull: find Ignagduk, The Azak Bog (Act 3, area 40) | +30 [S-0042] [S-0226] |
| Gemcrust Skull: Blighted Crypt, kill Blighted Revulsion (Act 5, area 58) | +40 [S-0042] [S-0226] |
| Uhtred's Boon: endgame Grand Expedition quest, Uhtred's Logbook (by name) run at a Logbook Expedition node | +10 [S-0226] |
| Items | Sceptres, some armour, amulets, jewels; see D-uniques `by-mechanic/spirit.md` and D-item-mods pools |

Typical reservations, from the dataset D-skill-gems-1_0 (`spirit_max`
column): Archmage 100, Cast on Critical 100, Atmospheric Mana 30, Mana
Remnants 30, Clarity I 10, Clarity II 20. Many spirit gems' quality gives 10%
increased Reservation Efficiency [S-0042].

## Keystones

| Keystone | Effect on Spirit |
|---|---|
| Embrace the Night | You have no Spirit (Nightguard instead) |
| Lord of the Wilds | 50% less Spirit; non-minion skills 50% less Reservation Efficiency |
| Trusted Kinship | Two companions of different types; companion skills 30% more, non-companion 20% less Reservation Efficiency |
| Ancestral Bond | Totems reserve 75 Spirit each; totem limit doubled; no charge requirement to place totems |

All from the 1.0 tree [S-0042].

## Pitfalls

- "less Reservation Efficiency" is a less on the divisor: 50% less efficiency
  with no other efficiency doubles the reservation (1 / 0.5).
- PoB lets you over-reserve and shows negative unreserved Spirit; in game the
  skill simply won't switch on.
- Spirit from a Sceptre only counts in the weapon set holding it.

Uhtred's Boon is not a pick-one: Olroth's, Vorana's, Uhtred's and Medved's
Boons are four separate items, each with its own quest flags and reward row,
and no table groups them as a choice, so one character can use all four
(`likely`) [S-0226]. The skulls' item folders still
say Act1/Act2/Act3 from Early Access; the areas are in Acts 1, 3 and 5 [S-0226].

## Open questions

None open. In-game check for the Boons: after using one Boon, open the next
Logbook; if a second Boon drops and its right-click works, they stack.
