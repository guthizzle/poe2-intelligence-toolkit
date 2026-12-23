---
id: "0029"
title: One command fetches each kind of data, and agents may run it
summary: tools/get.py has a command for each kind of data; setup runs them all; fetch_data offers them to agents.
status: accepted
date: 2026-12-23
---

## Context

The owner decided on 2026-12-23 (chat) that a stranger's agent should have the same power as ours without extra setup: one open command for each
kind of data that agents run whenever they choose, all of them run by first setup unless it is told to stay empty, and an open command
that saves a snapshot of the meta. Decision 0023 made every agent tool read only.

## Decision

- `tools/get.py` holds one command for each kind. `tools/setup_toolkit.py` runs them all; `--empty` runs none.
- Game data comes from public exports on GitHub at pinned commits, so every copy builds the same tables.
- A table built from fuller sources is kept unless someone says `--replace`.
- **`fetch_data` is the one agent tool that is not read only.** It writes game tables and dated prices, nothing else. It starts `get.py` as its
  own process, because prices take longer than an agent's call may last.
- Never part of it: a trade search (decision 0024; `listings` only reports), and pages that refuse programs (poe.ninja's builds). The ladder half of
  `snapshot_meta` takes a file captured in a person's browser. poe2db's weights are fetched only when asked for by name.

## Consequences

- A new kind of data is a row in `KINDS` in `tools/get.py`, its fewest rows in `TABLES` in `tools/setup_toolkit.py`, and its name in
  `harness/components/data_fetch.py`. A test compares the lists.
- Moving a pin in `vendor/*.lock` makes the tables built from it "behind", and the next run rebuilds them.
