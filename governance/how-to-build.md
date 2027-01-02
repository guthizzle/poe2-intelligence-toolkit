<!-- Split by step: tools/job_guide.py prints each part from the tool that an agent runs at that step. What a check can see isn't here. -->
<!-- step: idea -->
# How to invent and make a build

An idea is ten answers that hold. Find them **while you think it up**, each with its **source**: the game's own line and id, a library
page, a developer or forum statement, something seen in game. A choice, such as the skill, needs none; Path of Building supports only a size.
**No source? The answer is "unknown": look it up now, or change the idea.** Never carry it on as a risk. When one changes, go through the others again.

## The ten questions

1. **What makes it OP?** No good answer: stop, the rest isn't worth the time. Everybody lives under limits: cooldowns, costs, slow recovery, hits
   bigger than your pool, trigger gaps, maximums, conditions, one job per stat. A build turns absurd when one stops applying **and the same
   source scales something else**. `limits.py` shows what breaks each, `limits.py --skills` whom it frees. Say what one press then does and
   why that is absurd in any game. Then where it runs: **In a pack: / On the way: / On a boss:**, and which skill feeds it there. The
   skill that clears has to feed it.
2. **What skill?** Read it to its last line: limit, cooldown, what it turns into, what it leaves behind, how many hits of one use reach
   one enemy (`fights.py rows`), what was measured of it (`ledger.py tricks "<skill>"`). Then `engine.py "<skill>"`: what a use makes, what pays per one, the stat to push, by class.
3. **What interaction, if any?** None is a fine answer. Else a chain: each link's exact text and id. Who answers this event
   (`event_pairs.py`; self-hits, costs, rolls, pickups and stuns are events too)? What if the downside is the fuel? Can a copy or a last strike
   skip to the good part? Hold every "cannot", "no", "only", "you use yourself" against every other piece, the ascendancy first. What
   applies a state often can't collect it: split **maker** and **spender**.
4. **What resource?** All it spends: income and cost a second in a pack, an empty corridor and **minute two of a lone boss**, where kills
   feed nothing. Name what feeds it there, and whether the same pool takes the hits.
5. **How does it do damage?** Measure it (`skill_test.py "<skill>"`): every number multiplied by hand was wrong. Where the base damage lives, the one stat to push, each multiplier's share of the fight: what starts it, how
   long it holds, what ends it. **Nothing is always on until you show it** (`ailments.py`, `charge_budget.py`, `uptimes.py`).
6. **How does it clear?** What carries a kill to the next pack while you move. At least 40% of a screen a use, a screen in 4 s
   (`pack_clear.py`). Or another skill for maps (`quick_build.py beside`).
7. **How does it move fast?** The pieces that reach the bar (mechanics/map-speed, `map_speed.py`), worn from the start: they take slots
   and damage. Does the skill slow you while you use it?
8. **How does it survive?** What takes the hit, the biggest one from half empty, what brings it back with no kill and no flask, what answers
   freeze and stun. It may not be what you attack with, unless it comes back faster than both take it.
9. **What do you press?** **Ten seconds of a boss** at minute two and **ten seconds of a pack**, press by press: when it lands, what hits
   you, what runs low. It tests the answers before it: a gap there is a gap in the idea.
10. **What does it need, and can you get it?** Take out each piece: those that stop it are its needs. Does this class get them
   (`obtainable.py`; `affix_check.py` for each line you count on), do they cancel each other, what does each really cost (`prices.py`), and do life, resistances and rarity fit in the slots
   left? The ascendancy supplies the scarce thing (fuel, a slot, a state, an immunity), against the next best. **A choice of class or build
   goes to the owner only from `fair_compare.py`.**

## Then how much

**First a draft that reaches travel speed and pays for its attack with gear on sale at the price** (`set_price.py --not-owned`), then damage.
An answer that doesn't hold ends an idea; damage only under 4M after a whole quick search with the engine in. `engine_pieces.py <draft>` measures
each piece on a build made for it; `decide` wants all in or out. Two close? Search both. Two damage lines against `builds.py bar`: **ceiling**, everything always on, best
gear; **honest**, a fight's average at the budget, every unproven rule answered **no**. Ceiling under twice the bar? Change the payout now.

