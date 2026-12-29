---
id: "0041"
title: Versions are picked blind when numbers don't settle it
summary: Versions that trade one thing for another are judged by somebody who doesn't know who made which; the tool measures and counts.
status: working
date: 2026-12-29
---

## Context

A new passive tree search raised its own score on four builds out of four. A judge who didn't know which tree came from which search preferred the old
one's on three of them, because the score left out a second skill, bonuses that end at 2 metres and passives that need you to move. After the fixes the
new search won three of four. The owner asked (chat, 2026-12-29) for that method in the toolkit, and to keep things quick.

## Decision

- `tools/blind_pick.py` hides which version is which, measures all of them the same way (`tools/situations.py`, `tools/build_check.py`) and opens the key only
  after the pick is saved. The build as it is now is always one of the choices. A pick is never changed.
- What a judge found and a program can find is a warning that `pack` prints by itself. A fault judges find more than once is reported by `score`, so that it is taught too.
- When one version is as good or better in every number and nothing speaks against it, or none differs by over 1%, no judge is asked.
- Worth it: before a changed tool that recommends other things reaches main, and for the last choice between whole trees, gear sets or builds that trade one thing
  for another. Not for single gems, items or passives. One judge, one round.
- Rounds are rows of the records database (`blind_pick`, `blind_version`, `blind_number`, `blind_fault`), with the version of the tool that made each.

## Consequences

- About half a minute per round to pack, up to a minute for a build that is slow to check, and the time of one judge.
- The key is only out of sight, not secret. A judge who knew something says so, and that pick is counted apart.
- It judges PoB's numbers and the game's text. It is no in-game test.
