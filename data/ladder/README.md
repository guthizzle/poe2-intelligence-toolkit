---
id: D-ladder
title: Ladder meta snapshots (poe.ninja)
summary: Dated poe.ninja snapshots: ascendancy shares, archetypes with supports/uniques/keystones, defences, passive tree heatmaps.
game_version: 1.0.0c
rows: 124044
source: R-0044/R-0652 (searches), R-0046/R-0653 (tree heatmaps; sample characters in R-0046), R-0049/R-0050 (archived leagues), R-0306 (creators) via tools/ladder_build.py, tools/ladder_tree_build.py and tools/creators_build.py
updated: 2026-12-23
---

> **The tables are not in Git, and setup can't fetch them.** poe.ninja's build pages refuse a program, so a snapshot is taken in a
> person's browser (steps below), then `python tools/get.py snapshot_meta --ladder <file>` saves it with that moment's prices.

What the ladder actually plays, per dated snapshot. For *why* a build works,
read the curated pages in `research/curated/meta/` first.

## Find something without loading the set

| You want | Open |
|---|---|
| Ascendancy shares, defences, main damage skills | `<snapshot>/overview.md` |
| One ascendancy's skills, uniques, keystones, anoints | `<snapshot>/by-ascendancy/<slug>.md` |
| Supports and pieces of one build | `grep -A10 '## <Ascendancy>: <Skill>' <date>/archetypes.md` |
| Whole-ladder uniques, keystones, anoints, spirit gems, gems | `<snapshot>/uniques.md`, `keystones.md`, `anoints.md`, `spirit-gems.md`, `all-skills.md`, `skills.md` |
| Which passive notables a build takes | `<snapshot>/tree/<slug>.md` (share and lift vs ladder), heatmap PNGs in `<snapshot>/tree/` |
| A concrete example build (PoB code) | `<snapshot>/tree/characters.md`, `<snapshot>/tree/pob/` |
| What notable creators (Fubgun, Jungroan...) run now, and how much it weighs | `<date>-creators/INDEX.md`, then `builds.md`; rule in `research/curated/meta/notable-creators-1-0.md` |

## Snapshots

| Date | League | Characters | Index |
|---|---|---|---|
| 2026-12-23 | Conquerors of Wraeclast (1.0.0c) | 124,044 (level 90+) | [2026-12-23/INDEX.md](2026-12-23/INDEX.md), what moved: [changes.md](2026-12-23/changes.md) |
| 2026-12-20 | Conquerors of Wraeclast (1.0) | 124,058 (level 90+) | [2026-12-20/INDEX.md](2026-12-20/INDEX.md) |
| 2026-12-21 | Runes of Aldur (0.5, archived) | 124,118 (level 80+) | [2026-12-21-runes-of-aldur/INDEX.md](2026-12-21-runes-of-aldur/INDEX.md) |
| 2026-12-21 | Forbidden Rites (0.5.5, archived) | 124,083 (level 80+) | [2026-12-21-forbidden-rites/INDEX.md](2026-12-21-forbidden-rites/INDEX.md) |
| 2026-12-21 | Notable creators, Conquerors of Wraeclast (1.0) | 32 (24 creators, streamers view) | [2026-12-21-creators/INDEX.md](2026-12-21-creators/INDEX.md) |

## Meaning of the numbers

- Counts are characters poe.ninja indexed (level 90 to 100), not players.
  Share = count / characters in that search.
- Life, ES, eHP and DPS are 25th / 50th / 75th percentiles of the 100
  characters a search lists first. Life 1 = Chaos Inoculation.
- poe.ninja "uniques" include pseudo items (Rare Ring...); unique tables here
  leave those out. poe.ninja "main skills" include buffs and setup skills;
  `dps.skill` (overview column) is the damage skill.
- Lift (tree pages) = share in that ascendancy or build / share on the whole
  ladder. Above 2x means the node is characteristic of it.

## When to take the next one

A week after a new league or a big balance patch, and every second week while a league runs. Creators (step 5) with every second
snapshot. In between, say the snapshot's date with its numbers. A day after a small patch little has moved: from 20 to 23 December only
two ascendancies moved by more than one point.

## How a snapshot is taken (be polite to poe.ninja)

Rules: decision 0008. The builds pages are read through page JS in the in-app
browser: from a cloud container they answer 403 with a Cloudflare challenge
(retested 2026-12-22). Don't work around it. The economy (price) API does work
from the container: `python tools/prices_capture.py`.

1. Open `https://poe.ninja/poe2/builds/<league>` and read the search URL and
   its version hash from the page's network requests (it changes on deploy).
2. Fetch searches one at a time, at least 8 s apart, stopping on the first
   non-200: unfiltered, `&class=<Ascendancy>` for each ascendancy, then
   `&class=..&skills=<damage skill>` for each ascendancy's top damage skills.
   Add `&heatmap=true` to get the `passiveids` dimension (tree heatmap).
   `tools/ladder_capture.js` does all of this: paste it into the page, call `ladder.run("<league slug>")` and leave the tab alone
   for half an hour.
3. `ladder.file("meta", {...})` and `ladder.file("tree", {...})` give the two jsonl texts. Save them as a download, or return them
   zipped and in parts of 200,000 characters through the browser tool, whose long results land in a file here (compare a SHA-256).
   Land both raw.
   Per-character calls (`/api/protected/characters/...`) only for a handful of
   examples, 20 s apart: fast calls are refused
   on 2026-12-20.
4. `python tools/ladder_build.py research/raw/<date>_poeninja-meta.jsonl --since <the older one>` and
   `python tools/pob_sync.py && python tools/ladder_tree_build.py research/raw/<date>_poeninja-tree.jsonl`.
5. Creators (decision 0013): open `https://poe.ninja/poe2/builds/streamers`
   once (all 8,842 rows arrive in one request; type in the Streamer box, it
   filters in the page), pick each listed creator's current 90+ mains, fetch
   each character 20 s apart, land the summaries as
   `research/raw/<date>_poeninja-streamer-builds.jsonl` (format: R-0306) and
   run `python tools/creators_build.py` on it.
