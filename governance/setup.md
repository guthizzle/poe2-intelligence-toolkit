# Setting up a fresh copy

Git holds the tools, the library and the default settings. Game tables are built on your machine, and your own data
(prices, listings, verdicts, sales, builds, test results) lives in a private folder that Git ignores.

## Steps

You need Python 3.11 or newer and git.

1. `pip install -r tools/requirements.txt`
2. Optional: choose where your private data goes. Give `tools/task.py start` `--data <folder>` once, set `POE2_DATA_DIR`, or copy `local/paths.example.json` to
   `local/paths.json` and fill in `data_dir`. Otherwise it goes in `workspace/` here. Several copies of the toolkit that
   should share data need the same folder. They can save at the same time: each session adds rows to files of its own.
3. `python tools/setup_toolkit.py`. It takes about a minute and ends with "Ready".
4. `python tools/check.py`, then `python tools/tests/run.py`. Tests that need data this copy doesn't have are left out, and
   the last lines count them. In a copy with all its own data, `run.py --all-data` runs every one.
5. Optional, to measure builds: `python tools/setup_toolkit.py --engine` (Linux or macOS with make and a C compiler).

Run step 3 again at any time: it skips what is done. It never overwrites a table that is kept in Git or a file in your
private folder. After moving the Path of Building pin (`python tools/pob_sync.py --update`), add `--rebuild`.

## Your own fuller tables

A copy built from Path of Building alone has the gaps listed below. If you have fuller tables, run
`python tools/setup_toolkit.py --save-tables` in the copy that has them. It packs them into `tables.tar.gz` in your private
folder, and every other copy that uses that folder loads them when it runs setup. `--rebuild` ignores the pack and builds
from Path of Building again.

## What it fetches

Only [Path of Building (PoE2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2), at the commit in
`vendor/pob-poe2.lock`, and an older version (`vendor/pob-poe2-old.lock`) for what changed since 0.5. Item bases, modifiers, uniques, gems, ascendancies, trade mod ids and areas are all built from it.
Setup sends nothing to the trade site, poe.ninja or poe2db.

## What a fresh copy does not have

| Missing | Effect | How to get it |
|---|---|---|
| Real modifier weights | `tools/mods.py` lists what can roll, with odds unknown | Not published by a source this toolkit may fetch |
| Which slot each verisium alloy modifier goes on | An alloy craft (such as cast speed on gloves) reads as "this base can't roll it" | Check the alloy in game |
| Tablet, waystone and relic modifiers and uniques | Those items read as unconfirmed | Not in Path of Building's item files |
| The game's own modifier groups, where Path of Building's differ | `tools/affix_check.py` can miss two modifiers that can't be together, such as two movement speeds on boots | Check the pair in game |
| Flavour text, and patch notes per unique | Blank in `data/uniques` | Look up the item |
| Keywords, atlas passives, achievements, client constants, ladder statistics | Those datasets are absent | Add them yourself from a source you may use |
| Verdicts, PoB corrections, upgrade prices | `tools/ledger.py` says there are none yet | They grow in your private `ledgers/` as you add them |
| Prices and listings | Price tools say there are none yet | `python tools/prices_capture.py` fetches poe.ninja's; you choose when |

Trade links are made offline and work straight away. Searching the trade site is never part of setup: Grinding Gear Games
does not publish that interface, so read `data/trade/README.md` before you use the guarded search.
