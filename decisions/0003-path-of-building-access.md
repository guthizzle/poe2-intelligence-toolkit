---
id: "0003"
title: Access Path of Building (PoE2) through a pinned sparse checkout
summary: PoB PoE2 data is pinned by commit and fetched sparsely into vendor/; local install paths sit in local/paths.json.
status: accepted
date: 2026-12-11
---

## Context

The owner has Path of Building (PoE2) installed and wants the harness to clone it
or reach it quickly. PoB's repository holds the game data it calculates from
(src/Data: skills, supports, uniques, bases, mods; src/TreeData: passive tree),
which is the most exact machine-readable PoE2 data source available. The full
repository is about 820 MB, mostly tree art.

## Decision

- Do not vendor or submodule the whole repository. `tools/pob_sync.py` does a
  shallow, sparse, blob-less fetch of only data paths (~35 MB) into
  `vendor/pob-poe2/`, which is git-ignored.
- `vendor/pob-poe2.lock` pins the upstream commit, PoB version and the game
  version it matches, so every fact taken from PoB is reproducible.
- Moving the pin is an explicit step (`--update`) committed like any change.
- The installed PoB app and saved builds are reached through a git-ignored
  `local/paths.json`, for tools that run on the owner's machine (e.g. reading a
  saved build's XML). Nothing on the machine is changed by the harness.
- Datasets in `data/` are generated from the vendor checkout by tools, so
  agents read small indexed tables instead of Lua.

## Consequences

- Cloud sessions and the owner's machine see the same pinned data.
- PoB is a community calculator: its data is close to the game but can lag or
  carry modelling choices. Raw entries from it are `pob-data`, and curated pages
  still need `confirmed` from official sources or in-game tests.
- Guess (marked): the default install and builds paths in
  `local/paths.example.json` are typical Windows locations, not checked on
  the owner's machine.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
