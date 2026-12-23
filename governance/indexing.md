# Indexing

Indexes are how agents avoid reading whole folders. They are maintained in the
same change as the files they list.

## Rules

1. Every content folder has an `INDEX.md`. Every content file in it has exactly
   one row. `tools/check.py` enforces this.
2. One row per file, one line per row. The summary column copies the file's
   front matter `summary`.
3. Indexes list files, not prose. Keep the intro to two lines at most.
4. Folders that grow past about 40 rows split into sub-folders, each with its
   own index, and the parent index lists the sub-indexes.
5. Order rows by id (raw, sorted, decisions) or alphabetically by slug
   (curated, data, projects).

## Columns

| Index | Columns |
|---|---|
| Raw | Id, File, Source type, Game version, Status (new / sorted / dropped), Summary |
| Sorted | Id, File, Domain, From (raw ids), Status (open / curated), Summary |
| Curated domain | Id, File, Game version, Confidence, Status (current / stale), Summary |
| Data | Id, Folder, Game version, Rows, Summary |
| Projects | Id, Folder, Status, Summary |
| Decisions | Id, File, Status, Summary |
| Tools | Tool, What it does, When to use it, Command (every .py, .lua, .html, .sh under tools/ needs a row; check.py enforces it) |
