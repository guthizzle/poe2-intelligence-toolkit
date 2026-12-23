---
id: "0009"
title: Brief every new agent to learn the game from the library
summary: One brief in governance/agent-brief.md; a SubagentStart hook injects it; check.py guards the hook and custom agents.
status: accepted
date: 2026-12-20
---

## Context

On 2026-12-20 the owner asked that every new agent started in the harness be told,
in its prompt, to use the curated library to form an accurate understanding
of PoE2. CLAUDE.md already said so, but Claude Code's Explore and Plan
subagents start without CLAUDE.md, and prompts written for other threads or
sessions carried no such rule, so those agents fell back on memory and the web.

## Decision

- `governance/agent-brief.md` holds one short brief between
  `<!-- brief:start -->` and `<!-- brief:end -->`: read the library through
  the index chain first, cite harness ids, respect `stale`, log web lookups,
  build a missing curated area if it is small or report it back for a
  dedicated research agent if it is not (added 2026-12-21 at the owner's ask),
  library beats memory, mark guesses, pass the brief on.
- `tools/agent_brief.py` (stdlib) prints it as `SubagentStart`
  `additionalContext`; `.claude/settings.json` runs it for every subagent.
  `--text` prints the block for pasting into prompts the hook can't reach.
- CLAUDE.md section 0 states the rule and the paste duty.
- `tools/check.py` fails if the brief block is missing, the hook is not wired,
  or a custom agent in `.claude/agents/` lacks the brief.

## Consequences

- Every subagent in a Claude Code session opened on this repository gets the
  brief, whatever its type and whatever prompt its parent wrote.
- New cloud threads and sessions elsewhere still depend on the starter
  pasting the brief (and on CLAUDE.md, which they do load). The project's
  standing instructions in claude.ai say the same, so the two back each other.
- The hook adds about 300 tokens to each subagent. Changing the brief means
  editing one file.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
