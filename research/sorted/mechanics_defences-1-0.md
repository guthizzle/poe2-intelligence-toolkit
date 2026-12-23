---
id: S-0023
title: Defences in 1.0 (armour, evasion, deflect, block, resistances, ES, MoM, recovery)
summary: Game-text rules and PoB formulas for every 1.0 hit defence, damage pool order, ES/life recharge, leech, recoup.
domain: mechanics
from: [R-0051, R-0054, R-0055, R-0056, R-0231, R-0594]
game_version: 1.0.0
status: curated
---

Labels: [T] game text (client glossary via poe2db, or tree text), [P] PoB
0.27.0 model, [C] computed by this session from a [P] formula, [I] inference.

## Claims

### Armour
- Armour reduces damage from Hits; by default it applies only to Physical. (1.0.0) [R-0056] [T]
- Armour is better against small hits ("proportional to the amount of Damage"). (1.0.0) [R-0056] [T]
- PoB formula: reduction % = A / (A + 10 x D), D = the hit's damage of that type; negative armour (broken below 0) gives a negative reduction (more damage). (1.0.0) [R-0054] [P]
- Player physical damage reduction is capped at 90% (monsters 75%). (1.0.0) [R-0054] [P, client constant]
- Armour applies to other types only through "+X% of Armour also applies to <type> Damage" lines (tree has 73 such lines; e.g. Heatproof +30% fire, Dedication to Kitava +100% chaos). (1.0.0) [R-0054, R-0055] [P][T]
- Flat damage reduction adds to armour reduction before the 90% cap; enemy Overwhelm subtracts from the total. (1.0.0) [R-0054] [P]
- Fully Broken Armour lasts 4 s on players (15 s on monsters); only non-players take 25% increased physical damage when fully broken. (1.0.0) [R-0056] [T]
- 1.0.0 notes: Armour Break and Fully Broken Armour on enemies last 15 s (was 12); Fully Broken Armour gives 25% increased physical damage taken (was 20%); Sundered Armour another 25% (was 20%); Armour Break sources removed from the passive tree. (1.0.0) [R-0051] [T]
- 1.0.0 notes: Sustainable Practices (ascendancy) "60% of Evasion Rating also grants Elemental Damage reduction" (was 50%). (1.0.0) [R-0051] [T]
- [C] At 10,000 armour: 50% reduction of a 1,000 hit, 33% of 2,000, 17% of 5,000.
- "Armour from equipped body armour is doubled" (Unbreakable flag) doubles body armour base armour in PoB. (1.0.0) [R-0054] [P]

### Self-inflicted hits
- PoB applies damage-taken-as, damage taken modifiers, flat reduction, armour (physical) and resistance to modelled self-hits (Trauma physical, Sacrificial Flame fire, Heartbound Loop), and does not apply evade, deflect, block or the pool order. (1.0.0) [R-0054] [P]
- No 1.0 game text found says whether self-inflicted damage counts as a Hit for armour. (1.0.0) [R-0056] (gap)

### Evasion and deflection
- Evade prevents the Hit entirely; the chance depends on the attacker's Accuracy. (1.0.0) [R-0056] [T]
- PoB: hit chance against you = 1 - 0.95 x E / (E + 4 x Acc), clamped 5-100%; evade chance capped at 95% (client constant DefaultMaxEvadeChancePercent). PoB labels it "Approximate". (1.0.0) [R-0054] [P]
- PoB applies evasion to melee, projectile, spell and spell-projectile hits alike unless a mod splits them; base evasion rating 7. (1.0.0) [R-0054] [P]
- Deflect prevents 40% of a Hit's damage (client constant BasePercentDamageDeflected = 40); chance depends on attacker Accuracy. (1.0.0) [R-0054, R-0056] [T]
- PoB: not-deflect % = Acc / (Acc + 0.12 x DR) x 150 - 50; deflect = 100 - that, capped 95% ("maybe a gameConstant?" in PoB). (1.0.0) [R-0054] [P]
- Deflection Rating comes from flat sources and from "Gain Deflection Rating equal to X% of Evasion Rating / Armour" (e.g. 4% of evasion, 20% of armour). (1.0.0) [R-0054, R-0055] [T][P]
- Glancing Blows: evade Unlucky, deflect Lucky. (1.0.0) [R-0055] [T]
- [C] Level 82 monster accuracy 2,114: 10,000 evasion = 51% evade, 20,000 = 67%, 40,000 = 78%; 5,000 deflection = 33% deflect, 10,000 = 54%.

### Block
- Block prevents all damage of the Hit; you still take its Stun; no block while Stunned or Frozen; some boss skills (red glow + audio cue) cannot be blocked. (1.0.0) [R-0056] [T]
- Passive block chance comes from holding a Shield; raising the shield is guaranteed block and does not count as Chance to Block. (1.0.0) [R-0056] [T]
- Base maximum block 50%, absolute cap 90% (PoB). (1.0.0) [R-0054] [P, client constant for 50]
- Fortified: +50% to maximum block, +50% block chance, doubles Stun Threshold, blocked hits add Heavy Stun buildup; lost on Heavy Stun or 4 s after the first hit taken. (1.0.0) [R-0056] [T]
- 1.0.0 notes: Turtle Charm makes you take 15% of damage from Blocked Hits (was 20%); small block passives now 8% increased Block chance (was 6%). (1.0.0) [R-0051] [T]
- PoB block = (shield base + flat) x (1 + inc) x more, capped at max. (1.0.0) [R-0054] [P]

