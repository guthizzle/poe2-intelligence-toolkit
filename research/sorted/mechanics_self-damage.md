---
id: S-0200
title: Self-inflicted damage as Hits, and which defences apply
summary: Non-DoT self damage is a Hit, so armour (physical) and resistances apply; costs, Life Loss, Sacrifice aren't damage.
domain: mechanics
from: [R-0200, R-0201, R-0203]
game_version: 1.0.0
status: curated
---

## Claims

- Any damage that isn't damage over time is Hit damage (client glossary "Hit"). (1.0.0) [R-0200]
- Upfront costs taken as damage are taken "all at once as a Hit"; per-second costs taken as damage are damage over time, not a Hit. (1.0.0) [R-0200]
- Armour reduces damage taken from Hits, by default only Physical. (1.0.0) [R-0200]
- Boneshatter Trauma: "Take {2} Physical Damage per Trauma when you gain Trauma" (damage, not Life Loss). Client text only: no 1.0 gem, item or passive grants Trauma (D-skill-gems-1_0, D-uniques, checked 2026-12-23). (1.0.0) [R-0201]
- Heartbound Loop: "<n> Physical Damage taken on Minion Death"; Scold's Bridle: "Take 25-100% of Mana Costs you pay for Skills as Physical Damage"; Infernal Step's Sacrificial Flame stacks deal Fire damage on skill use. (1.0.0) [R-0201]
- Life Loss is not damage and can't be mitigated; Sacrifice does not count as taking damage. (1.0.0) [R-0200]
- PoB applies damage-taken modifiers, resistances, flat reduction and armour (physical, or "% of Armour also applies") to Trauma, Heartbound Loop, Sacrificial Flame and Forbidden Rite self damage; not block, evasion, deflect or ES. Scold's Bridle is parsed but not modelled. (PoB 0.27.0) [R-0201]
- Life costs (Blood Magic, Lifetap) are paid, not taken as damage: the glossary needs a separate rule ("Take Mana Costs as Damage") for a cost to become damage, and no Life-cost glossary entry calls it damage. Inference from wording. (1.0.0) [R-0200]
- Evasion's text covers "enemy Hits" only. (1.0.0) [R-0200]

## Conflicts

- None found.

## Gaps

- No community test with numbers for armour on self-hits was found [R-0203]; the answer rests on glossary wording.
- Whether self-hits can be blocked or deflected is not stated anywhere.
