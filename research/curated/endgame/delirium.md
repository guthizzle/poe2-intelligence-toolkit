---
id: endgame/delirium
title: Delirium in 1.0 maps: mirrors, fog banks, Simulacrum and how it scales monsters
summary: Mirror fog, fog banks 10-200%, boss 100%, Simulacrum; 0.5.3 halved scaling, 3 Delirium tablets restore it.
domain: endgame
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0239, S-0240, S-0241, S-0607]
updated: 2026-12-28
reviewed: pending
---

## In short

A **Delirium tablet** puts a Delirium Mirror in its next 10 maps (waystone tier 6+). Walking
through it starts a fog ring you must stay inside; monsters in fog gain Delirium mods and drop
splinters. On the Atlas, **fog banks** spread over groups of maps: each starts at **10%**
deliriousness and rises for every map in the bank as you kill rares (+1%), uniques (+3%) and
finish maps (+10%); at **100%** one map becomes a **Simulacrum**, and banks can be pushed to
**200%** [S-0241]. Higher deliriousness means more monster damage and Toughness, more monsters
and mods, and better drops; the game shows no numbers [S-0241]. **Map bosses in Delirium are
"always 100% delirious"** (0.5.0) [S-0241].

## How it scales (best evidence)

- 0.5.3 **halved** fog scaling, and made **Delirium tablets scale it back: three Delirium
  tablets give the old (full) scaling** [S-0241]. One tablet (or a bank map with none) = half.
- Pre-0.5.0 player measurement: 100% delirious = x2 Toughness (+1.0 per 100%) [S-0239]. 0.5.0 then
  cut the bonus by an unstated amount, so these are upper bounds. Taken as the full value: **+0.5 Toughness per 100% with 0-1 Delirium tablets, +0.75 with 2 (linear
  inference), +1.0 with 3 or more**. Damage: +15% / +22.5% / +30% increased per 100% (PoB's
  pre-1.0 30% as the full value) [S-0239] [S-0241]. Unverified; in-game test T-0032 part A.
- At 200% with 3 Delirium tablets that is x3 Toughness and +60% damage; with one tablet x2 and
  +30%. Model: endgame/juiced-map-boss.

## Raising deliriousness

| Source | Effect |
|---|---|
| Fog bank kills and completions | +1% per rare, +3% per unique, +10% per map, for all maps in the bank |
| Liquid Emotion waystone enchant | players 7-50% Delirious in that map |
| Tablet suffix of Madness | 15-30% increased deliriousness applied to players |
| Atlas Recurring Nightmares | fog spread choice (Always the Same / Always Different) |

Client constants: fog starts at 10, base max depth 100 before modifiers, Simulacrum unlocks at
100 [S-0241].

## Simulacrum and the pinnacle

- Simulacrum: 7 waves, 100% to 200% Delirious (0.5.3 fix); wave choices add danger and reward
  (Escalating Threats +1 area mod, Apex Predators +1 boss, Pure Emotions +packs; e.g. +50% final
  Effectiveness, +30 elemental resistance, +20% life) [S-0241].
- Grand Mirror maps reflect the map boss; killing both spreads fog to nearby maps [S-0241].
- Pinnacle key **Raven's Reflection**, used at the Mirror in the Withered Willow
  (endgame/pinnacle-bosses). Tree points: maps near the Withered Willow + 3 per pinnacle kill.

## Atlas tree (31 points)

Boss-related: Come on! Face me! (+25% boss chance); "I'm not afraid of you!" is not in the 1.0.1 tree. Leave out
"I know your childhood fears…": it turns 20% of Liquid Emotions into cheap Ancient ones [S-0607]. Rewards: 16 small Grand Mirror chance nodes, emotion
drops, Simulacrum splinters. Are you sure you want to do that? no longer doubles tablet effect
(removed 0.5.3; now a Delirium Mirror in Grand Mirror maps) [S-0241].

## Pitfalls

- R-0288 dates "map bosses always 100% delirious" to 0.4; it is 0.5.0 [S-0241].
- PoB's Delirium option (100% = 80% less damage taken) is older than both reductions [S-0239].
- Guides saying "tablets have double effect in Grand Mirror maps" are pre-0.5.3 [S-0241].

## Open questions

None open. The per-% numbers are server side; best answer above, settled by T-0032 part A
(run it with one and with three Delirium tablets). A boss inside a 200% bank is modelled at 200%
(the harsher reading of "always 100%"); T-0032 part A2.
