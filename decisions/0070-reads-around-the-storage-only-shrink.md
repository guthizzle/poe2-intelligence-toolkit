---
id: "0070"
title: Reads around the storage and circles of imports only shrink
summary: check.py refuses a new tool function that opens a data file itself and a larger circle of imports; both lists only shrink.
status: working
date: 2026-12-31
---

## Context

Decisions 0030, 0031 and 0046 put facts in two databases and tools on top. A count on 2026-12-31 found 83 functions that still open a data file themselves, and 118 of
190 tools importing each other in one circle. Nothing stopped more. One of those files held material prices two days old, and crafts were costed with them.

## Decision

- `tools/layers.py` lists every such function and the size of each circle, and `tools/check.py` refuses a new one. A function that was moved to a table comes off the list.
- A function that has to open a file goes in its second list with the reason: it fills the tables, takes what somebody hands over, writes a page, or keeps its own result.
- `tools/db.py` no longer reads the file when its database has a fault or a file has no table: it says so and stops. Only a full, locked or read-only disk still gets the
  answer from the file, with a line that says it.
- Each reader that moves is compared with the old one over every row before the old one goes.

## Consequences

- The check sees the function that names the folder, not a path handed in from elsewhere.
