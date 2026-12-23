---
id: "0025"
title: The tools remind, record and prove, instead of longer rules
summary: Every tool checks its version; one start and one finish command per job; a private log; receipts anyone can re-run.
status: accepted
date: 2026-12-23
---

## Context

On 2026-12-23 a follow-up job on a day-old thread skipped past verdicts, the search, the tree optimiser and saving its
results, on a copy that 12 merges had left behind while it worked. All of it was written down as required. An audit of
15 threads' recorded tool calls found why: nothing in the work depended on those steps, rules load only when a thread
starts, and project cloud threads run no repository hooks and load no `.mcp.json`. Crafting and pricing went well,
because one obvious tool did the job and saved the result.

The owner asked for the fewest changes that make agents use the tools correctly, one that works for builds, crafting, pricing and whatever comes later, not more CLAUDE.md, and agents may still work another way when there is a good reason. The owner picked all four changes the same day.

## Decision

1. **Version.** Every script in tools/ runs its main inside `toolkit.command()` (`tools/toolkit.py`). It fetches main when
   the last fetch is over 10 minutes old and names the tools and rules that changed since this copy. It never merges and
   changes no file. A test fails when a new script leaves it out.
2. **Start.** `tools/task.py start <kind> "<job>"` prints what a job of that kind needs. Kinds are rows in one table.
3. **Record.** The same wrapper logs each run, and the PoB engine logs each measurement, whichever script asked
   (`tools/runlog.py`). `start` shows a later job what was measured and how hard it was tried, so one quick low number isn't
   taken for a verdict.
4. **Finish.** `tools/task.py finish` runs the checks for the job and writes a receipt that anyone can run again. What
   delivers results asks for it.

5. **Gaps.** Added the same day on the owner's word: agents should report every tool that falls short, because that is how the toolkit gets better. `finish` asks for tool gaps and refuses "none" while the log shows a tool that
   crashed or was looked at and never run. `tools/gaps.py list` puts the costliest first (`gaps/README.md`).

Another method is always allowed: `tools/task.py own-method` records which tool was looked at and why it didn't fit, and
files that as a gap. A job whose own scripts tried 500 or more changes in PoB must do so before it finishes.

## Alternatives

- More rules in CLAUDE.md: they were there and didn't reach the running thread.
- Hooks: they don't run in project cloud threads or in other AI clients.
- Blocking commands on an old copy: it would stop work in the middle; only finishing is refused.

## Limits

- An agent that never runs a toolkit command is never told anything. Its result has no receipt, which is the signal.
- A receipt proves that numbers and checks can be repeated, not that the idea is good.
