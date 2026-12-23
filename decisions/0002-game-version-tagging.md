---
id: "0002"
title: Game version tagging and stale pages
summary: Every research file states its game version; patches mark affected curated pages stale.
status: accepted
date: 2026-12-11
---

## Context

PoE2 mechanics change every patch (1.0.0 alone changed poison duration and
stacking). A library without versions silently goes wrong.

## Decision

- `game_version` is required front matter on raw, sorted, curated and data.
- Each patch gets a page in `research/curated/patches/` listing affected
  curated pages; those pages flip to `status: stale` until re-checked.
- The root index names the current tracked version.

## Consequences

Patch days create a known, listable re-check workload instead of hidden errors.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
