---
id: "0012"
title: Bossing is judged against a modelled full-juice map boss, not PoB's boss preset
summary: tools/juice_boss.py models a 1.0 full-juice city map boss; every build thread scores TTK and max hit on it.
status: accepted
date: 2026-12-21
---

## Context

The owner (2026-12-21) wants builds that favour mapping speed but kill fully juiced map bosses
easily, with real tablet and map mods, the atlas tree and so on: full juice,
as a rule for all agents. PoB has no waystone, tablet, atlas or city options and its Delirium
setting caps at 100% with pre-1.0 values (R-0290), so PoB's boss preset badly understates a
juiced boss (an unjuiced T16 map boss is 2.25M life; full juice is 17-27M effective HP, S-0239).

## Decision

- `tools/juice_boss.py` holds the model: client constants (R-0286) for boss life, rarity,
  resistances, Effectiveness/Toughness, tablet slots, waystone and tablet mods, atlas stats;
  Delirium from official/community evidence (R-0287..R-0289). Each constant cites its id.
- Default preset `full-juice-city`: T16, 6-mod waystone (Tough, Painful, Penetrating, of the Prism,
  of Exposure, of Buffering), 4 rare tablets (city slot) each with Challenger's and of Undertaking,
  Irradiated, The Journey Ahead: Effectiveness, Matriarch's and Patriarch's Power, Cartography,
  200% Delirium. The 4 random extra mods are reported as an expected and a worst case.
  Revised 2026-12-21 (S-0240, S-0241): the default is now a Vaal-corrupted 10-mod waystone (5+5),
  3 Delirium + Irradiated tablets (3 Delirium tablets restore full fog scaling, 0.5.3), and the
  Doryani atlas master; 56-72M effective HP. The 6-mod version is preset `full-juice-6mod`;
  `citadel-pinnacle` models Jamanra at Pinnacle of Power.
- `ttk` reads a PoB export (FullDPS, crit, resists, max hit per type), rescales DPS from PoB's
  enemy resistance to the juiced boss, and reports TTK and max hit in juice. Bars: 10 s easy,
  20 s acceptable (a harness default from the owner's "kill easily"; change if the owner sets another).
- Server-side inputs (Delirium per %, Overseer bonus, curse strength) use best-evidenced
  defaults and are settled by in-game test T-0032; results update the preset.
- Brief point 10, CLAUDE.md 8b and build-craft/review-checklist require it for every build review.

- Added 2026-12-23: preset `giga-juice`, the owner's "giga juiced boss" with about 30 modifiers on a map with about 20 (S-0553), and
  `tools/mana_fight.py`, which plays the fight use by use. The definition is ours and the owner hasn't confirmed it. A build made for
  that bar must keep its mana through the fight; the 10 s and 20 s bars stay with the default boss.

## Consequences

- Build threads report juiced TTK, not only PoB DPS. When a patch changes waystone, tablet or
  atlas data, rebuild the constants from dat-export and mark endgame/juiced-map-boss stale.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
