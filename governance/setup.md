# Setting up a fresh copy

Git holds the tools, the library and the default settings. Game tables are built on your machine, and your own data
(prices, listings, verdicts, sales, builds, test results) lives in a private folder that Git ignores.

## Steps

You need Python 3.11 or newer and git.

1. `pip install -r tools/requirements.txt`
2. Optional: choose where your private data goes. Give `tools/task.py start` `--data <folder>` once, set `POE2_DATA_DIR`, or copy `local/paths.example.json` to
   `local/paths.json` and fill in `data_dir`. Otherwise it goes in `workspace/` here. Several copies of the toolkit that
   should share data need the same folder. They can save at the same time: each session adds rows to files of its own.
3. `python tools/setup_toolkit.py`. It takes about 90 seconds and ends with "Ready". `--empty` makes only the
   private folder and fetches nothing.
4. `python tools/check.py`, then `python tools/tests/run.py`. Tests that need data this copy doesn't have are left out, and
   the last lines count them. In a copy with all its own data, `run.py --all-data` runs every one.
5. Optional, to measure builds: `python tools/setup_toolkit.py --engine` (Linux or macOS with make and a C compiler).

Run step 3 again at any time: it skips what is done. It never overwrites a table that is kept in Git or a file in your
private folder. Merging main can move the pins but not your tables: `task.py start` then warns, and step 3 brings them up
to date (`--rebuild` when your private folder has no saved tables). After moving the Path of Building pin (`python tools/pob_sync.py --update`), add `--rebuild`.

## Your own fuller tables

A copy built by setup has the gaps listed below. If you have fuller tables, run
`python tools/setup_toolkit.py --save-tables` in the copy that has them. It packs them into `tables.tar.gz` in your private
folder, and every other copy that uses that folder loads them when it runs setup. `--rebuild` ignores the pack and builds
everything from the pinned sources again.

## What it fetches

| From | What | Pinned in |
|---|---|---|
| [Path of Building (PoE2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2), and an older version for what changed since 0.5 | Uniques, gems, passives, ascendancies, trade modifier ids | `vendor/pob-poe2.lock`, `vendor/pob-poe2-old.lock` |
| [RePoE](https://github.com/repoe-fork/poe2) and [dat-export](https://github.com/repoe-fork/dat-export), the game client's own tables | Items and modifiers, monsters, keywords, areas, atlas, constants, achievements, stats, buffs, dialogue options, hideout decorations | `vendor/repoe-poe2.lock` |
| poe.ninja's economy pages and the official exchange feed | Today's prices, only when none are saved yet | Not pinned: dated |

Setup sends nothing to the trade site or poe2db.

## One command for each kind of data

`python tools/get.py` lists every kind, whether it is here and where it comes from. `python tools/get.py monsters` fetches one, and
setup simply runs them all. Agents can also call `fetch_data` (`harness/README.md`). A table that came from fuller sources, such as
your own pack, is never built over unless you say `--replace`.

Tools read all of it from one database, `db/game.sqlite`, which builds itself in about two seconds and again when a table changes
(`python tools/db.py`, decision 0030).

What you and your agents save (prices, verdicts, combos, gaps...) is read from a second one, `db/records-<version>-<folder>.sqlite`, which fills itself from the
private folder (`python tools/records.py`, decision 0031). `python tools/check.py` warns when a saved row was changed or vanished. `accept` says a change was meant, and
the row still counts. Rows that were never real (a test wrote them) go with `take-out`, in every copy's own database.

`python tools/get.py snapshot_meta` saves a dated snapshot of the meta: prices by itself, the ladder from a browser capture.

## What a fresh copy does not have

| Missing | Effect | How to get it |
|---|---|---|
| Real modifier weights | `tools/mods.py` lists what can roll, with odds unknown | `python tools/get.py weights` reads poe2db, one page a second. Its pages are CC BY-NC-SA 3.0: for your own use, not to publish |
| Ladder statistics | No shares of builds, skills or uniques | A browser capture: `data/ladder/README.md`. poe.ninja says its builds API is not for third-party use, so read its terms first |
| The player's own characters | Advice on them rests on what the player says | They connect their account on poe.ninja once, then `python tools/characters.py` (reading one needs a browser). Or a build saved from Path of Building |
| Which slot each verisium alloy modifier goes on | An alloy craft (such as cast speed on gloves) reads as "this base can't roll it" | Check the alloy in game |
| 20 uniques Path of Building lacks (14 older ones, and 6 new in 1.0, five of which have no published modifiers anywhere), flavour text, patch notes, release league and some level requirements | They read as unconfirmed, or the field is blank, so `find.py --uniques --new` misses most | Look up the item |
| 9 placeholder keywords (Str, Dex, One-Handed and the like) | Nothing: the game gives them no definition either | - |
| The modifiers a destruction rune adds to sceptres, and some liquid emotion lines | They read as "can't roll it" | `python tools/get.py weights` doesn't add them either; poe2db lists them |
| Currency, gems, waystones and tablets in `data/trade/items.tsv` | No trade link by name for those | Add the site's own list by hand: `data/trade/README.md` |
| Verdicts, upgrade prices | `tools/ledger.py` says there are none yet | They grow in your private `ledgers/` as you add them |
| Rare item listings | `tools/listings.py` says there are none yet | The guarded trade search, off until you turn it on: `governance/trade-access.md` |

**A second copy or account of the same owner** has none of their rules, minimums, verdicts and builds until it is given them: `python tools/shared_records.py take <folder>`,
where the folder is the private folder of the first copy or a copy of it in a private repository. Every `task.py start` then takes what is new, and finds such a repository
by itself when it lies beside this one. `give <folder>` puts back what this copy saved. Without them every job starts with a WARNING, and its receipt says so.

Trade links are made offline and work straight away. Searching the trade site is never part of setup: Grinding Gear Games
does not publish that interface, so read `data/trade/README.md` before you use the guarded search.
