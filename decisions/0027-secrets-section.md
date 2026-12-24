---
id: "0027"
title: Secrets have a library section of their own
summary: Secrets have a library section of their own, with one page per major patch.
status: accepted
date: 2026-12-23
---

## Context

The 1.0 secrets sat on one endgame page. Asked whether to leave them there, the owner said (2026-12-23) that each
major patch may bring secrets, so they get their own section.

## Decision

- New curated domain `secrets` (`research/curated/secrets/`), one page per major patch: `secrets-<patch>`.
- `endgame/secrets-1-0` is now `secrets/secrets-1-0`, with its text unchanged. Raw files, which are never edited, and the review log keep the old id.
- `governance/new-patch.md` has a step for it (12a).
- Easter eggs with no reward aren't kept (changed 2026-12-24 by decision 0032; they had a page, `meta/easter-eggs`).

## Consequences

- `tools/check.py` accepts the domain, and `get_mechanics` searches it last.
