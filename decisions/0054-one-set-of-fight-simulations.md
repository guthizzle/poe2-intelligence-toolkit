---
id: "0054"
title: One set of fight simulations, in three layers
summary: One engine plays every fight; hit rates, triggers and assumptions are rows; agents call named functions.
status: accepted
date: 2026-12-29
---

## Context

PoB gives a skill's damage at full strength. It can't count triggers, explosions, Haemocrystals, hits that land several times or later, or stored uses, and it counts bleeds
and poisons as if always at their best. Four tools each played a fight in their own way, and agents wrote dozens of throwaway simulations. On 2026-12-29 the owner asked
for one clear, set group of simulations as an extension of the PoB module, reused by agents, with storage, logic and serving kept apart (chat).

## Decision

1. **Storage.** `schema/fights.sql` holds what PoB leaves out, each row with its reason, source, and a low, likely and high reading; also every assumption that applies to all
   fights. How a build is played (its plan) and what a simulation answered are rows in the records database. An older `.fight.json` is taken in by itself.
2. **Logic.** `tools/fight_play.py` is the only engine. `fights.py`, `mana_fight.py`, `charge_budget.py` and `fight_average.py` use it and hold no loop of their own.
3. **Serving.** Agents call `simulate_fight`, `simulate_mana`, `simulate_charges`, `get_fight_rules`, `get_fight_plan` and `save_fight_plan`. Searches use `--average sim`.
4. The luck is fixed, so the same build gives the same answer. Every answer lists what it assumed and which parts it left out.

## Limits

It is a model, not a recording: no boss fight has been recorded to check it against yet. It can't play Temporal Rift, Time Snap, seals, Energy, clones or companions.
A skill it has no row for hits as often as PoB says. No saved build number was replaced: old numbers stay as they were until a build is judged again.
