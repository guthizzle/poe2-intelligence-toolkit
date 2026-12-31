# New patch: what to refresh, in order

One list for a patch, a hotfix that changes numbers, or a new league. Work from the top: later steps read what earlier
ones write. Each step's details stay in the file it names. Skip a step only when its source hasn't moved yet, and leave a
`status.md` row for it.

| # | Refresh | How | Done when |
|---|---|---|---|
| 1 | Patch notes | Land them raw (`pipeline.md`, section 4). **On hold:** no agent runs `tools/official_notes.py` until the owner approves a permitted source; the owner pastes the notes or saves the page. | A raw entry and a page in `research/curated/patches/` that lists the library pages it affects |
| 2 | Stale pages | `python tools/patch_effects.py <the raw notes> --unmatched` lists the pages, builds and tests that name each changed thing, and the lines it can't place. Read both, then set the pages that really change to `status: stale`. Until step 11 their answers carry that label. | `python tools/check.py` passes |
| 3 | Path of Building | `python tools/pob_sync.py --update`, then `python tools/pob_headless.py setup` and `python tools/get.py pob_facts` (`pob-facts`). Upstream is often days behind the patch: check that its change list names it. | `python tools/tests/run.py pob` passes |
| 3a | The tree on the builds page | `python tools/tree_art.py`, then `python projects/app/gather.py <folder>` and publish its `tree/` files | The Tree tab of a build on the new tree opens and its points equal PoB's |
| 4 | Gems, ascendancies, passives | `gem_catalogue.py`, `ascendancy_build.py`, `passives_build.py`, `tree_diff.py` (`passive-weights` by `weights_carry.py`, `skill-gems-1_0`, `ascendancies`, `passives-1_0`, `passive-tree-diff-0_5-to-1_0`; steps in each one's README) | `python tools/datasets.py` names no dataset behind its source |
| 5 | Item bases and modifiers | `item-bases` and `item-mods` together: move `vendor/repoe-poe2.lock`, then `python tools/get.py items`; with poe2db's weights, the three steps in `data/item-mods/README.md` | As 4 |
| 6 | Uniques | The four steps in `data/uniques/README.md`, then `python tools/get.py affinities` | The build prints no unexplained difference |
| 7 | Where PoB and the client disagree | `python tools/modifier_diff.py`; look into each new line and explain it in `tools/modifier_diff_known.json` | It exits 0 |
| 8 | Keywords, areas, atlas, constants, achievements, stats, buffs, dialogue, wombgifts, atlas trees | After step 5 moved the pin: `python tools/get.py keywords areas atlas constants achievements client_stats buffs dialogue wombgift_rates decorations wombgift_tree atlas_tree stonefist conditions` (`keywords`, `world-areas-1_0`, `atlas-passives-1_0`, `game-constants-1_0`, `achievements-1_0`, `client-stats`, `buffs`, `npc-dialogue`, `wombgift-rates`, `hideout-decorations`, `wombgift-tree`, `atlas-tree`, `stonefist`, `conditions`), with `--replace` over tables from an older capture | As 4 |
| 8a | Monsters | `python tools/get.py monsters --replace`, or the three steps in `data/monsters-1_0/README.md`, if the notes or a new league change monsters | `tools/tests/test_monsters.py` passes |
| 9 | Version named by the tools | `VERSION` in `tools/client_tables.py`, `GAME_VERSION` in `tools/weights_carry.py`, the two lines in `tools/prices_build.py`; the boss's numbers in `tools/juice_boss.py` if the notes touch monsters, waystones, tablets or Delirium | `python tools/tests/run.py quick` passes |
| 9a | Saved PoB results | `python tools/weights_carry.py` (about 10 minutes), before anyone makes a tree: until then no result of the old version counts | It says how many still count; commit the file it writes beside `vendor/pob-poe2.lock` |
| 10 | Builds | `python tools/rerun_builds.py`, look into every number that moved, then `--save`. Run `python tools/build_check.py` on each build in play. | Each moved number has a reason. The owner hears of any figure they were given that changed |
| 11 | Library pages | Re-check each stale page: `python tools/review_page.py show <page>` puts its claims beside the new game text. Correct, then `status: current` and the new `game_version`. Most used first: `python tools/review_queue.py`. | No stale page left, or a `status.md` row names the rest |
| 12 | Tests in game | Reopen each answered test whose mechanic the notes change: step 2's list names them (`projects/test-lab/protocols/INDEX.md`) | Its page says which version it was measured on |
| 12a | Secrets | Major patch or new league: compare the new client's quest flags, hidden voiced lines and exchange slots with the last version's (how: `research/curated/secrets/secrets-1-0.md`, "How it works"), and read what players found. Start `research/curated/secrets/secrets-<patch>.md`. | The page lists each find as steps with its label, or says none was found and what was searched |
| 13 | Prices | `data/prices/README.md`. New league: first add its name and start date to `LEAGUE_STARTS` in `tools/prices.py`; from then on every tool refuses the old league's prices, and none is deleted. Then `python tools/prices_refresh.py` | `python tools/prices.py show "Divine Orb"` gives today's |
| 14 | Trade site's modifier list | Only after a new league or new modifiers. No automatic source is permitted: the owner saves the pages by hand (`data/trade/README.md`). | `python tools/trade_link.py` makes a link for a new modifier |
| 15 | Build stages | `data/build-stages` holds quest points, resistance penalties and levels: compare them with the patch notes, then `python tools/datasets.py stamp data/build-stages` | `python tools/tests/run.py --suite "build stages"` passes |
| 16 | Ladder | A week into the league (`data/ladder/README.md`) | The meta pages name the new date |

A hotfix that changes no number needs steps 1 and 2 only. Old captures, prices and results are never deleted or overwritten:
a new version gets new files.
