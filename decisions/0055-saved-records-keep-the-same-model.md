---
id: "0055"
title: The saved records keep the same relational model
summary: Every saved row stands whole once; all tables hang on it, and point at the game and at each other by key.
status: accepted
date: 2026-12-29
---

## Context

Decision 0052 gave the game database real keys, decision 0053 the saved items. The owner asked for the same in every table (chat, 2026-12-29, 16:49 UTC). The other tables of
`db/records.sqlite` still pointed at each other by text: 31 had no primary key, a build's status named a build that nothing checked, and a job's receipt was a sentence.

Two things are different from the game database. Saved rows arrive in any order, so a status can be read in before its build. And nothing the owner or an agent saved may be refused or lost.

## Decision

- **`saved_row` holds each saved row whole, once.** Every table hangs on it by `save` and `line`, and a part hangs on its parent. When a save changes, its rows go with one delete, and what
  hangs on them goes too (`ON DELETE CASCADE`).
- **Ids are tables.** `known_build`, `known_job`, `known_trade_item` and so on hold each id once, however many rows are about it: every change to a build is a row of its own. The same for
  ids of the game: `known_item`, `known_area`, `known_node`... `tools/record_keys.py` says where each comes from.
- **Words that name something keep their column, with the key beside it** (`verdict.build`, `verdict.build_id`). A verdict on "general" has no build, and says so by an empty key.
- **An id is the key itself** (`build_status.build`). One that nothing has goes to `unmatched_word` and is put back as soon as its row is saved.
- **Lists are rows**: a listing's numbers (`listing_stat`), a map's side areas, a decoration's shape, the days of a route.
- A row whose parts contradict each other, such as two parts under one name, is kept whole and without its parts, and the tool says so.
- `tools/table_model.py`, run by `check.py`, now checks both databases, and that a new table hangs on `saved_row`.

The two small databases beside them: the trade ledger's requests point at their job, search and page by key, also in a ledger made before. A job's log declares its keys without
enforcing them, because a log must never refuse a line; they are checked when the log is read into the records.

Kept as text on purpose: what a page or a site answered (`saved_row.record`, the trade ledger's replies), as proof; and names nobody keeps a list of, such as a rare's own name.

## Consequences

- A query that wants a saved row whole joins `saved_row`; `records.rows()` does it.
- A new link needs `REFERENCES` in `schema/records.sql` and, where it stands beside words, a line in `record_keys.LINKS`.
- `python tools/table_model.py unmatched` lists the saved words that name nothing, most often first.
