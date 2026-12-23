---
id: "0021"
title: Label unreviewed knowledge, and check every pull request
summary: Unreviewed pages are usable if labelled, unconfirmed decisions are "working", and GitHub runs check.py on every PR.
status: accepted
date: 2026-12-22
---

## Context

An audit on 2026-12-22 found rules that didn't match practice. The library was "only through review" while all 71
pages were `reviewed: pending`; 16 decisions in daily use were still `proposed`; and the merge rule asked for green CI
that did not exist. The owner confirmed the fixes the same day: unreviewed library pages stay usable with their confidence labelled, most-used reviewed first, the 16 existing decisions count as working, not approved, unless explicitly confirmed, add the automatic pull-request check.

## Decision

- Pending pages may be used, with their confidence stated. Reviews go in order of use (`tools/review_queue.py`).
- Decisions get a `working` status. Of the 16, 0014 and 0015 record an explicit yes from the owner and are `accepted`; the
  other 14 are `working`.
- `.github/workflows/check.yml` runs `tools/check.py` on every pull request and on main.
- `tools/check.py` also checks the page counts in `research/curated/INDEX.md`.
- Questions are answered, not parked in `status.md`; in-game tests are queued only for a build the owner has picked.

## Consequences

- `status.md` holds one line for the review backlog instead of one per batch of pages.
- 0017 to 0020 were marked `accepted` by the threads that wrote them. Each quotes a request from the owner but no confirmation
  of the design, so they are `working` too. The owner named only the 16; extending it to these four is our reading of the rule.
