---
id: "0001"
title: Governing structure of the harness
summary: Repository layout: raw → sorted → curated pipeline, indexed folders, sub-projects in projects/.
status: accepted
date: 2026-12-11
---

## Context

The owner wants a repository that gives agents a full working knowledge of PoE2,
with research landed raw, sorted, then curated, sub-projects that keep their
own structure inside the harness, and indexes good enough that agents read few
files and load little context.

## Decision

- `research/raw` → `research/sorted` → `research/curated` is the only path
  into the library. Raw is immutable, sorted collects claims per topic,
  curated is short and reviewed.
- Curated pages are grouped by domain (mechanics, skills, classes, items,
  crafting, endgame, patches), each with its own index.
- Structured catalogues live in `data/<slug>/` with a schema README, indexed
  in `data/INDEX.md`, separate from prose research.
- Sub-projects live in `projects/<slug>/`, copy `projects/_template/`, own
  their internal layout, and point at curated ids from `refs.md`.
- Every content folder has an `INDEX.md`; `tools/check.py` enforces
  coverage, front matter and id uniqueness.

## Consequences

- Agents answer from at most three files: root index, section index, page.
- Every addition costs an index edit; the checker makes the omission visible.
- Guesses (marked): domain list and 150-line page target are starting points,
  open to change after real use.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
