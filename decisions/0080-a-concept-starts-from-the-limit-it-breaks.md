---
id: "0080"
title: The search for a concept starts from the limits every character lives under, and what breaks each
summary: limits.py maps what breaks cooldowns, costs, recovery and more; a build that breaks none is called ordinary, not refused.
status: accepted
date: 2027-01-02
---

## Context

The owner asked that agents learn what makes one build of theirs so strong: a button that should wait ten seconds doesn't, each press fills half the pool that keeps them alive, and that pool is damage too. Our searches compared damage
on drafts, where such a build looks ordinary, so they found neither it nor others of its kind. The owner added that those three things are only the story of that build: the game has basic limits, and whatever breaks one while it
scales something else becomes absurd. It isn't always about Path of Building's numbers.

## Decision

- **`tools/limits.py` holds the map**: the limits (cooldown, cost, recovery, the size of a hit, time, trigger gaps, maximums, one stat one job, conditions, the enemy's defence, hands and sockets, reach), and for each every piece that breaks or
  bends it, read from the game's text each time. So it grows with a patch by itself. A limit nobody listed yet is a row in `LIMITS`.
- **`--skills` asks it of every skill**: what frees it from its own limit, and what one press gives back of a whole pool, beside what the same piece takes.
- **The prompt's idea part starts there** and stays as long as it was. What the map answers came out of it ("what holds a strong bonus back", "which state can be always on").
- **It is no minimum and no checklist.** A build that breaks no limit can be good; it is called an ordinary build, and the owner is told so. Both build readers are asked the question.
- **An idea of this kind isn't dropped for a weak first draft**, only for a link that its game text breaks.

## Consequences

- It reads words. It can't tell whether a stun comes on every press, adds up pieces that exclude each other, and its share of a pool from Rage rests on an assumed maximum of 60.
- Blind test, two agents that had seen no build, character or note: both reached the loop that started this from the map alone, one first and one second in their list. Two agents that had read about it in saved notes don't count.
- Faults those four named and that were mended: pieces paid by Rage burned, costs that become damage, a rune that left the game, the cheapest rows hidden behind plain modifiers. Open: passives have no page of their own, and
  drawbacks of a piece in `engine.py`'s lists aren't shown beside it.
