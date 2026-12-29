# Build-experience ledgers: what earlier build work taught

Agents start every build thread knowing nothing about the last one. These
ledgers carry the lessons across: the owner's taste, where PoB is wrong, which
interactions were already checked, what upgrades cost, how past builds went
and the shells that work. When to use them: `governance/jobs/build.md`,
decision 0014.

| System | Where | Written by | Read when |
|---|---|---|---|
| 1. Verdicts log | `verdicts.jsonl` (V-) | the thread that hears the owner's verdict | before every pitch or build proposal (`pitch-check`) |
| 2. Prediction vs reality | `predictions.jsonl` (PV-) | the thread that reads a test result or finds a PoB miss | before quoting a PoB number (`corrections`) |
| 3. Proven combos | `combos.jsonl` (C-) | whoever checks an interaction (text, PoB, test) | before pitching or relying on an interaction (`pitch-check`, `show combos --grep`) |
| 4. Stat value per currency | `stat-prices.jsonl` (SP-), prices from `data/prices/` | build threads pricing upgrades | when ranking gear upgrades (`value`) |
| shared: PoB deltas | `pob-deltas.jsonl` (PD-) | `tools/tree_weights.py` and build threads | tree, support and gear-mod choices |
| 5. Post-mortems | `postmortems/` (PM-) | the thread that finishes or drops a build | before starting a build of the same kind |
| 6. Archetype templates | `archetypes/` (A-) | improved by each post-mortem | when starting a new build |

Everything goes through `python tools/ledger.py` (stdlib only). Read with
the queries below, never by opening a whole `.jsonl`. A ledger that isn't in
Git here is in your private data folder (`governance/setup.md`).

## Common row header

Every ledger row is one JSON object on one line:

| Field | Meaning |
|---|---|
| `id` | ledger prefix + number (given by `add` if left out) |
| `date` | YYYY-MM-DD the lesson was learned (given by `add` if left out) |
| `game_version` | patch it holds for, e.g. `1.0.0c` |
| `build` | build or pitch name, or `general` |
| `evidence` | non-empty list: R-/S-/T-/PM- ids, curated ids (`mechanics/poison`), decision numbers or file paths |
| `confidence` | `measured` (read from a saved in-game capture, which `evidence` must name), `pob-result` (PoB calculated it), `confirmed` (game text or the owner in game), `likely`, `unverified` |
| `by` | thread or task that wrote it |
| optional | `build_sha1`, `pob_commit`, `notes` |

Rows up to PD-038673, and PV-0015, PV-0016 and C-0017, say `measured` for
numbers PoB worked out. They aren't rewritten; `show` and search print
`known_by: PoB result` for them (tools/known_by.py, governance/testing.md).

A saved row is never edited. When one is wrong or out of date, `python tools/ledger.py correct <id> --json '{"correction": "..."}'`
saves a copy with those fields changed and `corrects` naming the old row. Every query then shows the new one only.

`python tools/ledger.py fields <ledger>` prints each ledger's own fields and
allowed values. In the private folder each session adds to a file of its own beside `<name>.jsonl`, and ids are
18 digits or more, so sessions saving at once lose nothing. Rows are append-only: to correct one, add a new row and say
`"notes": "supersedes V-0007"`.

Where a lesson is new game knowledge (a mechanic, an interaction), land the
source raw first (`research/raw/`, `governance/pipeline.md`) and cite its
R- id. What the owner says lands raw, reworded, as a `chat` entry (R-0100, R-0320).

## 1. Verdicts log

One row per verdict the owner gives on a pitch, build, support, tree change,
item idea or process: `subject`, `kind` (pitch | build | advice | support |
tree | item | process | taste), `verdict` (picked | liked | neutral |
rejected), `tags` (reason tags, `python tools/ledger.py tags`), `quote` (their
words), `lesson` (the rule it teaches), `watch` (words that should flag a
new pitch: skill, item and mechanic names, or phrases like `stance`).

**Before you pitch** (any build concept, support set or upgrade list):

1. `python tools/ledger.py pitch-check "<your pitch text>"`. It prints every
   past verdict whose `watch` words appear, and every broken or partial combo
   whose pieces appear.
2. For each hit, change the pitch or say in it why this case differs.
3. Check the pitch against the liked tags (`trigger-engine`, `resource-loop`,
   `extreme-stat`, `off-class`, `cross-system`, `max-power`) and the hard
   rules (`uncapped-res`, `low-rarity`, `weak-bossing`). Say which it hits.

**After the owner answers**: add one row per verdict, in the same turn, with their
words in `quote`. A pick is a verdict too.

## 2. Prediction vs reality

