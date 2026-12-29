---
id: "0040"
title: Every tool measures its own steps
summary: Each command logs time, errors and stated quality per step in a small database, without being switched on.
status: accepted
date: 2026-12-29
---

## Context

The owner asked on 2026-12-29 (chat) for visibility built into all tooling, with metrics that don't slow it down where possible, so that choices about
tools and pipelines rest on what was observed and point at the exact step to change. Until then a log knew the seconds of a whole command
and nothing inside it, commands that were cut off left no trace, and the logs of one week took 1.3 GB, because every PoB measurement was written again
in full, with up to 50 tried changes, each time it grew.

## Decision

- `toolkit.command()` measures every function of the toolkit while a command runs (`tools/metrics.py`, Python's own `sys.monitoring`): calls, seconds,
  seconds of the function alone, errors, and a mark that changes with its code. Calls to websites and other programs are steps by name. Nothing is added
  to a tool for this, so it can't be forgotten; `tools/tests/test_metrics.py` fails for a command or a worker process that isn't measured.
- A function that is faster than a tenth of a millisecond stops being measured after 500 calls. That bounds the cost, and its later time counts for its caller.
- A tool adds only what a name can't say: a named part (`step`), work done (`count`), a retry (`retry`), and the quality of its result in its own numbers (`quality`).
- A job's log is a small SQLite database (`schema/log.sql`) instead of a text file; a repeated measurement replaces the last one.
  Older text logs stay as they are and are still read. `tools/records.py` brings runs, steps and numbers together, and `tools/metrics.py` reports.

## Consequences

- Measured on 2026-12-29: about 10 ms per command, 20 to 45 ms for one that loads much code; under 1% of the time of a long search. No extra PoB runs.
- Before changing a tool for speed, look at `metrics.py tool <name>`; after it, at `metrics.py changes <name>`.
- Python 3.11 has no `sys.monitoring`: there only commands, named steps and numbers are measured.
- The time between commands stays one number: the toolkit can't see whether an agent was thinking, writing or waiting.
