---
id: "0047"
title: Crafts are worked out from tables, with every miss counted
summary: A route finder invents crafts from rules, weights and prices; no craft list or note is a source. Replaces 0043 and 0045.
status: accepted
date: 2026-12-29
---

## Context

Craft jobs started from lists of earlier crafts, so they repeated them and their errors. The owner approved an overhaul (chat, 2026-12-29): archive the old notes,
keep crafting in linked tables, and craft from first principles with data. A miss often leaves an item to salvage, sell or turn into another craft, and that has to
count. Missing data doesn't stop a craft: a safe assumption or what players use may stand in, marked as such.

## Decision

- `schema/craft.sql` holds what can be crafted, what each material and omen does, borrowed weights and sale counts. The app's rules are made from it.
- `tools/route_finder.py` explores what every material can lead to from every start on sale, and picks at each point the most valuable of going on, changing course or selling.
- A price is the lower of the model's and what the second cheapest listing at least as good asks, times what own sales of the slot brought.
- A route is judged on fresh dice and on the half of the listings it never saw. Without that it promised several times too much.
- Runs, places, branches and what each number rests on are rows (`craft_run` and the tables beside it), real tries too (`craft_try`). `tools/craft.py` is the only way in.
- A weapon class nobody can get (axes, claws, flails) is no gap. Swords borrow weights from maces of the same kind, marked borrowed.

## Consequences

- The craft lists, their seven tools and the five "for profit" library pages are gone from this copy. They remain in Git before this change (`ef9beae`).
- Tablet rolling has no tool for now: its odds were typed by hand. It comes back when there are counted rolls.
- Weights are community estimates, so are the odds. Own counts (`rolls.py`) correct them as they grow.
- The app still shows the old craft pages from the old files until its new pages are approved; they are hidden there.
