---
id: "0055"
title: Changes to the toolkit, in-game files and lists get receipts too
summary: A new job kind, tool, is proven by check.py and named tests; .build files and results without a price get receipts.
status: working
date: 2026-12-29
---

## Context

Eleven filed gaps said that `task.py finish` couldn't take what an agent had made: a page or tool, an in-game file, a trade link, saved listings, a hideout file,
a ranking of skills, a verdict on someone else's build. Those results went out as unchecked, or under a kind that didn't fit.

## Decision

- Job kind `tool`: its proof is `check.py` and the suites it names (`tests/run.py --suite`), run by the receipt.
- `finish build` takes a `.build` file: its ids, items and passive order are checked, and a PoB file beside it needs a valid receipt of its own.
- A price result that names no price says `--no-price`, and is refused when it does name one.
- A job started as `build` may end as `research` when its proof is `build_numbers.py compare`. Every build it names needs a fresh reader first (`last_read.py pack interim`): a
  class recommendation once went out this way with a tree copied from the other class.
- A proof only reads: options that write a file are refused.

## Consequences

The receipt line says "in-game file checked, no numbers in it" or "names no price", so nobody takes it for more. A new result that nothing can prove is a new row in
`PROOF` in `tools/task.py`.
