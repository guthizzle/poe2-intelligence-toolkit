---
id: "0046"
title: Storage, logic and serving are kept apart in everything built here
summary: Facts live in database tables, tools hold the logic, and agents get few functions named for one purpose each.
status: accepted
date: 2026-12-29
---

## Context

Agents worked from hand-written JSON lists and from notes that earlier agents had left, and repeated what those said, right or wrong. The owner called clean layers
paramount for everything in the project (chat, 2026-12-29): no JSON file and no stray agent note may dictate what is done. General parts stay abstract, and each
tool is one plain implementation of them for one purpose, documented simply and briefly.

## Decision

- **Storage:** facts, prices, results and rules are rows in the databases, with their source and date. Files in the private folder are only the saved rows the records
  database is read from; nobody writes a conclusion into one by hand.
- **Logic:** tools compute from the rows. A shared part (an engine, a reader, a recorder) knows nothing about the purposes it serves.
- **Serving:** agents and the app get a few commands or functions, each named for what it gives. Files the app reads are made from the database and say so.
- A conclusion is never an input: it is worked out again, or it is a dated row of a run that names what it rests on.
- What breaks this rule already is moved when its area is worked on, crafting first, builds next.

## Consequences

- An area is done when nothing reads its old lists and notes any more; they go to the archive, not into the new tables.
- Working something out again costs time, so runs are saved with their date and called old when prices move.
