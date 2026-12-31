---
id: "0071"
title: Prompts, then functions, then storage, and rules live in the function of their step
summary: Agents get a toolkit prompt, then their job's, step by step; a rule a function can check lives in that function.
status: working
date: 2026-12-31
---

## Context

Rules for builds stood in project instructions, memory notes and one long page. An agent on another account got none of them, and was told "no verdicts" instead of "none here".
Agents that had them all still missed them: the same faults came back in build after build. The owner asked for every rule that isn't a preference to be inside the functions that
agents call, and for one prompt for every agent plus one for its job, holding what no test or function can judge.

## Decision

The layers, each using only the one below it: **agent, prompts, functions, storage**.

- **Storage** holds facts, and what the owner said: their rules, minimums and verdicts are rows in the private folder. A copy without them says so at the start, in the checks and
  on the receipt, and `tools/shared_records.py` brings them over.
- **Functions** hold every rule that can be worked out: as a default, a check, a refusal or a line of output at the step it belongs to. They end with what is left to do
  (`tools/whats_left.py`). They say what is missing and never forbid a judgement.
- **Prompts** hold how to think. `CLAUDE.md` is the toolkit's, for everybody: finding the way, and noticing that a result makes no sense. Then the job's: `how-to-build.md`,
  `how-to-craft.md`, or the top of its page in `governance/jobs/`. `task.py start` prints both, `task.py prompt` again. A later step's words come once, from the tool that is run at
  that step (`tools/job_guide.py`). They hold no facts, and no rule that a function checks.
- **Permanent tool first.** `task.py finish` asks what became of each script written in the job: a tool now, a gap filed, or for one use.

This changes decision 0061: its page is printed in four parts instead of whole. Decision 0026 stands: the rules of a kind of job come when the job starts.

## Consequences

- A new rule starts with the question which function would catch it. Only when none can, it becomes a line in a prompt, in one place.
- An agent hears a step's words only when it runs the tool of that step. One that works around the tools hears less; the checks at the end still hold it.
- The clear check counts the toolkit's own packs, which are an estimate, so it warns and never fails.
- While the build process is being mended, a fresh reader weighs the time of each delivered build against what it gained (`tools/effort_review.py`). It is a switch the owner turned on
  and ends; the split of the time by kind of work (`task.py times --split`) stays.
