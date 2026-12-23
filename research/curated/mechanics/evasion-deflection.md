---
id: mechanics/evasion-deflection
title: Evasion and Deflection
summary: Evade avoids the whole hit, deflect removes 40%; official formulas vs accuracy; both capped at 95%.
domain: mechanics
game_version: 1.0.0
confidence: confirmed
status: current
sources: [S-0023, S-0203]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Evasion Rating gives a chance to Evade a Hit, which then does nothing.
Deflection Rating gives a chance to Deflect a Hit, which removes 40% of its
damage. Both chances depend on the attacker's Accuracy, and both are capped at
95% (official 0.5.0 notes; evade cap is also client constant
`DefaultMaxEvadeChancePercent` = 95) [S-0203].

## How it works

- Evade (official, 0.3.1): enemy chance to Hit you =
  `1 - (0.95 x E) / (E + 4 x Acc)`, clamped 5-100%, so evade is at most 95%.
  PoB uses the same formula [S-0203].
- Deflect (official, 0.5.0): chance to Deflect = `150 x (1 - Acc / (Acc +
  0.12 x DR))`, capped 95%. PoB's form is the same [S-0203].
- Your own hits against monsters use a different formula (PoB:
  `1.25 x Acc / (Acc + 0.3 x E)`); some guides wrongly quote it for player
  evasion [S-0203].
- Neither formula nor cap changed in 1.0 [S-0203].
- Deflect prevents 40% of the hit (`BasePercentDamageDeflected = 40`);
  "Deflect effect" mods change that number in PoB [S-0023].
- Deflection Rating sources: flat rating, "Gain Deflection Rating equal to 4%
  of Evasion Rating", "equal to 20% of Armour" (Polish That Gear), increased
  Deflection Rating [S-0023].
- Glancing Blows: chance to Evade is Unlucky, chance to Deflect is Lucky
  (rolls twice) [S-0023].
- Parried enemies cannot Evade Attacks; "Acrobatics: Can Evade all Hits"
  appears in the glossary [S-0023].

## Numbers

Against a level 82 monster (accuracy 2,114 in PoB), computed from the
official formulas [S-0023, S-0203]:

| Evasion | Evade | Deflection | Deflect |
|---|---|---|---|
| 5,000 | 35% | 3,000 | 22% |
| 10,000 | 51% | 5,000 | 33% |
| 20,000 | 67% | 10,000 | 54% |
| 40,000 | 78% | | |

## Pitfalls

- Evade is all-or-nothing and random: it can fail several times in a row.
  Deflect only trims 40%, so big hits still need other layers.
- Higher-level enemies have more accuracy; PoB uses `monsterAccuracyTable`
  for the configured enemy level.
- Evade does not stop damage that is not a Hit (degens, ground effects).

## Open questions

None open.
