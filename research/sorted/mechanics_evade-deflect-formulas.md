---
id: S-0203
title: Official evade and deflect formulas and caps
summary: Hit vs player = 1 - 0.95E/(E+4Acc) (0.3.1); deflect = 150(1 - A/(A+0.12D)) (0.5.0); both capped 95%.
domain: mechanics
from: [R-0200, R-0201, R-0202, R-0203]
game_version: 1.0.0
status: curated
---

## Claims

- Chance to Hit vs players or their minions = 1 - (0.95 x defender_evasion) / (defender_evasion + 4 x attacker_accuracy); vs monsters unchanged. (0.3.1, official) [R-0202]
- Chance to Deflect = 150 x (1 - A/(A + 0.12 x D)), A attacker accuracy, D deflection rating; capped at 95%, "similar to chance to Evade being capped at 95%". (0.5.0, official) [R-0202]
- Client constant DefaultMaxEvadeChancePercent = 95; BasePercentDamageDeflected = 40. (1.0.0) [R-0200]
- PoB 0.27.0 uses exactly these formulas and caps. (PoB 0.27.0) [R-0201]
- 1.0 notes change neither formula nor cap. (1.0.0) [R-0202]
- Armour: no client constant for the ratio; PoB hard-codes 10 (A/(A+10D)); mobalytics (Sep 2025) gives 10; maxroll (Dec 2024, 0.1) gave 12. [R-0201, R-0203]

## Conflicts

- Armour ratio 12 (maxroll, 0.1) [R-0203] vs 10 (PoB, mobalytics 2025) [R-0201, R-0203]; the 12 is older.
- conquestcapped quotes 1.25Acc/(Acc+0.3E) for player evasion [R-0203] vs the official vs-player formula [R-0202]; the guide used the vs-monster formula.

## Gaps

- No official armour formula.
