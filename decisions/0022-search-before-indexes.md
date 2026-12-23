---
id: "0022"
title: Agents search first, with an index built from the files on every run
summary: tools/find.py is the first step for any question; its index lives in memory, with no saved database or embeddings.
status: accepted
date: 2026-12-23
---

## Context

An assessment on 2026-12-22 measured how agents find things. Fourteen typical questions cost about 19 KB of reading each
through the indexes, against about 2.4 KB for a search plus the one section that answers it, and `gaps/lookups.md` holds web lookups of things the
harness already had. The owner approved the fix the same day: both stages, with agent instructions that search before browsing indexes or reading whole files and existing files kept as the source of truth, with no permanent database, embeddings or unneeded dependencies.

## Decision

- `tools/find.py` is the first step (CLAUDE.md section 1, brief point 1). The index chain stays, as the fallback.
- The index is SQLite's full-text search, held in memory and rebuilt from the files on every run, so it can't go stale
  against them. Nothing is saved. Python's standard library only.
- Every match shows its source kind, confidence, review state and game version. Curated pages rank above sorted notes, and
  raw captures come last. A warning is printed when the copy is behind origin/main.
- The pricing, listings and ledger tools are unchanged. Prices, modifiers and listings are not in the search.
- `tools/tests/find_questions.json` holds 31 real questions. 18 were used for tuning, 13 were set aside before the tool
  existed. GitHub's `check` runs them on every pull request.

The owner approved the merge on 2026-12-23: the search tool goes in, with unverified facts, the glossary's unknown version and
the uniques without stats labelled, the limits documented, and no embeddings or more complicated search yet. The search command is the first knowledge retrieval component, not the final interface of the whole harness.

## Limits, as measured on 2026-12-23

| Question set | Right answer shown | Top 3 | First |
|---|---|---|---|
| 18 used for tuning | 18 | 16 | 13 |
| 13 never used for tuning (7 messages, 6 thread titles) | 12 | 10 | 5 |

The second row had 4 first when the owner was shown it. A rewording of the culling page, not a ranking change, moved one question up.

- No conversational context: is the flask unused for much of this tree? finds nothing useful.
- Weak ranking: the right answer is usually shown but often not first, and a name inside a long question comes last
  (Lavianga's 8th, Detonator Skills 6th).
- Scores per question are in `tools/tests/find_benchmark.json`. Before merging a change to the search or its sources, run
  `python tools/tests/test_find.py --report`, which prints every question that moved against the last saved run, and
  save the new run with `--save "<what changed>"`. Saved runs are never edited or removed.

## Consequences

- It matches words, not meaning. A question that leans on the conversation around it ("this tree") or uses none of the
  page's words will miss, and the agent has to search again in the game's terms.
- A new page can push a right answer out of the results. The tests catch that for the 31 questions only. Fix the page's
  title or summary first, and the ranking second.
- Once the ranking is changed because of an unseen question, that question no longer measures anything: move it to
  `tuning` and add a new one.
- If the harness grows to where a run takes over 2 seconds (it is about 0.4 s now), look at caching again.
