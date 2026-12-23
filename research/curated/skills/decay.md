---
id: skills/decay
title: Decay (Essence Drain with Soulrend or Soul Extraction)
summary: Essence Drain builds Decay; Soulrend (Rending Staff, level 33) or Soul Extraction spends it for boss damage.
domain: skills
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0264]
updated: 2026-12-22
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Decay is a 1.0 debuff that does nothing alone. Chaos damage over time skills
put it on; two skills remove it for about ten times their normal damage. An
Essence Drain character gets a boss skill from passives it already has [S-0264].

## How it works

| Skill | Role | Available |
|---|---|---|
| Essence Drain | inflicts most of it | gem tier 3 |
| Contagion, Profane Ritual | inflict it | tier 1, tier 7 |
| Decaying Hex (support on a curse) | inflicts it on cursed targets | no level |
| Decay (support) | doubles it, 25% less damage | no level |
| Soulrend | spends it; no mana cost | Rending Staff, level 33, 60 Int |
| Soul Extraction | spends it; channelled, 3.8 m cone | tier 11, level 41 |

- The bonus stops when the Decay runs out. In PoB Soulrend empties it about
  three times faster than Essence Drain fills it, so a third of the time spent
  casting is enough; more Decay adds damage, more casting doesn't.
- The Decay support on Essence Drain loses overall (20.0k against 21.7k).
- Use one spender: two share the same Decay. On the same staff Soul Extraction does
  5 to 7% more than Soulrend, but costs 81 to 94 mana a second; prefer it only if
  you keep a wand and focus.
- Soul Extraction supports: Considered Casting, Zenith II, Swift Affliction II, Acrimony,
  Deliberation. Channel about half the time: the Decay runs out four times faster
  than it builds, and channelling costs 85 to 94 mana a second.
- Add Dark Effigy from level 31: a totem that fires one shot per chaos damage over
  time debuff on the target, so Essence Drain, Contagion and Soulrend give three.

## Numbers

PoB, campaign character, standard boss: 10.6k to 21.7k at level 33, 19.6k to 30.4k at
45, 39.7k to 78.7k at 64. Dark Effigy takes those to 26-29k, 37-40k and 95-103k
(two or three shots). Not played [S-0264].

## Interactions

- "+ to Level of all Chaos Spell Skills" and "more Spell Damage" on the staff raise
  both skills. Staves can also roll 31-57% increased Decay inflicted.
- The staff takes both hands, so the focus goes.

## Pitfalls

- PoB overcounts Dark Effigy: it uses 1 + the number of debuffs, and counts Decaying
  Hex. Divide its DPS by PoB's count and multiply by the real debuffs.
- PoB leaves an item-granted skill out of Full DPS until its group is ticked, and
  shows only the hit unless its damage over time part is selected.

## Open questions

None open.
