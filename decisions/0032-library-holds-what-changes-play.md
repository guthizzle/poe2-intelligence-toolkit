---
id: "0032"
title: The library holds only what changes a build, craft, price or play
summary: A finding goes in the library only if it changes what an agent would build, craft, price or play.
status: accepted
date: 2026-12-24
---

## Context

A page was offered on where a loot filter's author gets their prices. It helps nobody play. The rules had asked for it: a
web lookup counted as a gap, a gap as work, two lookups as "build it", and a research job ended with a library page. No
step asked whether the finding was of use. The owner questioned it and approved this test (project chat, 2026-12-24).

## Decision

- Before anything is landed: does it change what an agent would build, craft, price or play? If not, it stays in the
  private lookup log or private notes (`governance/pipeline.md`, step 0).
- The wording that made filing the default is replaced, not topped up: CLAUDE.md, the agent brief, the research job,
  `gaps/README.md`, `gaps.py`, `task.py` and `land.py`. A research job may end with an answer and no page.
- Every web lookup is still logged. A gap can be marked `private`, and then repeats don't turn it into work.

## Consequences

- Pages that were in the library before this are judged by the same test. The owner saw that list and approved the cuts
  (project chat, 2026-12-24).
- Removed: `meta/easter-eggs`, `patches/leagues`, `meta/past-leagues-0-5`; notes S-0021, S-0208, S-0517; and, as a one-time
  exception to "raw is append only", R-0013, R-0015 to R-0019, R-0021, R-0022, R-0024 to R-0026, R-0212, R-0375, R-0376, R-0541,
  R-0542, R-0593 and R-0604. Their ids aren't used again; Git's history has the text. Ten pages were shortened.
- What past leagues played is for the private folder, not the library.
- No tool can judge the test. The reviewer checks it first (`governance/review.md`).
