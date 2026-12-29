---
id: "0049"
title: Builds are kept in tables, and an old number can't be quoted
summary: Status, numbers, withdrawals and in-game results of every build are rows; notes and lists about builds are archived.
status: accepted
date: 2026-12-29
---

## Context

What was known about a build sat in agents' notes, a hand-written list and receipt files. Notes kept quoting damage that had since been found wrong, and nobody
could list which builds were picked, waiting or dead. The owner approved moving them into tables, in the design of decision 0046 (chat, 2026-12-29).

## Decision

- The `build_` tables (`schema/records.sql`) hold each build's files and page words, every final check with its numbers, patch and findings, its status with the
  owner's words, withdrawn numbers and in-game results. `owner_bar` holds the least the owner asks for.
- Every change is a new row. A status, a withdrawal or a check never overwrites an older one.
- A number is current only while its file is unchanged, its Path of Building version is the pinned one and nobody withdrew it. `tools/builds.py` works that out
  each time it is asked, so no agent has to remember it.
- `tools/builds.py` is the only way in. `task.py finish build` saves the check's numbers, and lists a build nobody has saved yet as waiting.
- The builds page still reads files, because a page can only read files. `tools/build_data.py` makes them from the tables.
- A build whose class or level can't use one of its items, gems or passives gets no receipt, and no written reason excuses it (`build_check.py`: class, level,
  attribute, hands, locked, disconnected). `obtainable.py` is the one judge of what a class can have; the gear search asks it too.
- Path of Building and planner files stay files: they are the build itself.

## Consequences

- `gallery.json` and `build_view.py --gallery` are gone.
- Ideas without a file have rows too, so a rejected or failed idea is found before it is pitched again.
