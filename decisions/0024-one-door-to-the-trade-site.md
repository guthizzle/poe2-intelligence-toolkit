---
id: "0024"
title: One service on the owner's computer books and counts every trade search
summary: Trade searches are visits to the site's own page, booked with one local service, counted by an extension; default off.
status: working
date: 2026-12-23
---

## Context

A guard pasted into a browser tab and a request log kept by hand can't be relied on. The site's terms forbid
automated searches without written approval (S-0551), so searches must be off by default, counted in one place, and
stopped at the first refusal.

## Decision

- A search is a **visit**: a Claude session opens the site's normal trade page in the owner's Chrome and reads what it shows. It
  is booked first with `tools/trade_service.py`. The ledger is one SQLite file outside Git, and each booking or permission is a single
  transaction. A Chrome extension only counts requests; it sends none.
- 200 requests in 6 hours, for everyone together. No ledger or no service: no visits.
- A rate limit or a refused search stops everyone. A page that doesn't open stops nothing: the owner (2026-12-23) wants that left to the
  model making the visit, not to code here.
- A new installation is off, with the terms risk stated (governance/trade-access.md).
- What the official currency exchange feed covers is read from there (`tools/exchange_feed.py now`), which costs no
  trade request. It never covers rares or uniques.

This replaces the request count and the pasted guard of decision 0019. Its other rules stand.

**Changed the same day.** The extension first sent the searches itself, from the site's robots.txt page, which Claude chose without
asking. The owner: requests must not come from a bare robots.txt page and the Claude browser extension does it (the Claude one). That code is gone, and with
it unattended jobs, second looks at the same listings and reading the site's lists (`tools/trade_data_build.py`).

## Alternatives

- Playwright with a saved profile: a second browser and sign-in to keep alive, for no gain in reliability (not tested).
- Pasted guard with a shared file: two sessions can both read "10 left".
- A hosted database: needs an account and puts the history on someone else's computer.

## Consequences

- The owner's computer and Chrome must be on for searches. Cloud threads reach the service through that Chrome.
- A session has to be there for every search: 10 visits took about half an hour on 2026-12-23.
- Tests use a pretend page. The reader's first form made 18 real visits on 2026-12-23; `tools/trade_page.js` is a tidied copy that
  made 7 more the same day.
