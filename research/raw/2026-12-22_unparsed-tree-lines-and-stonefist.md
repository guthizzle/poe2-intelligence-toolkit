---
id: R-0377
title: Every damage line PoB 0.27 leaves unparsed on the 1.0 tree, and Way of the Stonefist glove transforms
summary: Unparsed damage notables (frenzy-consumed extra x3, No Mercy...), Stonefist glove transforms, caster re-score.
source_type: pob-data
source_url: pob:fe64d19f40608af7595d4a737441c7651aa33e2f:src/TreeData/1_0/tree.lua + src/Data/ModCache.lua (headless scan); https://poe2db.tw/us/Fists_of_Stone
retrieved: 2026-12-22
game_version: 1.0.0c
captured_by: Invent powerful builds nobody plays (thread session)
---

## Capture

### 1. Tree lines PoB maps to nil (ModCache `{nil,...}`), damage-related

Scan: every stat line of every 1.0 tree node (tree.lua) checked against
ModCache.lua. Damage-relevant unparsed lines (PoB adds 0 for them):

- Viridi's Will / Solaris' Wrath / Lunaris' Despair (anointable notables):
  "Skills that have consumed a Frenzy Charge Gain 15% of Damage as Extra
  Lightning / Fire / Cold Damage". All three = 45% gain as extra for any
  Frenzy consumer (Spiral Volley, Eviscerate, Ferocity support users...).
- No Mercy: "Deal up to 40% more Damage to Enemies based on their missing Concentration".
- Leave No Trace: "Skills detonated by Detonators deal 20% more Damage".
- Price of Power (Lich): 40% more for spells consuming a Power Charge (also R-0375).
- Exhaust All Power: "Archon Buffs also grant 30% increased Critical Damage Bonus".
- Boon of the Beast: up to 80% increased Spell Damage for 8 s after Shapeshifting to human form.
- Congelation: "Fragment Skills deal 50% increased Damage" (second line).
- Prospero's Pact (Titan): third trap 66% chance for Lucky hits.
- Melting Flames: up to 10% increased Fire Damage taken.
- Danger Close: skills consuming Heat gain 15% as extra Fire.
- Way of the Stonefist (Martial Artist): glove transform (section 2), whole node unparsed.
- Archon nodes: Archon of the Storm = "Gain Elemental Archon after spending
  100% of your Maximum Mana"; Dominion = "66% less effect of Archon Buffs,
  no recovery period".

### 2. Way of the Stonefist (poe2db Fists_of_Stone page, client data)

Node text (tree.lua): "Gloves you equip have their Base Type transformed to
Fists of Stone while equipped, and their Explicit Modifiers are transformed
into more powerful related Modifiers; Ignore Attribute Requirements to equip Gloves".

poe2db lists 413 conversion mods ("Cultivated Stonefists Conversion") and 39
transformed uniques. Damage-relevant rare transforms (top tier shown):
- Adds X Physical/Fire/Cold/Lightning to Attacks -> "Attacks Gain (21-23)% of
  Damage as Extra <same type> Damage" (each element is its own family).
- Essence of the Mind -> (22-27)% more Attack damage while on Low Mana.
- Prefix "Damage Penetrates (9-15)% Elemental Resistances".
- Suffixes: (14-16)% increased Attack Speed, (30-34)% increased Critical
  Damage Bonus, +(1.7-2)% Critical Hit Chance, +2 to Level of all Melee Skills,
  (28-34)% increased Critical Hit Chance, Leech 9-9.9% phys as life.
- Defence prefixes stay about the same size (100% inc Ev/ES -> 92-100%, +149 life -> 140-159).

Notable transformed uniques:
- Dreamer's Benediction: "Hand of Chayula Echoes 1 additional times for each
  Curse on you; A random Curse is inflicted on you when you use a Skill,
  ignoring Curse Limit"; (13-23)% increased Damage per Curse on you; (61-97)%
  increased effect of Curses on you.
- Leopold's Applause: (15-25)% more Attack damage on Low Mana; Elemental
  Damage from your Hits is Resisted by the enemy's lowest Elemental Resistance.
- Idle Hands: 25% more Attack damage while on Low Mana, low mana = 50% or below.
- Killjoy: On-Kill Effects happen twice.
- Painter's Servant: 6-15% of each element as extra Physical.

### 3. Caster re-score on real caster gear (headless, gr.lua greedy supports)

Shell toad Stormweaver dev loadout 9 (curse gear): best spells Detonate
Living 1.47M, Arohongui's Bloodmoon 1.12M, Detonate Dead 0.78M, Comet 0.33M.
Shell Lich mana dev loadout {18} (2.12M as built): Detonate Living 4.42M,
Arohongui's Bloodmoon 3.93M, Detonate Dead 2.08M, Comet 1.17M, Bitter Dead
0.78M, Ball Lightning 0.71M; everything else under 0.6M.
- Detonate Living only hits enemies under the Culling Strike threshold (skill
  description), so it is an execute, not boss DPS.
- Arohongui's Bloodmoon: PoB scores each 0.4 s cast as a launch; the skill
  grows one moon per recast and launches after 1.3 s, so PoB's rate is high.

### 4. Hand of Chayula on Falling Thunder Invoker gear

Hand of Chayula (no supports fit the meta in gr.lua): 0.119M at 2.04 uses/s
(58k per strike); Falling Thunder on the same file with no supports 8.42M.
