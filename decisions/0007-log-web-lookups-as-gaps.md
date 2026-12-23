---
id: "0007"
title: Log every web lookup of game data as a harness gap
summary: Agents log web fetches in gaps/lookups.md; gaps looked up twice go to status.md; check.py enforces it.
status: accepted
date: 2026-12-16
---

Lookups are filed in the private folder since decision 0028; the register, log and `status.md` lines below are gone. The rule stands.

## Context

On 2026-12-16 the owner noticed that build-idea threads leaned on poe2db and
poe.ninja more than on the harness catalogues. The owner asked for the harness to
spot, by itself, the data agents keep fetching from the web so it can be
added locally. Nothing recorded those trips, so the same pages were fetched
by thread after thread.

## Decision

- `gaps/INDEX.md` is a register of gaps (`G-<slug>`): what is missing,
  where it should live locally, lookup count, last seen, status
  (open / planned / filled / wontfix).
- `gaps/lookups.md` is an append-only log, one row per kind of data per task:
  date, gap, game version, what the harness had (missing / incomplete /
  stale / not-used / unknown), what was looked up, source, who.
- `tools/gaps.py` (stdlib) appends rows, recounts the register and adds a
  `[web-gap]` line to `status.md` for every open gap at 2 or more lookups;
  closing a gap removes its line.
- `tools/check.py` fails when the log names an unknown gap, counts are stale,
  or a repeated gap is not in `status.md`.
- CLAUDE.md section 9 tells agents to check local data first and log every
  web lookup.

## Consequences

- Agents pay one command per web trip. The payoff is a ranked list of what
  to build next, backed by real use.
- `not-used` rows show local data agents failed to find, which points at
  index or summary problems rather than missing data.
- The count is per task, not per URL, so one big research task cannot swamp
  the register. Lookups that agents forget to log are invisible; the rule in
  CLAUDE.md is the only guard.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
