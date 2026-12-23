---
id: mechanics/armour
title: Armour
summary: 1.0 armour: A/(A+10D) per hit, physical only by default, 90% cap, "also applies to" lines; reduces physical self-hits.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0023, S-0200, S-0203]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Armour reduces damage from Hits, and by default only Physical damage. The
reduction depends on the size of each hit: PoB uses
`reduction = A / (A + 10 x D)`, where D is that hit's physical damage, so
armour is strong against many small hits and weak against one big one.
Player physical damage reduction caps at 90% [S-0023].

## How it works

- Game text: "Armour reduces Damage taken from Hits. By default, Armour only
  applies to Physical Damage" and is "more effective at reducing smaller hits"
  [S-0023].
- Formula (PoB 0.27.0, `ArmourRatio = 10`): `A / (A + 10 x D)` per hit and
  per damage type [S-0023]. The game text and client constants give no
  formula; PoB and 2025 guides use 10 (a 0.1 guide used 12), so treat PoB's as
  the working model (`likely`) [S-0203].
- Flat "physical damage reduction" adds to the armour figure, then the total
  is capped at 90% (monsters 75%). Enemy Overwhelm subtracts from it [S-0023].
- Armour on other types: only through "+X% of Armour also applies to <type>
  Damage" (73 such tree lines in 1.0: Heatproof +30% fire, Chillproof +30% cold,
  Flowing Metal body armour +50% elemental, Dedication to Kitava body armour
  +100% chaos). The applied share is used as its own armour value against that
  type's hit [S-0023].
- Not on damage over time: armour applies to Hits only [S-0023].
- Self-inflicted damage: the glossary says "Any damage that isn't damage over
  time is Hit damage", and upfront costs taken as damage are taken "all at once
  as a Hit". So physical self-hits are reduced by armour (and resistances):
  Heartbound Loop
  ("Physical Damage taken on Minion Death"), Scold's Bridle ("Take 25-100% of
  Mana Costs you pay for Skills as Physical Damage"). (The client also has a
  Trauma line, but no 1.0 gem, item or passive grants Trauma.) Fire self-hits
  (Infernal Step's Sacrificial Flame) need "% of Armour also applies to Fire".
  Not reduced: per-second costs taken as damage (damage over time), Life costs
  (a cost paid, not damage; `likely`, from wording), Life Loss and Sacrifice
  (not damage). PoB models the same (Scold's Bridle not modelled) [S-0200].

## Numbers

| Armour | 500 hit | 1,000 hit | 2,000 hit | 5,000 hit |
|---|---|---|---|---|
| 5,000 | 50% | 33% | 20% | 9% |
| 10,000 | 67% | 50% | 33% | 17% |
| 20,000 | 80% | 67% | 50% | 29% |
| 40,000 | 89% | 80% | 67% | 44% |

Computed from PoB's formula [S-0023]. Rule of thumb: armour equal to 10x the
hit gives 50%.

## Interactions

- Armour Break: Fully Broken Armour lasts 4 s on players (15 s on monsters,
  was 12 before 1.0). Only non-players take the extra 25% physical damage when
  fully broken (was 20%); Sundered Armour adds another 25% [S-0023].
  Armour broken below 0 makes the formula negative (more damage taken) [S-0023].
- Iron Reflexes converts all Evasion to Armour. "Armour from equipped body
  armour is doubled" doubles the body armour's base armour [S-0023].
- Sustainable Practices (ascendancy): 60% of Evasion Rating also grants
  elemental damage reduction (was 50%) [S-0023].
- Petrified Blood adds armour equal to unreserved max Life [S-0023].
- Deflection can be gained from armour ("20% of Armour", Polish That Gear):
  see `mechanics/evasion-deflection`.

## Pitfalls

- A single armour % in PoB's sidebar is for one configured hit size; bosses'
  big slams get far less.
- Damage taken as another type (`mechanics/resistances`) moves damage out of
  armour's reach unless armour also applies to that type.

## Open questions

None open.

- In-game check (optional, confirms S-0200): wear Heartbound
  Loop (300 Physical Damage taken on Minion Death), no Energy Shield, let one
  minion die and note the Life lost; add a large flat armour item and repeat.
  Less Life lost means armour applies.
