---
id: A-dot
title: "Archetype template: damage over time (poison, ignite, bleed, chaos DoT)"
summary: A hit applies an ailment or DoT that does the damage; chance and magnitude come first, PoB hit DPS misleads.
game_version: 1.0.0c
updated: 2026-12-21
status: current
confidence: likely
---

## When to use it

The damage is an ailment or degen (poison, ignite, bleed, Corrupted Blood,
Dark Consequences areas), not the hit. The owner has pushed this to extremes
before (0.39 s poison Assassin, Gas Arrow + Plague Bearer; V-0009).

## Job map (starting shell)

| Job | Slot | What fills it | Library |
|---|---|---|---|
| Applier (damage) | main skill | many hits that each roll the ailment | mechanics/poison, mechanics/ignite, mechanics/bleed |
| Chance | supports, tree, gear | chance to poison / Flammability / bleed chance | mechanics/chance-to-poison |
| Spread / clear | detonators, explosions, ground | Gas Arrow + detonator, ignited ground | mechanics/ignited-ground |
| Curse / debuff | curse or exposure | Elemental Weakness, Despair | mechanics/mitigation |
| Defence | gear, tree | ES or life layer | mechanics/energy-shield |

## Supports by job

- Applier: supports that add chance and ailment magnitude or hit rate; hit
  damage only matters as the base of the ailment.
- Read each ailment's limit and stacking rule (poison limit 1 by default,
  mechanics/poison) before scaling hit rate.

## Defence, resistances, rarity

- Cap fire, cold, lightning first (mechanics/resistances). Rarity 100-150%
  (items/item-rarity).

## Tree

- Ailment magnitude, duration and faster-damage nodes; price with
  `tools/tree_path.py`.

## Score it

- Set PoB's ailment config honestly (stacks, enemy moving for bleed).
- `juice_boss.py ttk` with the ailment's element.

- Build feel: count appliers, detonators and curses separately; detonators and curses are the usual cuts (build-craft/build-feel).

## Traps

V-0012 / C-0011 (exposure where enemies have no resistance), V-0007 (item
trick without an engine).

## Change log

| Date | Change | From |
|---|---|---|
| 2026-12-21 | Build feel line added (R-0322) | build-craft/build-feel |
| 2026-12-21 | Seeded from curated ailment pages | - |
