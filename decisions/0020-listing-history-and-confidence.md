---
id: "0020"
title: Listing history, price confidence and trends
summary: Keep every look at a listing by its id, value rares only from strong matches, never call a missing listing sold.
status: accepted
date: 2026-12-22
---

## Context

The owner (2026-12-22) asked for a history of listings, valuations that say how far to trust them, and price trends, with
correctness and data integrity ahead of sophisticated features and no more trade requests. The store of decision 0019 threw
away mod tiers, corruption, quality, runes and implicits, and a recheck dropped the price it had just read, so a repriced
listing looked unchanged. `find` gave a middle price from anything that matched a few words. The same day, "any crossbow
with 800+ DPS" gave 50 div for one that close matches put at 70, and two near copies of a staff asked 4 and 20 div.

## Decision

- The store stays `data/prices/<day>/listings.tsv`, one row per look, append-only. The same requests now fill it further.
- **Identity is the listing id, nothing else.** The owner: keep listing identity separate from item similarity.
  Items that look the same keep separate histories and are never reported as one listing's price change. Only when two
  such listings were never up at the same time is the older left out of a sample, as a possible relist, and the tool says so.
- A valuation needs three strong matches. Approximate ones are shown apart and never make one. Limits: data/trade/README.md.
- A price change is the same listing asking a new price in its own currency. A change of exchange rate is not one. Market
  movement compares the medians of two runs of one search with the same price limits, and is always called an estimate.
- A listing that is missing is "disappeared". No tool or page calls it sold.

## Consequences

- Most rares with five or six mods will have no strong match, so "no valuation" will be common. `--mod` with the mods
  that matter gives more matches, at medium confidence at best.
- The limits (10% on rolls, 3, 5 and 10 matches, 1.5x and 2.5x) are judgements made before any listing was saved. Check them
  against real asks once a few hundred are in.
- Seller names are not kept, so several listings from one seller count as separate evidence.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
