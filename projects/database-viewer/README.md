# Database viewer: every table of the toolkit, to search, filter and sort

Id: `P-database-viewer` · Status: active

## Goal

The owner looks through the game database and the records database in their [app](../app/README.md), on a PC or a phone: pick a table, search, filter and sort it,
open a row and follow it to the rows that belong to it in other tables.

## Layout

| File | What it is |
|---|---|
| `tables.json` | The only place with names: groups, titles, which columns show first, which tables belong together. Fields below |
| `page/data.js`, `page/data.css` | The view, `Views.data`. It knows no table: `index.json` tells it everything |
| `tests/` | `test_database_viewer.py` runs `test_data.js`: the view in the app in Chromium with made-up tables (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

`python tools/database_page.py` writes the tables to `app/database/` in the private folder, because a page can't open a database (its help lists the files).
`tools/task.py finish` starts it by itself, at most once an hour. The app looks for a newer export every five minutes and reads a table only when it is opened.

Addresses: `#data`, `#data--<table>`, `#data--<table>--<key>`. A table without a key of its own uses `~<place>`, which can mean another row after the next export.

## Fields of a table in tables.json

| Field | Meaning |
|---|---|
| `title`, `about` | Its name, and a line under it (else the comment in `schema/`) |
| `name`, `or` | The column a row is called by, and the one to use where that is empty |
| `sub`, `value` | The second line and the figure on a phone |
| `show` | The columns a PC shows first |
| `newest` | The column that puts new rows first |
| `lines` | `table.column`: text that opens with the row. `zero` is the heading of its level 0 |
| `join`, `add` | Columns taken from other tables. The table is `t`; in the records database, game tables are `game.<table>` |

`same` pairs columns that hold the same thing; each becomes a linked row in both directions. Foreign keys in `schema/` are followed without an entry.
A `fold` group starts closed and is left out of the search over all tables. A new table needs no entry, but the test asks for a title.

## Limits

- The page only reads. Nothing can be changed or run as SQL there: use `tools/db.py sql` and `tools/records.py sql`.
- The search over all tables looks through names. A table's own search looks through all its columns.
- The job logs (`run`) are empty unless `tools/records.py sync --logs` was run in the copy that wrote the files; empty tables aren't listed.
