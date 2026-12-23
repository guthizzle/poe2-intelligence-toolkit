---
id: mechanics/recovery
title: Life, mana and ES recovery (regen, leech, recoup, recharge) and Low Life/Mana
summary: Mana regen 4%/s; leech over 1 s, one instance, 40k cap; recoup over 8 s; overflow 1.5x; recharge; Low = 35%; MoM.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0023, S-0041, S-0092, S-0204]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Players regenerate 4% of maximum Mana per second and have no inherent Life
regeneration (Arcane Surge: 20% more Mana regen, lasts 8 s in 1.0). ES recharges at 12.5% per second after 4 s without losing ES.
Leech recovers a % of Hit damage over 1 s, one instance per resource at a
time, and stops when the resource is full. Recoup returns a % of Hit damage
taken over 8 s. Low Life / Low Mana / Low ES mean 35% of maximum or less;
High Mana is 65% or more [S-0041].

## How it works

- **Pools.** +12 Life and +4 Mana per level; +2 Life per Strength, +2 Mana
  per Intelligence (Dexterity gives +6 Accuracy). Attributes give nothing else
  unless a line says so [S-0041].
- **Mana regeneration.** 240% of max Mana per minute (4%/s) inherent.
  Increased Mana Regeneration Rate scales it; Arcane Surge gives 20% more [S-0041].
- **Life regeneration.** No inherent rate in the client constants; it comes
  only from modifiers *(absence of a constant, inference)* [S-0041].
- **ES Recharge.** Starts 4 s after you last lost ES, then 12.5% of max per
  second; any further ES loss resets the delay. "Faster start" shortens the
  delay; "recharge rate" speeds the 12.5%. Life Recharge (Eternal Youth) works
  the same. Detail: [mechanics/energy-shield](energy-shield.md) [S-0023, S-0041].
- **Leech.** On Hit, recover a % of damage dealt over one second. Only one
  leech instance per resource recovers at a time, and all leech for that
  resource ends when it is full. Hits count as at most 40,000 damage. Monster
  Leech Resistance rises with monster level. Life Leech modifiers don't
  affect ES Leech [S-0041].
- **Recoup.** When a Hit damages you, recover the stated % of the damage over
  8 seconds. PoB uses 4 s for "% of Physical Damage prevented ... Recouped"
  lines (Made to Last, Scarred Faith). 1.0 tree examples: small nodes 4% of
  damage taken as Life (was 3%); Glazed Flesh 4% as Life, Mana and ES;
  Mending Deflection 20% of damage from deflected hits as Life; Left Ventricle
  20% increased speed of recoup [S-0023, S-0041].
- **Overflow.** Recovery that can overflow goes up to 1.5x the maximum [S-0041].
- **Not recovery.** Sacrifice and Life Loss aren't damage. Sacrifice can't
  take Life below 1; Life Loss can kill. Sacrifice is not damage taken, so it
  triggers no recoup: recoup needs "damage from a Hit" [S-0204]. Chaos
  damage removes twice as much ES; Bleeding and Poison bypass ES [S-0023, S-0041].

## Numbers

| Rule | Value |
|---|---|
| Inherent mana regen | 4% of max Mana per second [S-0041] |
| ES / Life recharge | 12.5% per second after 4 s [S-0041] |
| Leech duration | 1 s per instance; one instance per resource [S-0041] |
| Leech damage cap | 40,000 per Hit [S-0041] |
| Recoup duration | 8 s [S-0041] |
| Overflow cap | 150% of maximum [S-0041] |
| Low Life / Mana / ES | 35% of maximum or less [S-0041] |
| High Mana | 65% or more [S-0041] |
| "Recently" | past 4 s [S-0041] |

## Keystones and nodes that change recovery

| Keystone | Text (1.0 tree) |
|---|---|
| Mind Over Matter | All Damage is taken from Mana before Life / 50% less Mana Recovery Rate (hit order: [mechanics/damage-taken-order](damage-taken-order.md)) |
| Vaal Pact | 50% more Life Leeched / Leech Life 67% less quickly / Cannot Recover Life other than from Leech / Life Leech not removed when Unreserved Life is Filled |
| Zealot's Oath | Excess Life Recovery from Regeneration applies to ES / ES does not Recharge |
| Eternal Youth | Life Recharges instead of ES / 50% less Life Recovery from Flasks |
| Chaos Inoculation | Maximum Life is 1 / Immune to Chaos Damage and Bleeding |
| Scarred Faith | 5% of Physical Damage prevented Recouped as ES per monster Power / no ES Recharge, no ES regen, ES can't exceed Armour |
| Embrace the Night | No Spirit; damage to ES/Life reserves Nightguard (100 + 10/level) for 5 s instead |
| Indomitable Will | %-of-ES Stun/Ailment threshold mods use max Mana instead |
| Pain Attunement | 20% more Damage for 8 s when Hit on Low Life / Hits against you 50% more crit bonus |

Lich: Soulless Form removes inherent mana regen and gives Mana regen of 6% of
max Life per second; Necromantic Conduit drains 5% of max Mana per second and
gives Unholy Might only while not on Low Mana [S-0041].
Mana regen supports: Clarity I/II 30%/50% increased while active (10/20 Spirit) [S-0041].
Quest choices: Venom Draught of Clarity 25% increased Mana Regeneration Rate;
Medved's Boon 5% increased max Life and Mana; Eye of Hinekora 5% increased max Mana [S-0041].

## Pitfalls

- Leech does not stack per resource: only one instance recovers at a time,
  so hitting faster doesn't add parallel leech. The others wait: the
  highest-rate instance recovers until it expires, then the next-highest
  (official 0.5.0). There is no separate maximum leech rate; the ceiling is
  that one instance, sped up only by leech-rate mods [S-0204].
- Leech stops at full resource. Reserving Life (for example Atziri's
  Communion) lowers what counts as full: Vaal Pact's wording is "Unreserved Life".
- "Low Life" checks current against maximum Life, not unreserved Life. A
  setup that reserves 50% of Life is at 50%, above the 35% line, until hit
  (lich-mana budget found this in PoB).
- Mind Over Matter's 50% less Mana Recovery Rate halves mana per second from
  regen, flasks (players saw a flask give half its mana over the same
  duration, and Lavianga's show half on the character sheet), recoup and
  leech. PoB applies it to all four [S-0023, S-0041, S-0092].
- **Instant gains are not halved** (best evidence, no PoE2 test): Mana
  Remnant pickups and "Recover X% of maximum Mana when you consume a Power
  Charge". Recovery rate scales recovery over time; an instant gain "does not
  have any rate" (PoE1 players, same engine and wording), and PoB applies no
  recovery rate to instant gains [S-0092].
- Increased Mana Recovery Rate adds to increased Mana Regeneration Rate for
  regen; MoM's "less" multiplies after [S-0092].

## Open questions

- Maximum leech rate: none in 1.0. No such stat exists in the client; the
  limit is one instance per resource (highest rate first) plus the 40,000
  damage cap per hit [S-0204].
- Recoup over 8 s is not new in 1.0: guides gave 8 s in Dec 2024 (0.1) and no
  patch changed it [S-0204].
- Confirmation test for instant gains under MoM: stop casting, note the
  mana globe, pick up one Mana Remnant, read the jump against the gem
  tooltip (S-0092).
- Flask and charm rules: [mechanics/flasks-charms](flasks-charms.md).
