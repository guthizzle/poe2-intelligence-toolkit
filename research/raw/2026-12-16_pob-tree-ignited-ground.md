---
id: R-0042
title: PoB 1.0 passive tree: every node touching Ignited Ground or ground surfaces
summary: All 5422 1.0 tree nodes (506 ascendancy) at PoB 3d6df1a: none create Ignited Ground; 3 notables interact.
source_type: pob-data
source_url: pob:3d6df1a:src/TreeData/1_0/tree.lua
retrieved: 2026-12-16
game_version: 1.0.0
captured_by: thread "Find all fiery ground sources"
---

## Capture

Parsed every node's stats. "Ignited Ground" appears in two nodes:
- Flamewalker (62963), notable, anointable: "Gain 15% of Damage as Extra Fire Damage while on Ignited Ground", "40% reduced Magnitude of Ignite on you".
- Desert's Scorn (37967), anoint-only notable: "Enemies standing on Ignited Ground take 25% increased Cold Damage", "Enemies standing on Chilled Ground take 25% increased Fire Damage".
General ground scaler: Coagulation (9290), notable: "20% more Area of Effect of Ground Surfaces you create" (plus bleed magnitude applying to Blood Ground).
No node, keystone or ascendancy node creates Ignited Ground. Invoker nodes create Chilled and Shocked Ground; no fire equivalent. No node grants ground duration, ground immunity, or "boosted by elemental ground".
0.5 to 1.0 diff (D-passive-tree-diff-0_5-to-1_0): no node lost burning-ground creation; Flamewalker and Desert's Scorn unchanged; Coagulation is the reworked Rusted Pins.

## Capture notes

PoB 0.26 dev commit 3d6df1a, fetched from raw.githubusercontent.com. Node ids are PoB tree ids.
