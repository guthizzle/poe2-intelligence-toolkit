---
id: A-crit-attack
title: "Archetype template: crit or charge-spending attack (Eviscerate, Spiral Volley, Ice Shot)"
summary: Charge or mark engine feeding one big attack; dual weapon sets; the ladder's highest juice-ready DPS.
game_version: 1.0.0c
updated: 2026-12-21
status: current
confidence: likely
---

## When to use it

An attack that spends a resource (Frenzy Charges, a freeze, a mark) for a
large hit or burst, fed by a cheap generator, often on a second weapon set.
The 1.0 builds that clear the juice bar sit here (power-build round:
Eviscerate, Spiral Volley; V-0026). Examples and loops: meta/archetypes-1-0
(Master at Arms Engage -> Eviscerate, Deadeye Ice Shot / Spiral Volley).

## Job map (starting shell)

| Job | Slot | What fills it | Library |
|---|---|---|---|
| Generator | weapon set 2 skill | Engage + Greentusk (Parried -> Frenzy Charge) | meta/archetypes-1-0 |
| Spender (damage) | main attack, 5 supports | Eviscerate, Spiral Volley, Snipe | mechanics/damage-calculation |
| Clear | spender area or projectiles, Herald | Blazing Vortex, Herald of Ice | meta/archetypes-1-0 |
| Mobility | travel attack or Blink | - | - |
| Sustain | leech | life leech on the spender | mechanics/recovery |
| Defence | body armour, tree | evasion/deflection or armour + life | mechanics/evasion-deflection, mechanics/armour |

## Supports by job

- Spender: more damage per charge spent and attack speed (meta/archetypes-1-0
  lists the ladder's picks). Generator: speed and charge gain, not damage.
- Judge by job (build-craft/judging-supports); PoB scores the spender, not
  how often charges come back.

## Defence, resistances, rarity

- Cap fire, cold, lightning first (V-0025: the 6 Frenzy Darkray loadout at
  49% cold was refused). Rarity 100-150% (items/item-rarity). Max Frenzy
  sources: items/item-rarity (S-0243).

## Tree

- Path toward the spender's damage cluster and the charge notables; price
  every change with `python tools/tree_path.py swap`. Use pob-deltas rows
  (`python tools/ledger.py show pob-deltas --grep <skill>`) once they exist.

## Score it

- `juice_boss.py ttk`: ~7M PoB DPS for under 10 s on the full-juice city
  boss (endgame/juiced-map-boss). Ladder #10 Eviscerate and Spiral Volley
  reach it.
- Known misses: Ghost Dance with no spear (PV-0013); conditional notables
  (PV-0012).

- Build feel: the Frenzy Spiral ladder base presses 4 (Spiral Volley, Engage, Sniper's Mark, Elemental Weakness; `tools/build_feel.py`). Cut with investment: marks and curses onto triggers, then fold the generator in (build-craft/build-feel).

## Traps

V-0001 (safe meta pitched as new), V-0005 (rehash), V-0025 (uncapped res).

## Change log

| Date | Change | From |
|---|---|---|
| 2026-12-21 | Build feel line added (R-0322) | build-craft/build-feel |
| 2026-12-21 | Seeded from the power-build round and meta/archetypes-1-0 | V-0026 |
