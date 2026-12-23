---
id: "0004"
title: Use a real Lua runtime (lupa) to read PoB skill data
summary: tools/gem_catalogue.py loads PoB skill files with lupa because they are Lua code; check.py stays dependency-free.
status: accepted
date: 2026-12-11
---

## Context

PoB's skill files (`src/Data/Skills/*.lua`) are Lua functions, not data
tables: they use `SkillType.X`, `mod(...)`, inline functions and bit ops.
`tools/lua_table.py` only reads plain data tables (tree, stat descriptions).

## Decision

Dataset builders that need skill data run PoB's files in a Lua runtime via the
`lupa` Python package, with stub globals (`SkillType` returns the key name;
`mod`/`flag`/`skill` return plain tables) and the calculation-only parts
(statMap, baseMods, functions) dropped. `tools/check.py` and agents reading the
datasets need no dependencies.

## Consequences

- Rebuilding `data/skill-gems-1_0` needs `pip install lupa`.
- Stat text is rendered by a simplified port of PoB's stat describer; rare
  formats fall back to raw stat ids ("Undescribed stats").

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
