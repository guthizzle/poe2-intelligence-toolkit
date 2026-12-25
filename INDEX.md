# Root index

Search first: `python tools/find.py "<question>"`, then `--open <number or ref>` for just that section. If nothing fits,
open one section index below, then one page.

| Section | Index | What it holds |
|---|---|---|
| What agents can call | [COMMANDS.md](COMMANDS.md) | Every command and agent tool, one plain line each, for people. |
| Agent tools | [harness/README.md](harness/README.md) | One set of read-only tools over everything below, each answer with its sources, confidence and version. Run `python tools/ask.py`. |
| Library (curated) | [research/curated/INDEX.md](research/curated/INDEX.md) | Authoritative pages on PoE2 mechanics, by domain, and how to make builds (build-craft). Answer questions from here. |
| Sorted research | [research/sorted/INDEX.md](research/sorted/INDEX.md) | Claims extracted from raw sources, awaiting curation. Verification only. |
| Raw research | [research/raw/INDEX.md](research/raw/INDEX.md) | Sources captured as-is. Verification only. |
| Datasets | [data/INDEX.md](data/INDEX.md) | Structured catalogues (skills, supports, items...) with schemas. |
| Example builds | [examples/README.md](examples/README.md) | Made-up builds for trying the build tools. |
| Sub-projects | [projects/INDEX.md](projects/INDEX.md) | Builds, tools and studies that use the library. |
| Decisions | [decisions/INDEX.md](decisions/INDEX.md) | Why the harness works the way it does. |
| Governance | [governance/README.md](governance/README.md) | Pipeline, conventions, indexing, review, templates. |
| Path of Building data | [vendor/README.md](vendor/README.md) | Pinned PoB (PoE2) game data, fetched by `tools/pob_sync.py`. Grep, never read whole. |
| Local paths | [local/README.md](local/README.md) | Where PoB and your builds live on your machine (git-ignored). |
| Build experience | [ledgers/INDEX.md](ledgers/INDEX.md) | What earlier build work taught: the owner's verdicts, PoB vs the game, checked combos, upgrade prices, post-mortems, archetype shells. Query with `tools/ledger.py`. |
| Third-party material | [THIRD_PARTY.md](THIRD_PARTY.md) | Who owns the game text, data and code in here, and what may be shared. |
| Tools | [tools/INDEX.md](tools/INDEX.md) | Every harness tool: what it does, when to use it, the command. |
| Gaps | [gaps/INDEX.md](gaps/INDEX.md) | How to report a tool that fell short and data fetched from the web; `python tools/gaps.py list` shows both. Log every web trip. |
| Open items | [status.md](status.md) | What is waiting and on whom. |

Current game version tracked: **1.0.1**, in the game tables and in Path of Building 0.28.0 (see
[research/curated/patches/INDEX.md](research/curated/patches/INDEX.md)).
