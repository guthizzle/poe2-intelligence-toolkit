---
id: "0061"
title: A craft is shown only after separate readers pass it
summary: A craft must fit one buyer and pass at least four separate readers before anybody is offered it.
status: working
date: 2026-12-30
---

## Context

The finder saved a mana ring that also wanted flat fire damage to attacks. It had asked which single lines make a ring dearer and added them up, so it had the money of a caster and of an
attacker for one ring. No ring like it was on sale. Its step also named a line that one saved listing happened to have. Twelve of its crafts were then read cold by an agent
that saw no reasons of ours: one passed. The owner asked for several reviewers for each craft, who don't talk to each other, on the craft and on the page (chat, 2026-12-30).

## Decision

- **One buyer.** Which lines go together comes from what top players wear (`tools/craft_buyers.py`): lines worn together far less than chance would have it have different buyers.
  An item is priced for the one buyer who pays most.
- **Nothing you may not have.** A plan is also played from starts with the same good lines and other worthless ones. A step on a worthless line says "any prefix you don't need", never its name.
- **A price others can't undercut.** An item sells for no more than the second cheapest listing of the base that the price model rates at least as high.
- **Faults are saved** with the run and block it: priced by a guess, loses more often than not, no profit if it sells for a third less without own sales, a single sure step anybody can do,
  lines of different buyers, lines no top player wears.
- **Readers.** `craft.py review <id>` prints what a reader gets. At least two judge the craft and two the page as it is shown, each alone. One fail blocks it. `best` and the app hold only what passed.

## Consequences

- Few crafts are offered, sometimes none. That is an answer.
- A new `find` of a craft makes a new run, which needs its own readers.
- Ladder characters stand in for buyers. A slot with too few read ones blocks nothing.
