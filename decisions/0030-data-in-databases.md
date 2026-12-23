---
id: "0030"
title: Data is read through one function, from SQLite databases
summary: Game tables are read from db/game.sqlite through tools/db.py; pages of the library, docs and code stay text.
status: accepted
date: 2026-12-23
---

## Context

The owner decided on 2026-12-23 (chat) that data belongs in databases and that plain text is only for what makes no sense in one. They saw the
tables and the folder structure first and approved them the same day.

## Decision

- `db/game.sqlite` holds the game's data. `schema/game.sql` says what each table is. The folder `db/` is never in Git.
- **It is built, never edited.** `tools/db.py` builds it from the files the data commands write (decision 0029) in about two seconds, and
  again by itself when one of those files changes.
- **Tools read tables through `db.rows` and `db.where`**, not by opening the files. A path outside this copy's `data/` is read from the file,
  so a test can bring its own.
- Every row says where it comes from (`source_id`), and items, gems, uniques, passives and monsters say if they can be had
  (`obtainable`: no, unknown, or listed, which means the 1.0 data has it and nothing rules it out).
- Each main table keeps the source's row whole in `record`. Measured on the full tables: putting a row together again from its columns took two to
  three times as long as reading the file, and `record` takes the same time as the file.

## Consequences

- Any question over all tables is one query (`python tools/db.py sql`). Measured side by side, the commands themselves take as long as
  before: most of their time goes to starting up and checking the version. One row by name comes back in 1 to 3 ms.
- A new data file needs a row in `SETS` in `tools/db.py` and a table in `schema/game.sql`. A test compares them.
- The built files stay in `data/` for now, because `tools/find.py` shows a place in them and the pages made from them are read by people.
- Still to come: `db/records.sqlite` for prices, verdicts, combos, gaps and jobs, filled from the private folder.
