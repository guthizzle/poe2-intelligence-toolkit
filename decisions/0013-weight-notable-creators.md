---
id: "0013"
title: Notable build creators' characters weigh more than raw ladder counts
summary: Notable creators' characters are captured by name and outweigh raw ladder counts (tier 1 = 2,000, tier 2 = 500).
status: accepted
date: 2026-12-21
---

## Context

The owner (2026-12-21): well-known streamers with strong builds, such as jungroan and fubgun, should weigh more in what we infer from poe.ninja. The meta domain (decision 0008) reads
only whole-ladder counts. Counts measure popularity, and popularity lags:
many players copy a creator's guide days after the creator proves it, and
the counts cannot tell a build that kills juiced bosses from one that is
merely easy to level. poe.ninja has a streamers view
(`/poe2/builds/streamers`, every character of a listed streamer, all
leagues) that names each creator's characters.

## Decision

- **Who.** `research/curated/meta/notable-creators-1-0.md` keeps the list:
  tier 1 = creators the owner named (Fubgun, Jungroan), tier 2 = other
  established build-guide creators chosen by the session (a judgement call,
  marked as such; the owner can move anyone). Twitch name, poe.ninja account and
  the characters captured are listed per creator.
- **Capture.** One page load of the streamers view (all rows arrive in one
  response; the Streamer filter is client side), then one character
  endpoint call per chosen character, at least 20 s apart, stop on the
  first non-200. Unlike decision 0008, account and character names are
  kept: these are public streamer characters and the name is the point.
  Raw jsonl, built by `tools/creators_build.py` into
  `data/ladder/<date>-creators/`.
- **Weight.** When an agent infers "what works" from ladder data:
  1. A harness test, PoB plus the juice model, or game text beats both
     sources below.
  2. A tier 1 creator's current main (current league, level 90+, seen within 7 days) is
     strong evidence the build maps and bosses at endgame. Count it as
     **2,000 ladder characters**; a tier 2 creator's as **500**. Several
     creators on the same archetype add up.
  3. Raw ladder counts come after. A creator build with a small ladder share
     is a working build that has not caught on yet, not a weak one.
  The weights are a policy choice to make creator evidence outrank niche
  counts without drowning the top archetypes (Master at Arms: 23,817). They
  are not measured.
- **Limits.** Creators' gear is often far above a normal budget; SSF and HC
  characters prove viability under constraints; a creator's guide inflates
  the ladder count of the same build, so never count both as independent
  "popular" evidence; poe.ninja DPS can be gamed, so judge damage with PoB
  and the juice model (decision 0012).

## Consequences

- Meta answers cite creator evidence (`D-ladder/<date>-creators`) next to
  shares, and say which way each points.
- The list goes stale like any meta page: re-capture with each ladder
  snapshot, and when a creator rerolls.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
