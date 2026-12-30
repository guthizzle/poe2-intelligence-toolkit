---
id: build-craft/tree-weighting
title: Building passive trees from learned weights
summary: Shortlist tree candidates from weights learned from past PoB runs (tools/tree_weights.py); about 10x fewer PoB checks.
domain: build-craft
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0246]
updated: 2026-12-30
reviewed: pending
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
5. **Optimise.** (`tools/tree_search.py`, rebuilt 2026-12-23 and 2026-12-29.)
   - **Whole trees, not next steps.** PoB measures what every passive does
     alone. `tools/tree_rough.py` then compares about 10,000 whole trees a second
     on those numbers, PoB judges the best hundred or so, and the winner is
     measured anew until nothing better comes out. Then it looks on from the
     runners-up, as passives add something else there. So a cluster behind a long way counts with
     its way, and small passives count only for what they add to the whole.
   - Accuracy, critical chance, critical damage, speed and the rest of the
     damage add up apart and then multiply. That is how passives that only pay
     together (critical chance and critical damage) find each other.
   - Then it gives back the weakest 3 to 12 points and grows again, and tries
     whole clusters, one or two at a time, paid for with the weakest branches.
   - Steps plan in whole clusters: a small passive comes with the notable,
     keystone or worn jewel's socket it leads to, or closes a ring in such a
     cluster, and a cut takes the whole way along. Clusters usually pay best,
     but not always: a small passive may also stand alone when it gives
     clearly more for its point than the best whole cluster in reach, as PoB
     measures it on this build. `tools/small_passives.py` lists both.
     `build_check.py` refuses any other loose small passive (`loose-small`),
     in PoB files and in `.build` files. Points that buy nothing worth them
     stay free; a stage starts the way to the next stage's cluster with them.
   - It keeps a change only if PoB says the score rose. Losing resistance,
     chaos resistance, Spirit, gear requirements or mana costs score, and so
     does losing effective life (half a percent of damage for each percent,
     and far more under 90%, `--life-floor`).
   - New attribute passives first fill what gear and gems need, then give the
     attribute worth most to the build.
   - Oracle-only passives are never offered. Passives PoB can't judge stay
     and are listed; `--value "Curse Duration=0.2"` gives such an effect a
     worth, `--bolts` counts extra crossbow bolts.
   - A new passive at the end of a branch that does nothing for the build is
     given back, and the points left over are named. The result also says when
     the gain is smaller standing still, moving or from 5 metres away.
   - A passive that lets the worn weapons be held (Giant's Blood) stays.
   - The result is written to a copy and loaded again. It is refused if PoB
     drops a passive or shows less.

## Numbers

On 21 other builds learned, the top 15 candidates hold 57% of the true best five and the top 30 hold 69%; random picks hold about
3%. With 3 builds learned the top 15 hold 40% [S-0246]. So on a new kind of build, look further down the list.

What the search gains, PoB results on 1.0.0c with four cores [S-0246]:

| Build | Start | Time | Full DPS | Effective life |
|---|---|---|---|---|
| Toad Stormweaver, level 100, 123 points (R-0606) | an empty tree | 5.4 min | 29.30M against 28.11M | 30,032 against 29,797 |
| Cyclone Gemling, level 95, 118 points | its own tree | 3.5 min | 5.55M against 4.90M | the same |
| Toad Stormweaver, wide look first | an empty tree | 2.1 min | 28.78M against 28.11M | 34,157 against 29,797 |
| Cyclone Gemling (newer file), wide look first | its own tree | 2.4 min | 5.47M against 4.94M | the same |

The two "wide look first" rows came in with pull request 235 (23 December) and have no raw note: unverified. The toad tree it is compared with came from another thread's own search and
was then improved by the owner. Without the wide look the search ended at 23.8M.

The rebuild of 2026-12-29 against the version before it, the same build, points and time on four cores (measured by the
session that wrote it, no raw note: unverified). Score is % DPS plus the weighted % of effective life:

| Build | Time each | Old score | New score |
|---|---|---|---|
| Two-hander levelling build, level 62, 80 points, from nothing | 1.5 to 2 min | 16.4 | 68.5 |
| Two-hander endgame draft, level 100, 122 points, its own tree | 1.5 min | 6.5 | 8.8 |
| Cyclone Gemling, level 95, 118 points, its own tree | 1.5 min | 4.7 | 8.1 |

Another agent judged unmarked trees of the two versions (2026-12-29) and would have played the old one's in three of four
builds: a higher score hid the faults that the first four pitfalls describe. They are mended since; the table is from before that.
A second round on the mended version went to the new trees in three of four builds, a third one (below) in three of three; on the endgame
draft the judge kept the tree it had, as the gain was all culling. The tool now says how much of a gain is culling.

The whole-tree comparison was then replaced (2026-12-29, later the same night; same session, unverified). It now adds more than
fits and gives back the weakest branches, where it used to cut first. And a percent of the effective life the build has now costs half
a percent of damage, so life is no budget to spend. One minute each on four cores, against the start tree:

| Build | Version before | Now |
|---|---|---|
| Cyclone Gemling, level 95 | +11% damage | +17% damage, the same life (+6% standing still: part is for damage while moving) |
| Two-hander endgame draft, level 100, 40,000 life wanted | nothing better found | +3.4% damage, -0.5% life; +10% damage for 9% life without the goal |
| Toad Stormweaver, level 96 | +13.5% damage, -9% life | +12.8% damage, -1.6% life |
| Two-hander levelling build, level 62, from nothing | +74% damage in 60 s | the same in 20 s |

The same night it was made to learn while it looks (same session, unverified). PoB scores about a hundred trees of each look; where it
disagrees with the sums, the passives those trees share carry the error in the next try. A gem that starts or stops working at an attribute
it needs is counted once for the tree, not for every passive with that attribute. Passives that did nothing the last time are asked about 16
at a time, and the build is opened once and copied to every core. From the start of the search, four cores:

| Build | First tree near the best | Ends, over several seeds |
|---|---|---|
| Cyclone Gemling, level 95 | 8 s, was 14 to 20 s | the same tree each time |
| Toad Stormweaver, level 96 | 8 s | the same tree each time |
| Two-hander, level 62, from nothing | 16 to 21 s | the same tree each time |
| Two-hander, level 33, from nothing | 5 s | the same tree each time; before, half the time one 3.3 points worse |
| Two-hander endgame draft, level 100 | 5 to 20 s | 4.7 to 6.1 points: its best trees lie far apart |
| Spark Chronomancer, level 100 | 7 s | 28.5 to 30.3 points; before, always 28.5 |

**The limit** (as of 2026-12-29). Added up without PoB, an exact solver (HiGHS) proves the best score for three of these builds: Cyclone 11.4, where
the comparison finds 10.8 from an empty tree in 1.5 s; Toad 7.6, which it finds; Spark 24.36, where it finds 24.33. For the other three the solver
proves nothing useful in a minute or more, but searches with eight times the time never beat the tree the tool ended with. In PoB itself no proof is possible: the
sums miss a tree's damage by about 0.6% and its effective life by 1 to 2.5%, and two runs end up to about 2 points apart where the best
trees lie far apart. On such a build, two or three runs with another `--seed` are worth more than one longer run. The time left is PoB's own: 4 to 18 ms a tree.

**Keeping and aiming** (2026-12-29, decision 0056). `--goal "dps * area ^ 0.5"`, `--hold "move >= 2.17"`, `--hold "str >= 460"` and `--keep "passive: ..."` steer `optimise`; attribute
passives are picked anew when a line asks for an attribute. `stages --keep "tree: <stage>"` leaves that stage and the ones before it alone. `tree_sets.py` searches
separate passives for the two weapon sets. One minute a tree on four cores, against the trees agents had made with scripts of their own (measured by the session
that wrote it, no raw note: unverified):

| Build | Told to | Result |
|---|---|---|
| Pathfinder, level 85 | damage and area; speed, Strength and life no lower | goal +27%, all three kept |
| The same, level 90 | the same | goal +49%, speed 0.1% short |
| Two-hander campaign, acts 1 to 4 frozen | damage | acts 5 and 6 +19% and +21%, no passive given back |
| Cyclone, level 100, two weapon sets | damage in one, damage and wide area in the other | 24 passives apart; goals +56% and +188% |

## Interactions

- Use it for any tree change (`governance/how-to-build.md`). `rank` and `optimise` suggest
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
- **Numbers PoB counts in full and the fight doesn't.** Since 2026-12-29 the
  search leaves these passives alone and names them; `--allow "<words>"` takes them:
  damage taken from mana before life (Mind Over Matter, Lucidity: the skills
  spend that mana), Blood Magic (PoB shows only the main skill's life cost),
  "within 2 metres" when the main skill reaches further than 2.5 metres, and
  knockback on a melee skill.
- **A second skill outside Full DPS** used to pay for the first: a boss skill
  lost 18 to 23% while the ticked slam gained. Each one with supports that hits
  at least a quarter as hard now counts half (`--skill "<name>=1"`).
- **A class has its own passives.** 175 of them differ by class or ascendancy
  (56910 is Untouchable on a Duelist, Battle-hardened on others). PoB scores the
  right one; the tools show the class's names since 2026-12-29.
- **Stated goals.** 90% of the effective life may still be under a goal. Give it
  with `--life-goal`, or as a line: `--hold "ehp >= 40000"`.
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
