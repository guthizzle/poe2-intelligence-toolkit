---
id: "0051"
title: A craft's receipt says whose numbers they are, and web visits are logged before a job ends
summary: Own sums read NUMBERS UNCHECKED, archived craft files stay shut, web visits are logged, top gear is a tool.
status: accepted
date: 2026-12-29
---

## Context

An audit of a craft job on 2026-12-29 found that it used the tools, yet its odds and profits came from throwaway scripts. A rules check served as proof, so the
receipt read "no failed checks". It also opened archived craft files, and never logged its visits to poe.ninja and YouTube. It went there because the toolkit
held creators' gear but no top ladder characters'. The owner approved the changes below the same day (chat): a live search is a bonus when the library has the data.

## Decision

1. **Numbers.** `task.py finish craft` looks for the result's odds and money in the output of `craft.py` or `money_route.py show`. If they aren't there, if an own method
   replaced those tools, or if the chances were typed in (`craft.py by-hand`), the receipt line says NUMBERS UNCHECKED. The job may still finish.
2. **Archived craft files.** In a craft job the toolkit's commands refuse them, and so does a hook (`tools/job_watch.py`) for shell, read and search tools. Nothing is deleted.
3. **Web visits.** `finish` waits until each visit the hook noted is logged. Where no hook ran, it waits for a log or `--web none`, and the receipt calls that the agent's own word.
4. **Top players' gear.** `top_gear.py items <slot>` and the agent tool `get_top_player_gear` answer from the records database, creators and top ladder characters alike.

## Limits

Hooks run only where Claude Code was started in this repository: not in project cloud threads (decision 0025) or other AI apps. There a file opened with a plain
shell command isn't stopped or seen, and neither is a browser. What still catches it is point 1: a number from an old note isn't in `craft.py`'s output.
The hook reads text, so an address or path put together from pieces gets past it. Point 1 compares numbers with a unit (div, %, "1 in 57", days), not words.
Reading agents' saved conversations would see everything, and was left out: a tool has no business in them.
