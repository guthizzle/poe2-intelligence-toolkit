# Harness tools: one way in for any agent

Tools over the library, data, ledgers, tests, builds and saved prices. All only read, except `fetch_data`, which brings game data and
prices into this copy (decision 0029), and the hideout setters, which save rows of the owner's in the private folder (decision 0038). Decision 0023 says why it is built this way.

```
Claude Code, another AI client, a person
   tools/mcp_server.py (MCP)      tools/ask.py (command line)      the first starts the second, once per call
                         harness/registry.py                       tool name -> function and schema
                         harness/components/*.py                   one module per group of tools
                         harness/core.py                           answer format, checks, errors, size, log
                         tools/*.py -> data, research, ledgers     existing tools and files, unchanged
```

Run `python tools/ask.py` to see the tools, and `python tools/ask.py <tool> --help` for one tool's arguments.

## The answer

Every call returns one JSON object with all of these keys:

| Key | Meaning |
|---|---|
| `v` | Interface version (1). Raised, with a decision record, only when a key or meaning changes |
| `tool` | Tool that answered |
| `status` | `ok`, `not_found`, `ambiguous`, `invalid`, `unavailable` or `error` (below) |
| `tracked_version` | Game version the harness tracks now. Compare it with each source's own |
| `data` | The answer; null unless `ok` |
| `trust` | The weakest source behind the answer: `confidence`, `reviewed`, `game_version`, `stale`. Null for a list of unrelated hits: read each source |
| `sources` | `ref`, `kind`, `path`, `game_version`, `confidence`, and where they apply `reviewed`, `stale`, `at` (UTC) |
| `warnings` | `code` and `text`. Pass on the ones that bear on what you say |
| `more` | Something was left out: `reason`, and `next` (a complete call that gets it) or null |
| `error` | `code`, `message`, `choices` (allowed values or near names), `retry` (a call to try) or null |

| Status | Means | Do |
|---|---|---|
| `ok` | `data` answers the call, perhaps in part: see `warnings` and `more` | use it |
| `not_found` | the right place was read and has nothing | try `retry`, then look elsewhere and log it (`gaps/README.md`); if it is nowhere, make your own decision and say that it is yours |
| `ambiguous` | several things fit; `choices` names them | call again with one |
| `unavailable` | the place can't be read on this machine | say so; it is **not** proof that the thing doesn't exist. Then decide yourself, as above |
| `invalid` | a bad argument | fix the call |
| `error` | a fault in a tool or a file | report it |

Confidence, strongest first: `measured` (read from an in-game test), `confirmed`, `game-data` (the game's own data),
`observed` (a price somebody asked at that time), `calculated` (Path of Building), `likely`, `unverified`, `unknown`.
It is copied from the source and never raised. The order only picks the weakest.

## Rules for a component

1. A module in `components/` with a `TOOLS` list. It is found by itself; edit nothing else to add one.
2. It returns `Answer` or raises `Problem`. It never prints, writes a file (a
   temporary one for an old tool that only reads files is fine), opens the network or asks the trade site.
   The one exception is `fetch_data`, which starts `tools/get.py` as its own process and never asks the trade site either.
   `save_decorations`, `save_hideout`, `set_hideout_piece` and `make_hideout_file` write to the private folder, never over an older save, and
   have `check_only`, which writes nothing; their `examples` use it.
   `save_fight_plan` saves a row the same way.
   Only `get_build` and the simulations (`fights.py`) start Path of Building, on a build file they never change; `get_build` still answers without it.
3. It wraps what exists. No second copy of a tool's logic, and no change to a tool's behaviour.
4. Import from `tools/` inside the function that needs it, so one broken tool can't take the others down. Components
   don't import each other. `tools/` never imports `harness/`, except the two front doors.
5. Say `not_found` only when every place needed was read. Otherwise `unavailable`, or `ok` with `source_unavailable`.
6. Every fact has a source. Anything left out sets `more`.
7. Each tool lists `examples` that work on the repository alone, and has a test file in `tests/`.
8. Schemas use only `type`, `description`, `enum`, `default`, `minimum`, `maximum`, `items`, `required` and
   `additionalProperties: false`, which every tool-calling API takes.

## Other AI apps

Any app that starts MCP servers can use the tools. Claude Code reads `.mcp.json` by itself. Elsewhere give the full path
to your copy, and use `python3` where there is no `python`.

Codex, in `~/.codex/config.toml`:

```toml
[mcp_servers.poe2]
command = "python"
args = ["/full/path/to/poe2-intelligence-toolkit/tools/mcp_server.py"]
```

Gemini CLI (`~/.gemini/settings.json`) and LM Studio (`mcp.json`):

```json
{"mcpServers": {"poe2": {"command": "python", "args": ["/full/path/to/poe2-intelligence-toolkit/tools/mcp_server.py"]}}}
```

On Windows write the path with `/`. An agent with only a shell can run `python tools/ask.py`. In your own code,
`python tools/ask.py --schemas` prints the definitions; send them to OpenAI with `strict: false`, because strict mode
wants every argument to be required. These apps don't read `CLAUDE.md`: give the agent `python tools/agent_brief.py --text`.

A small or local model does better with the short guide in [other-models.md](other-models.md), sent as its system prompt.
`python tools/try_model.py --url <address>/v1 --model <name>` checks a model with ten set questions first.

## Tests and log

`python tools/tests/run.py quick` runs these tests with the harness's other quick ones, side by side; GitHub does the same on
every change. After changing `get_build` or the MCP server also run `pob` and `local`: the live PoB numbers, the owner's own build
files and the official MCP client. `python harness/tests/run.py` runs only this folder, as GitHub does on Windows. A new
test file goes in `SUITES` in `tools/tests/run.py`. `test_contract.py` puts the same hard
inputs through every tool. Each call adds a line to `local/logs/` (git-ignored; arguments only when it failed;
`POE2_LOG=0` turns it off). `POE2_TRACE=1` prints tracebacks to stderr.
