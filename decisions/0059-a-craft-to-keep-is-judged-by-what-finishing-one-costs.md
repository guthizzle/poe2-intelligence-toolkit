---
id: "0059"
title: A craft to keep is judged by what finishing one costs
summary: For gear somebody keeps, crafts are ranked by what it costs until one is finished, failures begun again.
status: working
date: 2026-12-30
---

## Context

The route finder judged every craft by its profit a try. For gear the owner wants to wear that says the wrong thing: a try that ends in a failure isn't the end, they
buy a new base and begin again. From a white base it said "0%" or found nothing. The owner crafts the gear of a build they play (chat, 2026-12-29), so agents needed the answer from a tool.

## Decision

- `craft.py find ... --own` minimises the average cost until one is finished. A failure is sold for what it brings, or counts as nothing where too few saved listings price it.
- That cost is worked out by one rule: a finished one is worth exactly what finishing one costs. With that worth a try neither gains nor loses, so starting over is no
  use of its own in the engine: at any point it is beaten by going on, or it isn't. The finder begins with a worth far too high, plays the plan, takes what it really cost
  as the next worth, and repeats.
- Such a run is kept with the others (`finish` and the columns beside it in `craft_run`), is shown by `show`, and is never listed among crafts that make money.
- `next` on the real item takes the same aim and that cost (`--own --sells`), and says go on, start over or finished.

## Consequences

- The answer always names what buying one costs, when a saved listing is one already: crafting is often dearer.
- Rare finishes make the number wide: it is printed with its error, its middle and what 1 in 10 pays more than.