### Resistances
- Fire/Cold/Lightning/Chaos resistances reduce that type up to a maximum; default max 75%, cannot go above 90%. (1.0.0) [R-0056] [T]
- Elemental resistances are lowered as you progress (campaign penalty). PoB's default config is -60% ("Endgame"), with -10% steps per "Act" label; chaos has no penalty in PoB. (1.0.0) [R-0054, R-0056] [T][P]
- PoB truncates fractional resistances and floors resistance at -200%. (1.0.0) [R-0054] [P]
- Penetration lowers resistance to at least 0% by default; Exposure lowers elemental resistances by 30% (can go negative). (1.0.0) [R-0056] [T]
- 1.0.0 notes: Exposure is -30% elemental resistances unless stated (was -20%). (1.0.0) [R-0051] [T]
- "Damage taken as" shifts (e.g. Chayula's Gift 20% physical taken as chaos) are applied before mitigation; each part is then mitigated as its new type. (1.0.0) [R-0054, R-0055] [P][T]
- Exposure is 50% less effective on Unique monsters, so -15% on a boss. PoB's generic exposure tick still
  starts from 20%, so it gives -10% on a boss preset. (1.0.0) [R-0231, R-0594] [T][P]
- Avatar of Evolution: 5% physical taken as fire, as lightning and as cold. Altered Flesh: 15% physical, 20%
  lightning and 20% cold taken as fire. (1.0.0) [R-0594] [T]

### Energy shield, pools and Mind Over Matter
- ES takes damage instead of Life; chaos damage removes twice as much ES; bleeding and poison bypass ES. (1.0.0) [R-0056] [T]
- ES recharge: 12.5% of max per second after a 4 s delay; any ES loss resets the delay. Life Recharge (Eternal Youth) uses the same numbers and is changed by ES recharge mods. (1.0.0) [R-0054, R-0056] [T][P]
- 1.0.0 notes: the "faster start of Energy Shield Recharge" item modifier now rolls up to 33% (was 55%); "per 1 Player level" mods (e.g. maximum ES) are now per 2 levels. (1.0.0) [R-0051] [T]
- PoB order per hit: allies that take damage first -> Aegis -> Guard -> ES (minus bypass, chaos x2) -> MoM mana share -> life prevention (Petrified Blood) -> Life to 1 -> Runic Ward -> rest of Life. (1.0.0) [R-0054] [P]
- Guard takes Hit damage before Life or ES; one Guard buff at a time; max Guard = 200% of max Life. (1.0.0) [R-0056] [T]
- Mind Over Matter (1.0, same as 0.5): "All Damage is taken from Mana before Life", "50% less Mana Recovery Rate". (1.0.0) [R-0055] [T]
- Partial sources: "4% of Damage is taken from Mana before Life"; Varashta's Intuition 100% of elemental; Harmony Within hit damage from mana while current mana > current life. PoB sums them, cap 100%. (1.0.0) [R-0054, R-0055] [T][P]
- PoB puts ES before MoM mana; the game text says only "Mana before Life". (1.0.0) [R-0054, R-0055] [P] (order vs ES not stated in game text)
- Eldritch Battery converts all max ES to max Mana and doubles mana costs; CI sets max Life to 1 and gives chaos and bleed immunity; Heavy Buffer: 5% of damage taken bypasses ES. (1.0.0) [R-0055] [T]
- Embrace the Night (new in 1.0): no Spirit; Nightguard (base 100, +10 per level) is reserved instead of losing ES or Life, for 5 s. (1.0.0) [R-0055] [T]

### Recovery
- Leech recovers over 1 s; one instance at a time; all leech removed when the pool is full; hits count as at most 40,000 damage; monster Leech Resistance rises with level. (1.0.0) [R-0056] [T]
- Vaal Pact: 50% more leeched, 67% slower, life recovery only from leech, leech not removed at full. (1.0.0) [R-0055] [T]
- Recoup returns a % of Hit damage taken over 8 s. PoB uses 8 s (4 s with a "4 second" flag); "% of physical damage prevented recouped" uses 4 s in PoB. (1.0.0) [R-0054, R-0056] [T][P]
- 1.0.0 notes: small recoup passives 4% (was 3%); 5 new Recoup Speed passives in the Druid area. (1.0.0) [R-0051] [T]
- Overflowing recovery can reach 1.5x the maximum. (1.0.0) [R-0056] [T]
- Sacrifice is loss of a resource that does not count as taking damage; Sacrificing Life cannot take you below 1. (1.0.0) [R-0056] [T]
- Low Life / Low ES = 35% or less of max. (1.0.0) [R-0056] [T]
- Zealot's Oath: excess life regen goes to ES, ES does not recharge. Scarred Faith: 5% of physical damage prevented recouped as ES per monster Power, no recharge, no ES regen, ES capped at armour. (1.0.0) [R-0055] [T]

## Conflicts

- None between sources. PoB fields for spell block, spell suppression and
  spell/attack dodge are PoE1 carry-overs with no 1.0 game text found.

## Gaps

- Whether self-inflicted damage (Trauma, life-cost skills, "damage to you"
  effects) is mitigated by armour and resistances in the 1.0 client: no game
  text; PoB assumes yes. Needs an in-game test.
- Whether ES is depleted before MoM mana in game (PoB: yes).
- The real 1.0 per-act elemental resistance penalty (PoB config labels only).
- Whether shield block applies to spells in 1.0 (PoB keeps a separate spell block).
- Exact game formulas for evade and deflect (PoB's are approximations).
