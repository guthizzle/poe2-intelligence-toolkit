---
id: "0050"
title: What the app shows comes from tables, and files are made from them
summary: Menu, tests, questions, atlas farms, wombgift searches and account settings are rows; a file is only what a page reads.
status: accepted
date: 2026-12-29
---

## Context

Decision 0046 keeps facts in tables. A search of the project found lists that still lived in files somebody edited: the app's menu, the owner's tests and questions, the
farms behind the atlas trees, the searches that price wombgifts, and two settings about the owner's accounts. The owner approved moving them (chat, 2026-12-29).

## Decision

- Private lists are rows in `db/records.sqlite`: `owner_test`, `owner_question`, `app_menu`, `owner_setting`, `account_says`. A change is a new row, the newest counts, and `records.keep`
  and `records.kept` write and read them.
- Lists anyone can use are rows in `schema/farming.sql`, part of `db/game.sqlite`: `atlas_farm` and the three tables beside it, `wombgift_search`.
- The app can only read files, so one command per list makes its file: `app_menu.py`, `owner_tests.py`, `owner_questions.py`, `atlas_trees.py`, `wombgifts.py`. `app_menu.py` refuses to
  write over a menu somebody edited by hand.
- What stays a file: the notes a build check takes in beside a PoB file (`.reasons.json`; fight plans became rows with decision 0054), because their findings are saved as rows; the settings of one computer
  (`local/paths.json`); names and groups of the database pages (`projects/database-viewer/tables.json`), which describe the page and hold no facts.

## Consequences

- `farms.json`, `sold-as.json` and `accounts.json` are gone.
- A new list starts as a table. A file somebody edits by hand is no source.
