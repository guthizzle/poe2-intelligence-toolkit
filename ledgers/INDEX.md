# Build-experience ledgers

What earlier build work taught: the owner's verdicts, PoB vs the game, checked
combos, upgrade prices, post-mortems, archetype shells. Rules and workflow:
[README.md](README.md). Query with `python tools/ledger.py`; counts below are
written by `python tools/ledger.py index`, do not edit them by hand.

<!-- counts:start -->
| Ledger | File | Rows | Last row | Summary |
|---|---|---|---|---|
| verdicts | verdicts.jsonl in your private data folder | - | - | The owner's verdicts on pitches, builds and advice, with reason tags; checked before every pitch. |
| predictions | [predictions.jsonl](predictions.jsonl), and yours in your private data folder | 40 | 2026-12-24 | PoB's number vs the game's, per mechanic: measured tests and known PoB misses, with corrections. |
| combos | [combos.jsonl](combos.jsonl), and yours in your private data folder | 113 | 2026-12-23 | Skill, support, unique and tree interactions checked to work, half-work or be broken in 1.0. |
| pob-deltas | pob-deltas.jsonl in your private data folder | - | - | PoB's DPS/eHP change from one passive cluster, support or gear mod, with its context and cost. |
| stat-prices | stat-prices.jsonl in your private data folder | - | - | One upgrade's gain (PoB DPS/eHP %) and its price in divines, so cheap gains come first. |
<!-- counts:end -->

| Folder | Index | What it holds |
|---|---|---|
| postmortems/ | [postmortems/INDEX.md](postmortems/INDEX.md) | One page per finished or dropped build: what was slow, wrong, and what saved time. |
| archetypes/ | [archetypes/INDEX.md](archetypes/INDEX.md) | Known-good starting shells per build type, improved by each post-mortem. |
