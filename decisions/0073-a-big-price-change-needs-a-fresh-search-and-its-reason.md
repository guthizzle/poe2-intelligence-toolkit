---
id: "0073"
title: A big price change needs a fresh search and its reason
summary: my_listings.py advise refuses a price over a third away from the last one without a search of the last 6 hours and why it moved.
status: working
date: 2026-12-31
---

## Context

In one evening the owner was told about 120, then 80 and 90, then 140 and 170 divines for the same two staffs. The middle prices rested on two saved asks each, called at least
as good. The owner's staffs were typed in without damage lines, so the tool worked their damage out without the runes (908 and 955), while saved listings show theirs with
runes (the site counts 994 and 1,059). A fresh search at the right damage found the next staff at 180.

## Decision

- `listings.py` works out damage and defences with the runes when a copied item shows none, as saved listings show them.
- `my_listings.py advise` compares a price with the last one told, or the ask when none was. More than a third away, it needs `--search` (a visit of the last 6 hours, or
  `browsed` for listings the owner looked at, holding items of that kind) and `--changed`, the reason, which then stands beside the price.
- Under a divine it asks nothing: a search costs more than the mistake.

## Consequences

- It checks that a fresh search of the same kind exists, not that its matches are close. That stays with whoever prices.
