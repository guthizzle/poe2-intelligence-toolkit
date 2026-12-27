---
id: "0034"
title: A Firefox add-on saves the listings the owner looks at
summary: Listings and own sales the owner sees in Firefox are saved once each, with price history and no names; it sends nothing.
status: working
date: 2026-12-26
---

## Context

Rares are priced from saved listings, and every search made to fill them costs requests. The owner looks at many listings anyway and
asked for a Firefox add-on that saves each with its price and time listed, without duplicates and without any work (project thread, 2026-12-26).

## Decision

- The add-on reads the replies to the page's own requests and passes them on unchanged. It makes no request, click or scroll.
- One entry per listing id. A new price or a changed item is history under that id; an unchanged one is noted at most once a day.
- The owner's own sales page is saved the same way (asked for on 2026-12-27), without buyers. The same item at the same time is one sale,
  whether browsing or a visit read it; an item sold twice is two sales.
- Firefox starts `tools/browsed.py` itself (native messaging): no open port, no key in the add-on, nothing to start with Windows.
- Seller names and searches are never stored. The owner's own listings are left out, since their asks are no evidence.
- These requests stay out of the trade ledger, which would book them to an open visit. The site's own count, read on each visit, has them.

## Alternatives

- Reading the page's markup, as `trade_page.js` does: gives "3 hours ago" instead of the time listed, and breaks with a redesign.
- A new address in the trade service: a restart ends a running allowance, and every change to saving would put the ledger at risk.
- A userscript: runs inside the page and would have to change the page's own requests.

## Consequences

- The site's terms forbid automated software without written approval (S-0551). Reading along isn't named there, and no approval exists either.
- What is saved is what the owner looked at, not a fair sample, so it never counts as a market trend.
- Mozilla has to sign each new version of the add-on, so what may change often sits in `browsed.py`.
