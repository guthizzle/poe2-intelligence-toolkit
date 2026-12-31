---
id: D-conditions
title: Conditions, what brings them about and what they switch on, 1.0.1
summary: Every state the game's lines wait for (Surrounded, Blinded, Ignited, Low Life ...), with what makes or eases it and every line it switches on.
game_version: 1.0.1
rows: 143
source: pob-poe2 b949cfc's own line reader over this repository's uniques, passives, modifiers, runes and gems, via tools/conditions_build.py
updated: 2026-12-31
---

> **The table is not in Git.** First setup builds it, and `python tools/get.py conditions` does it again at any time. On Windows it comes with your saved tables.

Path of Building counts nothing for a line whose condition is off, so a search that tries one item or passive at a time never finds a pair such as Constricting Command
and the Surrounded notables. This says which pairs there are. Ask `python tools/packages.py list "surrounded"`, or the tables `condition`, `condition_enabler` and
`condition_payoff`. How much of a fight each holds is `condition_uptime` in `schema/fights.sql`, by hand and with its reason.

**What it can't see.** A line PoB can't read is sorted by its words (`pob: 0`), and one with unusual words is missed. What a skill does by itself, such as an ignite from
a fire hit, is no enabler here. A way through two steps, such as damage to yourself that then ignites you, isn't found either.

## Schema (`conditions.jsonl`)

| Column | Meaning |
|---|---|
| id | `surrounded`, or `enemy-blinded` for a state of the enemy |
| who | player or enemy |
| rule | PoB's explanation, where the glossary has no entry |
| setting, label | PoB's own tick for it; empty when PoB works it out by itself |
| keyword | The glossary's entry |
| enablers | Each with `does` (makes, eases, turns, prevents), `amount`, one owner (unique_id, node, gem_id, modifier_id or item), the line, and `pob` |
| payoffs | The same without `does` and `amount` |