PoB is the fastest number but not the game. One row per gap between them:
`mechanic` (short tag, e.g. `spark-rehit`), `skill`, `pob` and `game`
(numbers, or null when the miss is that PoB has no number), `unit`,
`basis` (in-game-test | game-text | player-report | pob-source), `status`,
`correction` (how to fix PoB's number), and `test` (T- id) for measured rows.

- `measured`: an in-game test read by a tool (projects/test-lab) gave
  `game`; needs `basis: in-game-test`, `test` and numbers on both sides.
- `known-miss`: PoB doesn't model something game text says.
- `config-trap`: PoB can model it, but files are often set up wrong.

**When the owner sends an in-game result** (the owner will whenever they come):

1. Read it from hard data (governance/testing.md, projects/test-lab), fill
   the protocol's Result and land it raw (`source_type: in-game`).
2. Record PoB's prediction for the same conditions (same file, same config)
   and add a `measured` row: `python tools/ledger.py add predictions --json
   '{"build": ..., "mechanic": ..., "pob": <PoB>, "game": <measured>,
   "test": "T-00nn", "basis": "in-game-test", "status": "measured",
   "confidence": "measured", "evidence": ["R-0nnn", "T-00nn"], ...}'`.
3. If the ratio differs from 1 by more than the test's noise, write the
   correction on the curated page for that mechanic too (through review).

**Before you quote a PoB number**: `python tools/ledger.py corrections`
(or `--mechanic <tag>`) lists every known miss, with how each is known.
In-game measurements come first, each on its own as one test: they are never
averaged. Apply the correction and say you did.

## 3. Proven combos

One row per interaction that was checked: `pieces` (names as they appear in
game: gems, uniques, notables, keystones), `claim`, `result` (works |
partial | broken), `why`. Only checked interactions: a row needs evidence
(game text, PoB source, a test or the owner in game). An idea nobody has checked
is not a row; check it first.

New combos are saved in your private folder and read together with the ones in Git. One that would help anyone goes to Git with
`python tools/ledger.py share C-<id>`, which leaves out the build's name; then commit it. PoB corrections
work the same way (`share PV-<id>`). Where one gives a build's own DPS, reword it with `--json`, such as 2 against PoB's 1.

## 4. Stat value per currency

One row per priced upgrade: `change`, `slot`, `delta` (`dps_pct`, `ehp_pct`
from PoB, on the build's own file), and either `price_key` (`page`, `name`,
optional `base`, `corrupted`: looked up in the newest
`data/prices/<date>/prices.tsv`, built by the item-value work) or `price`
(`divine`, `source`) for rares and single mods poe.ninja doesn't list. `pd`
can point at the pob-deltas row that measured the gain.
`roll` says which roll or version the gain needs (`+5 to Level of all Curse
Skills`), or `any` when every copy gives it; a new row can't be saved without it.
If the gain needs one roll of a unique, give that version's price: poe.ninja only has the cheapest copy of any roll, so without it `value` shows
the row with no rank. Without a `base`, the cheapest base is used.
`delta` keys are `<stat>_pct` (`dps_pct`, `ehp_pct`, `rarity_pct`,
`res_pct`...). `python tools/ledger.py value --build <name> [--by ehp|rarity]`
ranks upgrades by that stat gained per divine. Buy from the top, after resistances and rarity are met.

## Shared: PoB deltas

Measured PoB change of one passive cluster, support or gear mod
(`change_kind`, `key`, `name`, `method`, `context`, `cost`, `baseline`,
`delta`). Written by `tools/tree_weights.py` (passive clusters) and by any
thread that measures a support or gear swap. `python tools/ledger.py add` or that tool gives the id.

Passive-cluster rows (`tools/tree_weights.py`, research/curated/build-craft/tree-weighting.md):

- `key` is the PoB tree node id; `delta` is what having the node adds,
  as % of the build without it (`dps_pct`, `ehp_pct`).
- `method`: `leave-one-out` (an allocated node removed), `add-node` (a
  candidate added on top of its travel path), `add-path` (a whole path,
  written by `optimise`; `nodes` lists the path), `add-node-zero` (one row
  per run whose `nodes` list holds every candidate that added nothing, to
  keep the file small).
- `context` is the build's tag list (`skill:`, `asc:`, `class:`, `type:`,
  `dmg:` over 15% of hit damage, `ail:`, `crit` at 30%+, `minion`); the
  ranker weighs rows by how similar that list is to the new build's.
- Don't read this file: ask `python tools/tree_weights.py rank <build>`.
  `measure` and `optimise` add rows on every run; that is how it learns.

## 5. Post-mortems

When a build is finished, shipped or dropped, write
`ledgers/postmortems/PM-nnnn-<slug>.md` in your private folder (`python tools/paths.py`) from `governance/templates/postmortem.md`:
what was asked, what shipped, what was slow, what was wrong (with the
verdict and prediction rows it produced), what saved time, and what the
next build of this kind should do first. Then update the archetype template
it belongs to. The owner will add in-game impressions as and when; add them to the
post-mortem's "In game" section and a predictions row for any number.

## 6. Archetype templates

`archetypes/A-<slug>.md` (template `governance/templates/archetype.md`): a
known-good starting shell per build type (job map, support slots by job,
defence layer, resistance and rarity plan, tree regions, juice-boss bar,
traps). Each cites curated ids and ledger rows instead of copying content.
Every post-mortem of that type ends by improving its template and adding a
line to the template's change log.
