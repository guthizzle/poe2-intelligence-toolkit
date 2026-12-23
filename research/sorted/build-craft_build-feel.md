---
id: S-0245
title: "Build feel: buttons pressed while mapping"
summary: The build feel rule (fewer mapping buttons as investment grows, 1 ideal) and how buttons are counted.
domain: build-craft
from: [R-0322, R-0062]
game_version: 1.0.0c
status: curated
---

## Claims

- Build feel is part of build priority: a build should simplify to fewer
  buttons to press for mapping as investment grows. (1.0.0c) [R-0322]
- One-button mapping is the best feeling, but not every build can do it, so
  it is the ideal, not a hard requirement. (1.0.0c) [R-0322]
- Bossing is exempt: pressing every button to kill something really tough
  is fine. (1.0.0c) [R-0322]
- Persistent skills reserve Spirit and stay active once enabled; meta gems
  trigger socketed skills without a key press. (1.0.0) [R-0062]

## Inference (labelled on the curated page)

- A button is a key pressed regularly while clearing maps: pressed attacks,
  spells, marks, curses, warcries and travel skills. Persistent buffs, meta
  gems, triggered skills, on-kill effects and a travel skill that replaces
  the dodge roll add no key. Flasks and charms are left out of the count.
- Ways to cut buttons with investment: put curses and marks on a trigger
  (meta gem or on-hit support), fold a generator into the main skill, let
  clear come from on-kill effects or triggered payloads, replace a manual
  buff with a persistent one.

## Conflicts

- None.

## Gaps

- None: the count is read from the PoB file by tools/build_feel.py; what is
  bossing-only is stated per build.
