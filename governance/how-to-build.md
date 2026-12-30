# How to invent and make a build

A build is an **engine**: one event causes an effect, the effect pays out, and the payout starts it again. Everything else
multiplies it, spreads it over a pack, or keeps you alive. Facts and numbers come from the toolkit; this page is how to think.

## 1. Find an engine

Ask these of every skill, unique, passive and downside.

- **Who answers this event?** Pair something that happens very often with something that goes off each time. Hits on
  yourself, costs, dodge rolls, pickups, a freeze, pin or stun are events too. `event_pairs.py`
- **Which one stat do two rules read?** Best of all when it gives both a flat and an increased part: then it counts squared.
- **What if the downside is the fuel?** A cost, self-hit or drain can fill charges, Rage, Glory, flasks or recovery. Or cancel
  it: something you are immune to, or a penalty you already paid once, is free.
- **What holds a strong bonus back?** A cooldown, chance, cap or requirement. Look for the piece that removes it: a chance
  pushed past 100%, a full stack converted into something without a limit, a requirement lowered to one enemy.
- **Which state can be always on?** One item that makes a condition permanent, then every line that names the condition.
- **Can I skip to the good part, or copy it?** Only the last strike of a combo; copies that each carry the whole engine.
- **Where does the base damage live?** If not on the weapon, that slot is free for levels and utility.

Then the ascendancy: name the scarce thing it supplies (fuel, a slot, a state, an immunity), against the next best.

## 2. Prove the engine, then its damage line

Write it as a chain, each link with its exact game text and id. A link without text is a guess: say so.

- Read the main skill to its last line: a limit, a cooldown, a button that turns into another skill while it runs.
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
- Take out each piece. Those that stop the engine are the price of entry. List the slots they take: life, resistances and
  rarity must fit in the rest.

Then two damage lines against the bars (`builds.py bar`): base hit x rate x copies x the multipliers you can name.
**Ceiling:** everything always on, best gear. **Honest:** a fight's average at the budget, true shares, mana lasting and the
life bar paid for. Honest is often half the ceiling or lower. Ceiling under twice the bar? Change the payout
now; supports won't close the gap. Beside them, before the search: travel speed and how far away a pack dies. A search
told only of damage throws both out: `--hold` and `--keep` what gives them.

## 3. Scale what the engine counts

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

- Judge the passive tree by **value per point**, travel included.
- Funnel into one damage type. Then lower the enemy's resistance **or** ignore or invert it: paying for both wastes one.
  Move leech before you convert.
- Crit is bought whole or not at all, unless it is just a switch for "on crit" effects.
- Levels raise cost. Skills that only carry an effect stay low, unless the level decides whether that effect works.

## 4. Clear, boss, buttons

- Clear the screen while you move: area, chain, spread, explosions, copies.
- What clears by itself often eats the stack a boss burst needs: change one support or skill for bosses.
- Remove buttons by giving the job away: to a mirage, totem, minion, aura or trigger first, to an item last. Sum the Spirit first.
- The second weapon set is a tool slot for long debuffs, charges or one cast, with its own passives. It counts only where the
  game swaps by itself: never the swap key, never one skill with two set-ups. Check that the effect outlives the swap.

## 5. Stay alive

- Pick layers that don't fail together. "Not hit recently" ends on the first hit: add one that works **while** you are hit.
- Killing or freezing first is a defence too, but not on immune bosses or against damage over time.
- Prefer a slot that pays twice: a defence that is also the damage base, or one layer turned into another.
- Say what meets each ailment and big chaos hit, and what brings back Life, Energy Shield and mana without a flask press.

## 6. Order

- Cheap version: **same engine, worse parts**. If it needs another skill, it is another build: level with that one, and
  name the item, gem or level that ends it.
- First money: the piece the engine dies without. Then the threshold that makes it reliable. Last: breadth, and take out the
  scaffolding.

## 7. What kills most builds

Mana after the + level item. Spirit or attributes that don't add up, or only on one weapon set. A skill on the wrong set. A
weak second ignite over the big one. An engine from before 1.0: a guide's version tag proves nothing. PoB's blind spots
(`ledger.py corrections`), in both directions.

**A stop is a verdict too, and so is a rejected piece.** Judge either only on a complete build: campaign rewards in, every slot
and socket filled, gear and tree searched again **for that piece**, on the honest line (`--average`). "No Spirit, slot or money for
it" is a sum to show. Before a stop also try the nearest other skill with its own tree and gear, and let a
fresh reader try to beat your best version. Then say what limits it:
`task.py stop "<why>" --best <file> --read-by <who>`.

## What you hand over

**An idea**, in nine lines, before any PoB work: both damage lines, with each share you counted; engine as a chain with ids; what is
scaled and why; clear; boss at minute two; staying alive; mapping buttons; pieces it dies without, their slots and price;
weakest link and what would prove it. Novel means a crossing of systems nobody runs.
Give the one you would play, or say that you found none.

**A build**: the same nine lines with the tools' numbers against the bars, how to play it, and what beat the runner-up. Every gem
and passive has a job: judge it by that job, not by single-target DPS. Name what takes over a removed job.

**A change**: what goes and what comes, each with its text; the points or sockets it costs; what it does to maps and to bosses.

Stuck on one concept, with this page and the tools tried? `python tools/deep_dive.py list`: a last resort that you must announce.
