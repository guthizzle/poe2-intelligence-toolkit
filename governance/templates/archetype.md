---
id: A-<slug>
title: Archetype template: <build type>
summary: <one line, under 120 characters>
game_version: <e.g. 1.0.0c>
updated: YYYY-MM-DD
status: current | stale
confidence: confirmed | likely | unverified
---

A known-good starting shell (ledgers/README.md section 6). It points at the
library and ledgers; it never copies them. Improve it at the end of every
post-mortem of this type and log the change below.

## When to use it

<what kind of build this is, and what it isn't>

## Job map (starting shell)

| Job | Slot | What fills it | Library |
|---|---|---|---|

## Supports by job

<per job: what a support must add; first picks; traps (ledger rows)>

## Defence, resistances, rarity

<defence layer; res cap plan (75% fire/cold/lightning first); 100-150% rarity plan>

## Tree

<regions and keystones to path toward; price changes with tools/tree_path.py>

## Score it

<PoB config; tools/juice_boss.py ttk; bars; build feel: mapping buttons per stage
(tools/build_feel.py) and how they come down; known PoB misses (PV- rows)>

## Traps

<verdicts and broken combos that hit this type, by id>

## Change log

| Date | Change | From |
|---|---|---|
