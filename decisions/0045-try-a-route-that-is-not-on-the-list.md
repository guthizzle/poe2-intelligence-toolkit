---
id: "0045"
title: A craft job also tries a route that isn't on the list
summary: Each craft job tests one new route, and no route is recommended before a retest on fresh rolls.
status: superseded
superseded_by: "0047"
date: 2026-12-29
---

## Context

An audit of the craft tools found that they rank and adjust known crafts, and that none invents a route. `governance/jobs/craft.md` starts every job from the
existing list, `craft_search.py better` changes one decision at a time, `craft_plan.py` has no desecration, `craft_routes.py` has no omens, essences or bones, and
`craft_profit.py pace` doesn't read the live craft list. So jobs keep recommending crafts that were already made.

A prototype that picks its own steps with the app's simulator showed a second problem: a search is too hopeful about the route it chose. One version promised a
profit and lost on new dice.

## Decision

Not in force until the owner confirms it:

- A craft job tests at least one route that isn't on the craft list, and records why it failed when it does.
- No route is recommended before it is played again on rolls it wasn't chosen with.

## Consequences

- Jobs take longer. A route finder for each slot, if the owner wants one built, would do the first rule's work.
- Failed routes are saved, so nobody works them out again.
- Once accepted, both rules go into `governance/jobs/craft.md`.
