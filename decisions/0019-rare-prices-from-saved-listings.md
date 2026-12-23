---
id: "0019"
title: Rare prices come from saved listings, with one shared request count
summary: Price rares from saved listings first, then one broad search per slot; one request count for all threads and browsers.
status: accepted
date: 2026-12-22
---

> The request count and pasted guard below are replaced by decision 0024. The rest stands.

## Context

Market lookups must use few requests. One plan had 57 narrow searches, one per mod combination, plus 45 repeats: 159 requests. It saved asks
under a search's name, so no other question could be answered from them, and each browser counted only its own requests.

## Decision

- `tools/listings.py find` answers from saved listings first. A live search needs the owner's go-ahead and a decision it changes.
- One broad search per slot, newest first, 40 full listings kept with every mod, then split by mod offline.
- What sells is learned by checking the same listings again, only in slots that might pay.
- One request log was the count (now the ledger of decision 0024); the guard is told about other browsers with `tradeSeed`.

## Consequences

- The same slots cost 31 requests instead of 110 or so, and later questions about them cost none while the data is fresh.
- 40 listings give a price range for common mods, not for rare pairs of mods or for the best items, which need their own search.
- A thread that forgets `listings.py used` hides its requests from the others. The site's own count is still read as a backstop.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
