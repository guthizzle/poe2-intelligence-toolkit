---
id: "0028"
title: One rule for what goes in Git and what doesn't
summary: Git holds what helps any copy; what one copy learns, prices or builds goes to its private folder, by command.
status: accepted
date: 2026-12-23
---

## Context

Verdicts and prices went to the private folder, but combos and web lookups were still written to Git, so finishing a build could
need a pull request, and nobody could say in advance where a thing would end up. The owner asked for the tools to be standardised
(2026-12-23), and for this repository to be fit for the public.

## Decision

- **Git** holds what works the same for everyone: tools, tests, rules, library pages, made-up examples, and checked combos and
  PoB corrections that someone chose to share. **The private folder** (`tools/paths.py`) holds what one copy learns or owns: verdicts, combos, PoB
  corrections and measurements, prices, listings, gaps, web lookups, logs, receipts, builds, sales. **Game tables** are built in
  each copy and ignored by Git.
- The saving command picks the place. The table is in CLAUDE.md, "Where things go". A row or a finished build needs no pull request.
- `python tools/ledger.py add` saves privately; combos and PoB corrections in Git are read along with them. `ledger.py share` copies
  one to Git without the build's name. The owner chose to share the corrections and to keep new example builds private (2026-12-23).
- Web lookups are filed one file each in the private `web-gaps/`, like tool gaps. This replaces the register and log in `gaps/`
  and the lines in `status.md` of decision 0007; its rule, log every lookup, stands.
- Prices are always private; no copy keeps them in Git any more (decision 0017 stands otherwise).
- `tools/private_check.py`, run by `tools/check.py`, fails on private kinds of file, on mail addresses, home folders, session
  links, keys and build codes, and on the words in the private `never-in-git.txt`.

## Consequences

- The check reads files and unpushed commits. It can't tell that a sentence describes somebody's sale, so what goes in is still reread.
- A copy without a shared private folder keeps what it learns to itself until someone shares it.
