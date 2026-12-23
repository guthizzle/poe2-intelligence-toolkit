---
id: build-craft/tree-weighting
title: Building passive trees from learned weights
summary: Shortlist tree candidates from weights learned from past PoB runs (tools/tree_weights.py); about 10x fewer PoB checks.
domain: build-craft
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0246]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Don't make PoB check every reachable notable. `python tools/tree_weights.py
rank <build>` lists the most promising candidates from what earlier PoB runs
measured on similar builds. `optimise` searches the whole tree on every core
and proves the result in PoB; `stages` does it for every stage at once. Every run writes its measurements to
`ledgers/pob-deltas.jsonl`, so the next build starts with more data
(decision 0015). [S-0246]

## How it works

1. **Measure.** One PoB process stays loaded. Each node change goes through
   PoB's own tooltip calculator, about 13 ms each. That is roughly 25 times
   faster than reloading the build file. [S-0246]
   - `measure` removes every allocated node one at a time.
   - It also adds every notable or keystone within 8 points, on top of its
     travel path.
   - Each result becomes a row: node id, what it added (% DPS, % eHP), the
     points it cost and the build's context tags.
2. **Context.** Each build gets tags: main skill, ascendancy, class, skill
   types (attack, spell, projectile, area, minion...), damage types over 15%
   of the hit, ailments it deals, crit at 30% or more. A node's learned value
   is the similarity-weighted mean of its rows from other builds. A
   fire-damage notable learned on fire builds says little about a cold
   build.
3. **Prior.** A node with no learned rows gets a cold-start score. It has
   two parts: how many of the node's stat-text tags the build shares, and
   the node's share on the ladder heatmap for that ascendancy and skill
   (R-0046 via S-0246). The score is scaled to a typical useful node of the
   same kind. Learned rows replace it as they build up. Popularity never
   outranks a measurement, so trees don't drift toward the meta.
4. **Rank.** Score per point = the summed estimate of the target and its
   travel nodes, plus 0.3 x eHP, divided by the points it costs.
5. **Optimise.** (`tools/tree_search.py`, rebuilt 2026-12-23.)
   - Idle passives go first, and travel takes the shortest route.
   - Then it gives back 3 to 18 points of the weakest branches at a time,
     reroutes, and grows again from the best-ranked candidates.
   - It keeps a change only if PoB says the score rose. Losing resistance,
     chaos resistance, Spirit, gear requirements or mana costs score, and so
     does going under 90% of the effective life (`--life-floor`).
   - Oracle-only passives are never offered. Passives PoB can't judge stay
     and are listed; `--value "Curse Duration=0.2"` gives such an effect a
     worth, `--bolts` counts extra crossbow bolts.
   - First, and whenever that stalls, it takes a wide look (`tools/tree_rough.py`): PoB
     measures every passive alone, thousands of whole trees are compared by
     adding those effects up, and PoB judges the best few.
   - A passive that lets the worn weapons be held (Giant's Blood) stays.
   - The result is written to a copy and loaded again. It is refused if PoB
     drops a passive or shows less.

## Numbers

Benchmarks on 22 builds: 15 ladder characters and 7 of ours. Each test
leaves out the tested build's own rows. [S-0246]

| What | Result |
|---|---|
| True best 5 candidates found in the top 15 / top 30 (21 other builds learned) | 57% / 69% (random: about 3%) |
| Same, prior only / 3 / 7 / 14 / 21 builds learned | 30% / 40% / 47% / 52% / 57% (top 15) |
| Optimiser, shortlist 30 vs full scan, 8 builds | 10.4x fewer PoB checks, 4.6x less time, same tree on 4, 82% of the total gain |

The optimiser row is about the first version, kept for its shortlist result.

The 2026-12-23 version, PoB results on 1.0.0c with four cores [S-0246]:

| Build | Start | Time | Full DPS | Effective life |
|---|---|---|---|---|
| Toad Stormweaver, level 100, 123 points (R-0606) | an empty tree | 5.4 min | 29.30M against 28.11M | 30,032 against 29,797 |
| Cyclone Gemling, level 95, 118 points | its own tree | 3.5 min | 5.55M against 4.90M | the same |
| Toad Stormweaver, wide look first | an empty tree | 2.1 min | 28.78M against 28.11M | 34,157 against 29,797 |
| Cyclone Gemling (newer file), wide look first | its own tree | 2.4 min | 5.47M against 4.94M | the same |

The two "wide look first" rows came in with pull request 235 (23 December) and have no raw note: unverified. The toad tree it is compared with came from another thread's own search and
was then improved by the owner. Without the wide look the search ended at 23.8M.

The ranking improves with every build measured. That improvement is the
whole point of the ledger.

## Interactions

- Use it inside `review-checklist`, step C. `rank` and `optimise` suggest
  tree changes. Each one still needs the four-part tree format, with points
  from `tools/tree_path.py swap`.
- Bossing: the optimiser's objective is PoB's. Score the finished tree with
  `tools/juice_boss.py` (endgame/juiced-map-boss).
- Stage loadouts: `stages` works from the last stage backwards, so no stage
  gives a passive back. `--write` makes a copy; neither command changes the
  build itself.

## Pitfalls

- Held skills whose text says "Modifiers to Attack speed also affect this
  Skill's cost" (or Cast speed) cost more than PoB shows. `pob/server.lua`
  adds it, leaving out the skill's own speed modifiers. Which of those the
  game counts isn't measured, so the cost may be somewhat lower. [S-0246]

- **PoB-blind value.** Nodes that feed loops PoB doesn't model (banners,
  re-hits, Remnants, cooldown recovery) look worthless to it. The search
  will happily drop them: the banner bomber result "+155% DPS" is that
  trap. Check every dropped node against the job map before proposing it.
  [S-0246]
- **Defence trades.** With eHP weighted 0.3, the first version bought DPS
  with eHP: Titan lost 19.6% and the banner bomber 11.2%. Now 10% is the
  most it may cost; `--life-floor 1` allows none. [S-0246]
- **Config matters.** Ladder exports carry their owners' PoB config.
  Relative node values are usable; their absolute gains are not.
- **Patches.** Rows count for the PoB version and `game_version` they were
  measured on. After either moves, `python tools/weights_carry.py` tries every
  saved passive on both versions: those that match keep counting, the rest are
  kept as old. Until it has run, no older row counts.
- **Weapon-set and jewel-granted nodes** are never refunded. Attribute
  nodes are skipped in measurement.

## Open questions

- None for trees. Supports and gear mods are measured per build by
  `tools/tree_weights.py supports` and `tools/gear_search.py`; the ledger
  itself still holds passive clusters only.
