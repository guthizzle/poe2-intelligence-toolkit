---
id: R-0290
title: PoB 0.27.0 enemy config: Delirium option, boss presets, monster constants
summary: PoB Delirium caps at 100% (80% less damage taken, 30% inc damage, pre-1.0); default enemy is Pinnacle, 50% ele res.
source_type: pob-data
source_url: pob:fe64d19f40608af7595d4a737441c7651aa33e2f:src/Modules/ConfigOptions.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Model fully juiced map bosses (thread session)
---

## Capture

`src/Modules/ConfigOptions.lua` at the pin:

- `deliriousPercentage`: list 0/20/40/60/80/100%; at 100%: enemy `DamageTaken` MORE -80 and
  `Damage` INC 30 (20% steps: -16/+6, -32/+12, -48/+18, -64/+24). Tooltip: "Delirium scales enemy
  'less Damage Taken' as well as enemy 'increased Damage dealt'".
- `enemyIsBoss`: None / Boss ("Standard Boss") / Pinnacle / Uber, `defaultIndex = 3` (Pinnacle).
  Boss: ele res placeholder 30, chaos 0, enemy damage per type = monsterDamageTable[level] * 1.5 *
  stdBossDPSMult (4/4.40), extra poise +213% "Map Boss". Pinnacle: ele res 50, level at least 82,
  damage * pinnacleBossDPSMult (8/4.40), pen 15/5.
- `enemyMaxResist` check: "Enemy Max Resistance is always 75%" (else configured resists raise max).

`src/Data/Misc.lua`: `data.monsterConstants` base_maximum_all_resistances_% = 75,
base_critical_hit_damage_bonus = 30; monsterLifeTable / monsterDamageTable equal the client's
DefaultMonsterStats (R-0286). PoB has no waystone, tablet, atlas or city options.

## Capture notes

PoB's delirium values are older than the 0.4 reduction and the 0.5.3 halving (R-0287, R-0288).
