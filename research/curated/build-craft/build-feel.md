---
id: build-craft/build-feel
title: "Build feel: fewer buttons for mapping as investment grows"
summary: Every loadout reports its mapping buttons (tools/build_feel.py); count should fall with investment, 1 is ideal.
domain: build-craft
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0245]
updated: 2026-12-22
reviewed: 2026-12-22 by Claude (separate session, not the owner)
---

The owner's rule (2026-12-21, **player**): build feel is part of build
priority. A build should simplify to fewer and fewer buttons to press while
mapping as investment grows; one-button mapping is the best feeling, but not
every build can do it. Bossing is exempt: press everything if that is what
kills a really tough boss. [S-0245]

## In short

1. Every loadout reports **mapping buttons**: the count and the names.
2. The count should not rise from one stage to the next (acts 1-6, early
   maps, midgame, endgame, super high investment), and should fall where
   investment allows. One is the ideal, not a requirement.
3. Bosses may use extra buttons: list them as bossing-only.
4. Feel sits beside damage, speed and survivability; it never overrides
   capped elemental resistances or the 100% rarity floor.

## Counting buttons

`python tools/build_feel.py <build.xml> [--boss-only "A,B"] [--auto "C"] [--press "D"]`
reads each skill set (loadout) of the PoB file and sorts every enabled
active skill. **inference** on the categories [S-0245]:

| Category | Counts as a button | Examples |
|---|---|---|
| press | yes | main skill, generator on the swap set, marks, curses, warcries, non-persistent travel skills |
| dodge | no: uses the dodge key | Blink (persistent travel) |
| set-once | no | persistent buffs, heralds, remnant and minion reservations, meta gems |
| triggered | no | skills in a Cast on X meta gem, on-kill explosions |
| default | no unless `--press` | weapon default attacks PoB adds (Parry, Bow Shot) |
| unknown | no until classified | tree or item skills not in data/skill-gems-1_0 |

Name skills fired by an item or ascendancy the tool can't see with `--auto`,
skills pressed only on bosses with `--boss-only`, and say why in the report.
Flasks and charms are not counted.

Report line per loadout:

> Endgame {4}: 2 mapping buttons (Spiral Volley, Engage); bossing adds
> Sniper's Mark, Elemental Weakness.

## Cutting buttons as investment grows

Ideas to check against the build's job map (build-craft/how-builds-work),
**inference**:

- Put curses and marks on a trigger (a meta gem or an on-hit source) once
  Spirit allows.
- Fold a generator into the main skill or let a persistent skill do it.
- Let clear come from triggered payloads or on-kill effects, so the main
  skill only has to hit.
- Swap a pressed buff for a persistent one.

Each cut is a change like any other: keep the job covered
(build-craft/review-checklist), and score it in both modes.

## Pitfalls

- Counting PoB's default attacks or set-once buffs as buttons.
- Cutting a button by dropping the job it did (clear, defence, mobility).
- Holding bossing to the mapping count: the owner allows every button there.