Hand in the ten answers with their sources and both damage lines. Or say there is none. `idea_score.py check <idea>` names what lacks an answer, source or measurement; then a fresh agent judges it: `last_read.py pack concept`.
Asked for ideas? Pitch whole builds, then wait. "Make me a ..." is the yes: all stages. Under the bar? Say so with the number, build its best.

Answer each past verdict `start` printed. A template of its type is in `ledgers/archetypes/`.
Still stuck? `python tools/deep_dive.py list`: a last resort, to be announced.

<!-- step: make -->
## Scale what the engine counts

List the separate multipliers: base, gem level, increased, more, crit, rate, copies, gained as extra, enemy takes more,
resistance. The next point goes to the smallest one that truly applies.

| Damage comes as | Buy | Leave |
|---|---|---|
| Flat amount per hit, or a trigger per hit | hits, copies, levels | weapon damage |
| A stack at its limit, or only the strongest one counts | size of one hit | rate |
| A stack without a limit | rate and duration | |
| Hits at a fixed interval | size, area, duration | attack speed |
| Damage over time | its own type, levels, what the enemy takes | "gain as extra", penetration |
| One hit stored, then carried by another skill | all damage in the stored hit | damage on the carrier |

- Judge passives by **value per point**, travel included.
- Funnel into one damage type. Lower the enemy's resistance **or** ignore or invert it: paying for both wastes one.
  Move leech before you convert.
- Crit is bought whole or not at all, unless it is just a switch for "on crit" effects.
- Levels raise cost. Skills that only carry an effect stay low, unless its strength needs the level.

## Clear, boss, buttons

- What clears by itself often eats the stack a boss burst needs: change one support or skill for bosses.
- Remove buttons by giving the job away: to a mirage, totem, minion, aura or trigger first, to an item last. Sum the Spirit first.
- The second weapon set is a tool slot for long debuffs, charges or one cast, with its own passives. It counts only where the
  game swaps by itself: never the swap key, never one skill with two set-ups. Check that the effect outlives the swap.

## Stay alive

- Compare whole layers first (Life, Energy Shield, evasion, armour, pairs), then pick ones that don't fail together. "Not hit recently" ends on the first hit: add one that works **while** you are hit.
- Say what meets each ailment and big chaos hit, and what brings back Life, Energy Shield and mana without a flask press.

## Order

- Cheap version: **same engine, worse parts**. If it needs another skill, it is another build: level with that one, and
  name the item, gem or level that ends it.
- First money: the piece the engine dies without. Then the threshold that makes it reliable. Last: breadth.
- **Stages**: `build_stages.py` lists them, `make_build.py` makes them all from one plan. Judge gems, gear and points at a stage's last level. Trees only
  add, with at most one full respec, and take a mechanic once the build can use it.

<!-- step: finish -->
**Files have one place each.** Ask `build_place.py where "<build>"` before you save or copy one, here or to the player's computer. One
dev file a build: levels, budgets and versions are loadouts in it, never files beside it. A newer copy replaces the older one, no backups. The player's own files are never moved, renamed or changed.
Their `- Live` file is the character itself: ours stands beside it under its name, and a new one goes to `build_place.py live` first.

## What kills most builds

Mana after the + level item. Spirit or attributes that don't add up, or only on one weapon set. A skill on the wrong set. A
weak second ignite over the big one. An engine from before 1.0: a guide's version tag proves nothing. PoB's blind spots
(`ledger.py corrections`), in both directions.

## What you hand over

**A build**: the ten answers of its idea, its buttons, price and weakest link, with the tools' numbers against the bars, how to play it, and what beat the runner-up. Every gem
and passive has a job: judge it by that job, not by single-target DPS. Name what takes over a removed job.

**A change**: what goes and what comes, each with its text; its points or sockets; what it does to maps and bosses.

<!-- step: stop -->
**A stop is a verdict too, and so is a rejected piece.** Judge either only on a complete build: campaign rewards in, every slot
and socket filled, gear and tree searched again **for that piece**, on the honest line (`--average`). "No Spirit, slot or money for
it" is a sum to show. Before a stop also try the nearest other skill with its own tree and gear, and let a
fresh reader try to beat your best version. Then say what limits it
(`task.py stop`).
