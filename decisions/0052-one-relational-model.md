---
id: "0052"
title: Every table keeps one relational model, and a check holds it
summary: A fact stands once, a link is a key SQLite checks, a list is rows; what matches nothing goes to `unmatched`.
status: accepted
date: 2026-12-29
---

## Context

The owner wants listings to hold their base and modifiers as foreign keys, crafts to look prices up by base id, and every other table to follow the same model (chat,
2026-12-29, 16:45 to 16:49 UTC). Until then about 165 links between tables were only text that happened to match, and lists stood in a field as JSON or with a separator.

## Decision

- **A fact stands once**, in the table it belongs to. Other tables point at it by its key, with `REFERENCES`.
- **A list is a table** with a row for each entry. No field holds JSON or a separated list.
- **A row as its file has it** is kept apart: `source_row` in the game database. It is the proof and what tools that want whole rows read, never what a query filters on.
- **A name many rows share** (four bases are called Shrine Sceptre, a boss has a row for each phase) is a table of its own, `item_name` or `monster_name`. A source that gives only the
  name points there, and at the exact row only when one fits.
- **What matches nothing is never guessed or dropped.** The key stays empty, and `unmatched` says what the source wrote and why it didn't fit.
- **One field that can mean several things** gets a generated column for each, with its own key (`craft_material_fits.of_class`). It stores nothing twice.
- **Reports handle what the data can't tell**, such as searches that show only the cheapest listings. Tables hold what was seen, not corrections.
- `tools/table_model.py`, run by `check.py`, refuses a table without a key, a column that names a row elsewhere without `REFERENCES`, and lists in a field. Indexes on keys are made
  with the database.

## Consequences

- A row in `schema/craft.sql` or `farming.sql` that names something the game's data lacks is left out of the database, with a warning, instead of being used.
- After a patch, `python tools/table_model.py unmatched` shows what the new data no longer has.
