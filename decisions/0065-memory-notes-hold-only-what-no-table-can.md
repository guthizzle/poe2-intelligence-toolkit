---
id: "0065"
title: Memory notes hold only what no table can
summary: Notes keep the owner's words and the running state, about 30 short ones; the agent text says each rule once.
status: working
date: 2026-12-30
---

## Context

Agents working for one owner had 168 memory notes, 638,000 bytes. Most were results of old builds and crafts, prices, and descriptions of tools the toolkit already
documents. Notes load by themselves when a topic fits, so a saved build's result reached a job that was meant to build blind, and wrong old craft odds were
quoted again. The rules agents read here repeated each other in `CLAUDE.md`, the brief and the job pages. The owner asked for lean notes for every agent, as was
done for the build prompt (chat, 2026-12-30).

## Decision

- [governance/notes.md](../governance/notes.md) says what a note may hold: what the owner said, decided or allowed, and the state of running work. Everything else has a table,
  a tool's help or a job page. About 30 notes, each under 4,000 bytes; a line is replaced, not added to.
- `tools/notes_check.py` flags what breaks it. The thread that owns the tool gaps runs it weekly.
- A build's longer working notes stand beside its file as `working-notes.md`; `builds.py show` names them.
- `CLAUDE.md` states each rule once. Steps for changing a tool are in `governance/jobs/tool.md` only, and the research page lists no tools for toolkit work.

## Consequences

- Results are looked up, not remembered. A job that needs one runs the command.
- A rule that only a note holds is lost when the note is cut, so its text goes to a check or a page first.
