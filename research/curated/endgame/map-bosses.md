---
id: endgame/map-bosses
title: Map bosses, Powerful and Deadly Map Bosses, and Citadel bosses (1.0)
summary: Map boss 250% life; Powerful: about twice that from tier 11; Citadel bosses 297-608%, Pinnacle of Power x2.
domain: endgame
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0239, S-0240, S-0611]
updated: 2026-12-29
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Every map has a **Map Boss**, a Unique monster (+2800% life, -35% damage from rarity) with a
median **250% life and 250% damage** multiplier over the 125 regular atlas bosses [S-0239].
**Powerful Map Bosses** (from the Overseer tablet, Hilda's Mighty Prey, Blood on the Stones,
Gateways) are "even more difficult" and often drop a waystone one tier higher; **Deadly Map
Bosses** are specific Powerful bosses in specific maps with special drops (uniques, Lineage
Supports, pinnacle access). **No client table gives Powerful or Deadly bosses any life, damage
or Effectiveness number** [S-0240], but plan for **about double life from tier 11**: Geonor and his wolf
measured 2.0 times the tables' life in a tier 13 map, and one site says so of Powerful bosses [S-0611]. **Citadel bosses** are much bigger: up to 608% life [S-0240].

## Citadel bosses (area level 80, T15+ waystone)

| Citadel (city faction) | Boss | Life % | Damage % | Resistances |
|---|---|---|---|---|
| Copper (Faridun) | Jamanra, the Abomination | 608 | 200 | fire 45, lightning 45, cold -15; +200% shock chance |
| Iron (Ezomyte) | Count Geonor, then Geonor, the Putrid Wolf | 297, then 459 | 280 | cold 45; freeze bonus |
| Stone (Vaal) | Doryani, Royal Thaumaturge, then Doryani's Triumph | 297, then 459 | 300, then 450 | fire 45, lightning 45 |

Same monster rows appear in the Enigma Chamber quest fights and when a city adds the citadel
boss (Civil Contentment 20% when invaded, Lord of the Runes 5% from circles) [S-0240].

- **Pinnacle of Power**: a citadel boss that reached it has **double Effectiveness** (x2
  Toughness), drops double Crisis Fragments and an extra Lineage Support. With History of the
  Precursors: Citadels, city Powerful bosses improve the nearest citadel [S-0240].
- At full juice and Pinnacle of Power, Jamanra is about **8M life + 2.2M ES behind x27
  Toughness (~270M effective HP, a ceiling; the tool's low end is 126M)**: `python tools/juice_boss.py boss --preset citadel-pinnacle`.

## Other boss scalers

- Atlas Difficulty (keyword): more damage and life, "above 4 has no additional effect"; values
  server side [S-0240].
- Atlas corruption: Deadly areas +20-30% final damage, -20 to -30% final life; Vital +40-60%
  life, -20 to -30% damage [S-0240].
- Hilda's Lethal Adaptation: unique monsters +40% Effectiveness if modified (Cruel Hegemony or
  of Contest adds the modifier) [S-0240].

## Pitfalls

- "Overlord's" boss mods (+20-30% boss damage) are legacy or special-map rows, not in the 1.0
  waystone pool [S-0240].
- Pinnacle bosses (Arbiters, Aberration, ...) have 990% life; see endgame/pinnacle-bosses.

## Open questions

None open. Powerful-boss combat bonus: best answer is double life from tier 11, fairly sure (that Geonor was marked
Powerful isn't shown) [S-0611]; `python tools/boss_kills.py show` measures more bosses. In-game test T-0032 part B compares a normal and an
Overseer boss of the same map.
