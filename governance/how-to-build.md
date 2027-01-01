<!-- Split by step: tools/job_guide.py prints each part from the tool that an agent runs at that step. What a check can see isn't here. -->
<!-- step: idea -->
# How to invent and make a build

A build is an **engine**: one event causes an effect, the effect pays out, and the payout starts it again. Everything else
multiplies it, spreads it over a pack, or keeps you alive. Facts and numbers come from the toolkit; this page is how to think.

## 1. Find an engine

**Start from `engine.py "<skill>"`**: what one use makes, what pays per one, which one stat to push, by class. A piece tried alone on
a draft looks weak, as the stat is small there. Then `engine_pieces.py <draft>` measures each on a build made for it; `decide` then wants
in or out of every piece. Turn no close engine down before both had a quick search. It reads words, so ask yourself:

- **Who answers this event?** Hits on yourself, costs, dodge rolls, pickups, stuns are events too. `event_pairs.py`
- **What if the downside is the fuel?** A cost, self-hit or drain can fill charges, Rage, Glory, flasks or recovery. Or cancel
  it: something you are immune to, or a penalty you already paid once, is free.
- **What holds a strong bonus back?** A cooldown, chance, cap or requirement: find the piece that removes it, such as a chance pushed past 100%.
- **Which state can be always on?** One item that makes a condition permanent, then every line that names the condition.
- **Can I skip to the good part, or copy it?** A combo's last strike; copies that carry the engine.
- **Where does the base damage live?** If not on the weapon, that slot is free for levels and utility.

Then the ascendancy: name the scarce thing it supplies (fuel, a slot, a state, an immunity), against the next best. **A choice of class or build
goes to the owner only from `fair_compare.py`**: a tuned build beside a draft shows who was tuned.

## 2. Prove the engine, then its damage line

Write it as a chain, each link with its exact game text and id. No text? Say it's a guess.

- Read the main skill to its last line: a limit, a cooldown, a button that turns into another skill.
- Read each support's first line against its skill: "you use yourself", minions, triggered, channelled, teleports, Payoff. Hold
  every "cannot", "no" and "only" line against every other piece, the ascendancy first.
- The skill that applies a debuff often can't collect it, and a trigger rarely feeds itself. So split **maker** and
  **spender**, and put supports that forbid one half on the other.
- **Nothing is always on until you show it.** For each state, charge, stack, buff and condition you count, on the boss or on you:
  what starts it, how long it holds, what delays the next one, what ends it. Count only its share of the fight. In reverse:
  what does the boss get into anyway, what does your skill leave behind, and which skill or unique spends it?
  Do this before any search: `ailments.py`, `charge_budget.py`, `uptimes.py`.
- A loop with a start or a gap: search the game text for everything that starts, renews or shortens it, before you price gear.
- For everything spent, write income and cost a second, in three rooms: a pack; an empty corridor; **minute two of a lone boss**.
  Fuel from kills is gone in the last two. Name what feeds it there.
- Take out each piece. Those that stop the engine are its price. List their slots: life, resistances and rarity must fit
  in the rest.

**Three gates come before damage**:
- Clear while you move, `pack_clear.py`: well under 40% of a screen a use, or over 4 s a screen? Name another skill
  for maps (`quick_build.py beside`), or change engine.
- Travel, `map_speed.py`: gear, not the skill, so no skill fails on its draft's speed. Wear what reaches the bar
  (mechanics/map-speed) from the start and count the damage with it on.
- An untested rule: count the honest line with the answer **no**. Under the bar? Find another engine.

Then two damage lines against the bars (`builds.py bar`): base hit x rate x copies x the multipliers you can name.
**Ceiling:** everything always on, best gear. **Honest:** a fight's average at the budget, true shares, mana lasting and the
life bar paid for. Honest is often half the ceiling. Ceiling under twice the bar? Change the payout
now; supports won't close it. A search told only of damage throws
clear and travel out: `--hold` and `--keep` what gives them.

## 3. The idea, before any PoB work
In nine lines: both damage lines, with each share you counted; engine as a chain with ids; what is
scaled and why; clear; boss at minute two; staying alive; mapping buttons; pieces it dies without, their slots and price;
weakest link and what would prove it.
Give one, or say that you found none. A fresh agent judges it before the other stages: `last_read.py pack concept`.

Asked for ideas? Pitch, then wait. "Make me a ..." is the yes: build it, all stages. Under the bar? Say so with the number,
and build its best version.

Answer every past verdict that `start` printed, one by one. A template of its type is in `ledgers/archetypes/`.
Stuck on one concept, with this page and the tools tried? `python tools/deep_dive.py list`: a last resort, to be announced.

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

**A build**: the nine lines of its idea (damage, engine, scaling, clear, boss, staying alive, buttons, price, weakest link) with the tools' numbers against the bars, how to play it, and what beat the runner-up. Every gem
and passive has a job: judge it by that job, not by single-target DPS. Name what takes over a removed job.

**A change**: what goes and what comes, each with its text; its points or sockets; what it does to maps and bosses.

<!-- step: stop -->
**A stop is a verdict too, and so is a rejected piece.** Judge either only on a complete build: campaign rewards in, every slot
and socket filled, gear and tree searched again **for that piece**, on the honest line (`--average`). "No Spirit, slot or money for
it" is a sum to show. Before a stop also try the nearest other skill with its own tree and gear, and let a
fresh reader try to beat your best version. Then say what limits it
(`task.py stop`).
