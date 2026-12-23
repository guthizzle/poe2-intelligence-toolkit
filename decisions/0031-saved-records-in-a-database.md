---
id: "0031"
title: What agents save is read from one database, and nothing saved can vanish quietly
summary: db/records.sqlite reads in every save of the private folder; a changed or vanished row is kept and reported.
status: accepted
date: 2026-12-23
---

## Context

Decision 0030 put the game's data in a database. The owner approved the same for prices, verdicts, combos, PoB measurements, gaps, jobs and
receipts on 2026-12-23 (chat). Two things shape it. Several agents save at once into a shared folder, where SQLite files can break when two
programs write to one. And the saves left Git with decision 0028, so nothing showed any more when a saved row was changed or lost.

## Decision

- **Agents save as before.** `ledger.py add`, `prices.py add` and the others each write a file of their own in the private folder. No two write
  to one file, and those files stay as the proof.
- **Every copy has its own database**, `db/records.sqlite`, never in Git. `tools/records.py` reads in each save it hasn't seen, known by name,
  size, time and checksum, whenever a tool asks for that kind. `schema/records.sql` says what each table is.
- **Tools read through `records.rows`** (or `ledger.rows` and `prices.saved`, which use it), not by opening the files.
- **A row that was changed or vanished is reported** by `records.py sync`, `records.py lost` and `tools/check.py`, as a warning, until someone accepts it
  with a reason. The database keeps the row as it was, and a vanished one still counts. A row moved to another file is not a loss.
- **A dated copy goes to `records/snapshots/`** in the private folder at most once a day; three are kept. A new copy starts from it, so it is quick
  and also notices what vanished before it existed.
- **No column refuses a value.** A row in a shape nobody planned for is kept whole in `record`, because refusing it would lose it.
- **An old id finds its row.** `records.py id C-0099` lists every row an id has meant, with where it was used, and never picks one.

## Consequences

- Measured side by side: gap reports 0.17 s instead of 0.29 s, one passive's PoB runs 0.11 s instead of 0.19 s. Other commands take as long as before, within 0.03 s,
  with the same answers. The first read of a full folder takes about seven seconds.
- Job logs are hundreds of MB, so they are read in only with `records.py sync --logs`.
- The PC's own database of trade searches is separate and was not touched.
- `tools/find.py` still searches the ledgers' files, because it shows the line a row is on.
