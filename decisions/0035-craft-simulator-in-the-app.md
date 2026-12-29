---
id: "0035"
title: The app simulates crafts, and each craft is a walkthrough it can play
summary: The Crafts page has a guided simulator: rules in the toolkit, odds and the owner's crafts in the private folder.
status: accepted
date: 2026-12-27
---

## Context

The owner asked for the Crafts page to show a craft's work flow and to work like Craft of Exile, but as a walkthrough, with a craft's
steps fed into the simulator, for anyone who has the toolkit. They picked the layout that shows one step at a time, and asked for the
full list of lines below it and for a way to record a craft of their own (project thread, 2026-12-27).

## Decision

- One rule book: `projects/craft-planner/sim.js`. Practice, chances and the 1,000 runs all go through it. It holds no data.
- A craft is a walkthrough: steps with what to use, and conditions that say where each result leads. Written steps for people stay beside it.
- What an essence, bone or rune adds comes from the game tables. `craft_sim.py check` refuses a step whose essence gives something else.
- Odds carry a label: certain, listed, estimate or not known. Bone reveals are always an estimate, since nobody publishes how often the bone's own lines come up.
- Recipe, walkthrough and practice are one page per craft: buy, make, sell. The to-do’s "Carry on" opens it at the step the owner is on (they picked this layout, 2026-12-27).
- The proof is made from the walkthrough too (`app/proof.js`): each step shows its target, weight, chance and currency to hit, worked out in the page, so they follow the prices.
- The weights are poe2db's, for personal use: `craft_sim.py build` writes them to the private folder, and no page file or commit holds them.
- What the owner records, and where a real item is in its craft, is kept in the app's store.

## Alternatives

- Linking to Craft of Exile: it can't follow a recipe with branches, and doesn't know the owner's crafts or prices.
- Computing chances in Python and showing the results: no practice, and nothing for an item that turns out differently.

## Consequences

- A new kind of craft needs a walkthrough written by hand; the usual weapon recipe gets one by itself.
- After a patch or new weights the data has to be built again. Item types without published weights practise with those of a similar type and say so.

## Since then

29 December 2026, working: the written walkthroughs are gone with decision 0047. The Crafts section guides a real item through the route finder's crafts instead
(`projects/craft-planner/README.md`). The practice bench and the crafts recorded by hand aren't in it. The owner hasn't confirmed the new view yet.
