---
id: "0072"
title: A prediction is held against what happened at its own time
summary: Sales, fights and crafts are compared by themselves with what we said before; what keeps missing files a gap.
status: working
date: 2026-12-31
---

## Context

The owner (2026-12-31): results must be easy for agents to read and feed the knowledge base; asking prices are the best there is, calibrated with own sales, but prices move,
so an old sale says little about what the same item is worth now. Fights and sales were saved already, but fights were compared only when somebody typed a command, and
`price_error.py` held every old sale against today's price.

## Decision

- `my_listings.py check` saves our price of each of the owner's items once a day while it is up (`price_told`). A sale is held against the price of its own day, and only
  the share between them corrects today's prices. Days from before this were worked out from the listings saved before each of those days.
- A sale without such a price, or from a day with under 2,500 saved listings, corrects nothing.
- A boss fight is held against the last final check from before it, at the character's level. Which build a character plays follows from the build marked as played and
  its class; `outcomes.py plays` says it where that isn't enough, and a guess never counts.
- `outcomes.py` keeps no numbers of its own. A stage with 5 fights whose middle lies outside 75% to 133% of the promise, or a kind of item with 8 sales usually off by
  2 times or more, files one tool gap. Once closed it opens again only when what came after misses too.
- A craft the screen reader followed is put together by `crafts.py`: the listing bought, each orb at the price of its hour, the sale, and the newest saved run from before it
  with the same base and lines. It counts only when none of these is missing, and a plan that fractures never does, as the screen doesn't show a fracture.
- A result of an in-game test must name the ledger row it became, or why it is no rule.

## Consequences

- Tested on sales it hadn't seen, corrected only with earlier ones, prices of the own day did as well as today's prices had, and both far better than no correction. The
  sample was small. The change matters once prices move; in the days tested they hardly did.
- Promised damage holds the whole plan against the game: gear the owner didn't have, how they played, and what map modifiers did are all in that number.
