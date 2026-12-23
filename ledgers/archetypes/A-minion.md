---
id: A-minion
title: "Archetype template: minions and companions"
summary: Minions or a companion do the damage; the player buffs, curses and survives. Spirit is the budget.
game_version: 1.0.0c
updated: 2026-12-21
status: current
confidence: likely
---

## When to use it

Minions (Infernalist swarms and skeletons) or companions (Spirit Walker
bear, tamed beasts) deal the damage; Spirit pays for them. The owner found Boss
Tamer meta boring (V-0001) but liked minion bombs via Dominate + Watcher in
the Dark (V-0004): pitch the cross-system version, not the ladder one.

## Job map (starting shell)

| Job | Slot | What fills it | Library |
|---|---|---|---|
| Damage | minion or companion gems (Spirit) | swarms, skeletons, companion | meta/archetypes-1-0 |
| Damage source for companions | player weapon | The Mórrigan's Balance copies main-hand damage | meta/archetypes-1-0 |
| Enabler | offerings, curses | Pain Offering | meta/archetypes-1-0 |
| Defence | life/ES reserved for Spirit | Beidat's Will / Hand | mechanics/spirit-reservation |

## Supports by job

- Minion supports by what the minion does (hits vs ailments vs explosions);
  PoB's minion DPS needs the right minion selected in the calcs.

## Defence, resistances, rarity

- Cap fire, cold, lightning first. Rarity 100-150% (items/item-rarity).
- Spirit budget: mechanics/spirit-reservation (campaign skulls, PV-0011).

## Tree

- Minion wheel or companion wheel notables (meta/archetypes-1-0).

## Score it

- `juice_boss.py ttk` on the minions' DPS; minion survival in juice is not
  modelled (unknown).

- Build feel: minion builds can map on 1-2 buttons once minions and offerings are set once; count command skills (build-craft/build-feel).

## Traps

V-0001 (meta minions pitched as new), V-0017 (a companion whose job is buffs
judged by its damage).

## Change log

| Date | Change | From |
|---|---|---|
| 2026-12-21 | Build feel line added (R-0322) | build-craft/build-feel |
| 2026-12-21 | Seeded from meta/archetypes-1-0 | - |
