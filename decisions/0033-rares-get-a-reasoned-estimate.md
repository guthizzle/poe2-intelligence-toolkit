---
id: "0033"
title: A rare gets a reasoned estimate with its factors shown, not a refusal
summary: A rare is priced from several factors; what is missing is named, and an agent may change one with evidence.
status: accepted
date: 2026-12-25
---

## Context

A staff was priced about six times too low from staves without its main modifier. The first repair refused a price whenever no
saved listing had that modifier. The owner pointed out that this leaves the real problem: agents should be able to infer a value
from limited market data and everything else the toolkit knows (project chat, 2026-12-25).

## Decision

- One command, for any agent or user: a copied item in, an estimate, a range and a table of factors out. The owner approved that
  table (project chat, 2026-12-25).
- What the data lacks is named, with one line that the agent has to make its own decision.
- An agent that disagrees changes one factor and gives its evidence. The change is kept and shown beside the later sale.
- Listings, sales and the ladder are never shipped. The command learns from what its own copy has saved. The ladder only adds
  who wears the base, so the price doesn't need it.

## Consequences

- Replaces the refusal in `task.py finish`: a price job needs this command's result, and a result with a missing line must be called an estimate.
- Measured on 1,307 saved listings, each priced from all the others: the first version was typically 1.66 times off and 1 in 5 over 3.9
  times, the second (a Gaussian process, `tools/value_model.py`) 1.5 and 2.6. **On 101 listings found by later searches they did equally
  well: 1.68 and 2.5 against 1.64 and 2.9.** So saved listings flatter a method, because the other results of the same search are still
  there. Judge the next change on new searches, priced before they are added.
- The second version stays for what the first couldn't do: it says how unsure it is of each item. True matches bring the same items
  from 2.6 times off to 1.34. Two like items' asks already differ by about 1.35, so more like listings will help more than more method.
- Asks aren't sales, and real sales went well below them. So the command also shows what sells quickly, from the owner's own sales in
  the private folder. `item_value.py test --sales` measures that; the figures stay private.
- An estimate typically over 1.65 times off is called too rough to list by, with the one search that settles it.
- The cost to make doesn't follow the asks (correlation 0.03). It is shown but only counts when there is nothing else. A copy without
  saved listings is then no better than a guess of 10 divines for everything (both about 2.7 times off). One search of 10 to 20 listings
  of the item's own kind is enough to start.
- What each line adds to builds was measured in Path of Building on 56 builds (one more spell level: 16% more damage, a ring's cast speed
  7%, its spell damage 3%) and tried as a demand factor. The estimates got no closer, so it isn't used. Marking lines that only drop from
  special sources did help: +1 spell rings went from 20 times too low to 8. They still need a search.
