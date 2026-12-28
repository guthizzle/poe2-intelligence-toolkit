---
id: "0038"
title: The hideout tools can save as well as read
summary: Agents save owned decorations and hideout layouts with setters beside the getters; every save is a new file of rows in the private folder.
status: accepted
date: 2026-12-28
---

## Context

Decision 0023 made every agent tool read only, and 0029 let one of them fetch data. Hideout work began with loose scripts and a text table.
The owner asked on 2026-12-28 (chat) for that data to be in the structured databases, for the tools to be in the toolkit and the hideout itself
in private storage, and for the tools to work like the rest: getters and setters for the database, and functions for the other jobs.

## Decision

- `get_decorations` and `get_hideout` read. `save_decorations`, `save_hideout` and `set_hideout_piece` save. `check_hideout` checks and
  `make_hideout_file` writes the file to import. The same work is on the command line in `tools/decorations.py` and `tools/hideout.py`.
- A setter checks everything first, then writes a new file of rows into the private folder. The records database reads it in, and the newest rows count.
  Nothing is overwritten, so a wrong save is undone by saving again.
- Every setter has `check_only`, which answers the same and writes nothing. The tests use it on a real copy.
- Drawing a layout and measuring models stay commands: they download game files and can take longer than an agent's call may last.

## Consequences

- Other setters may follow the same pattern: check, new rows only, private folder only, `check_only`. Each needs the owner's wish, as here.
- Layouts, owned pieces and pictures never go into Git here: they are the owner's.
