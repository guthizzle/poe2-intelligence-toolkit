---
id: "0008"
title: Ladder meta snapshots from poe.ninja, and a curated meta domain
summary: Dated poe.ninja builds snapshots land raw, build into data/ladder, and feed a new curated meta domain.
status: accepted
date: 2026-12-20
---

## Context

The owner asked (2026-12-20) for a catalogued meta snapshot so agents can see how
current builds actually play in 1.0: skills, supports, ascendancies, key
uniques and keystones, defences, and the loop each archetype runs. The
harness had no ladder data (gap G-ladder-usage, looked up 3 times). poe.ninja
is the only source with whole-ladder aggregates, and it is unreachable from
the container: it is read through the page JS of an ordinary browser, and
its per-character endpoint limits fast calls.

## Decision

- **Source and politeness.** Only poe.ninja's builds *search* endpoint (the
  protobuf one the builds page calls, versioned hash in the URL) plus its
  dictionaries. One request at a time, at least 8 s apart, stop on the
  first non-200. No per-character endpoint calls. Responses are summarised
  in the page (top N per dimension, quartiles of the 100 listed rows) and
  only the summaries leave the browser.
- **Pipeline.** Each snapshot lands raw as `research/raw/<date>_poeninja-meta.jsonl`
  (one summarised search per line) with a `.md` capture entry. No account or
  character names are kept.
- **Dataset.** `tools/ladder_build.py` builds `data/ladder/<date>/` from the
  raw jsonl: ascendancy shares and defence profile, main skills, supports per
  archetype, uniques, keystones, and one page per ascendancy. Snapshots are
  never edited; a new one is a new dated folder.
- **Curated domain `meta`.** Pages that explain what the ladder does and why
  (archetype loops), citing the sorted note. A meta page is tied to one
  snapshot date and goes `stale` when a patch lands or a newer snapshot
  replaces it.

## Consequences

- Agents answer "what does the ladder play" from `data/ladder/` and "how
  does that build work" from `research/curated/meta/`, with no web trip.
- poe.ninja counts are characters that poe.ninja indexed (level 90+ by its
  default view), not players; poe.ninja lags the live game.
- The search URL hash changes when poe.ninja redeploys; read it from the
  builds page's network requests before a new snapshot.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
