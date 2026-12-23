---
id: "0023"
title: Agents reach the harness through one read-only tool layer
summary: Ten read-only tools with one answer format for any AI client; command line first, MCP second; files stay the source.
status: accepted
date: 2026-12-23
---

## Context

The owner asked on 2026-12-23 to start turning this repository into a modular toolkit for agents, reached by way of one shared set of tools, built on what exists, without unnecessary databases or dependencies, local-first and not tied to
one model. The owner named seven tools. Five investigations (architecture, data, interface, integration, reliability) ran first; an agent that wrote
none of the code reviewed the result. The owner then asked to review the whole architecture before committing to it, and on
2026-12-23 at 01:55 UTC approved it: "I'm happy with all seven decisions and the complete roadmap across Phases 1 to 6", which
includes merging this.

## Decision

- `harness/` holds the tools; the contract is `harness/README.md`. It only wraps the existing tools and files.
- **Every answer has one shape**: status, data, sources (ref, path, version, confidence, review state), warnings, and how to get
  what was left out. "Not found" and "can't be read here" are different answers.
- **Files stay the source of truth.** Every dataset but one parses in under 40 ms, so nothing measured calls for a database.
- **Command line first** (`tools/ask.py`), **MCP second** (`tools/mcp_server.py`, `.mcp.json`). Claude's documentation says cloud
  threads of a project load neither a repository's `.mcp.json` nor its hooks, so a tool that only existed in MCP would be missing there.
- **One process per call.** The old tools cache for the life of a process and exit on bad input. A short process makes both harmless.
- **The MCP server is standard library only.** The official SDK would add an install step on every machine. Move to it if
  we need HTTP, sign-in or streaming.
- **Read only.** Adding verdicts, prices and research stays with the existing commands and their checks.
- `tools/find.py` is the knowledge search behind `search_knowledge`, not the interface to everything (owner, 2026-12-23).

## Alternatives not taken

A database or saved index (nothing is slow enough); a long-lived server (stale caches); a Claude Code plugin (ties it to one
client); merging the duplicated helpers in `tools/` (they differ on purpose or name saved files).

## Consequences

- A new tool is one module in `harness/components/` with its test. The MCP server and command line pick it up.
- We follow changes to the MCP specification ourselves.
- `ledger.value` is not wrapped yet. It took the wrong price for uniques with several versions; PR 184 fixed that.
- `get_build` is the one tool that starts Path of Building: with a time limit, without changing the file, and it still answers without it.
- GitHub runs the harness tests on every pull request, and on Windows when the harness code changes.
