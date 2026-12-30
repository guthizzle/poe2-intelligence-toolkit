# How to invent and make a build

A build is an **engine**: one event causes an effect, the effect pays out, and the payout starts it again. Everything else
multiplies the engine, spreads it over a pack, or keeps you alive while it runs. A big number without an engine is a skill
with supports. Facts and numbers come from the toolkit; this page is how to think.

## 1. Find an engine

Ask these of every skill, unique, passive and downside. Boring parts count: what matters is what they touch.

- **Who answers this event?** Pair something that happens very often with something that goes off each time. Hits on
  yourself, costs paid, dodge rolls, pickups, and a freeze, pin or stun are events too. `event_pairs.py`
- **Which one stat do two rules read?** Best of all when it gives both a flat and an increased part: then it counts squared.
- **What if the downside is the fuel?** A cost, self-hit or drain can fill charges, Rage, Glory, flasks or recovery. Or cancel
  it: something you are immune to, or a penalty you already paid once, is free. Get the canceller before the drawback.
- **What holds a strong bonus back?** A cooldown, chance, cap or requirement. Look for the piece that removes it: a chance
  pushed past 100%, a full stack converted into something without a limit, a requirement lowered to one enemy.
- **Which state can be always on?** One item that makes a condition permanent, then every line that names the condition.
- **Can I skip to the good part, or copy it?** Only the last strike of a combo; copies that each carry the whole engine.
- **Where does the base damage live?** If on the gem, a shield, Life or a stored hit, the weapon slot is free for levels and utility.

Then the ascendancy: name the scarce thing it supplies (fuel, a slot, a state, immunity to your own drawback). Compare it with
the next best. "More damage" is a weak reason.

## 2. Prove the engine before any number

Write it as a chain. Give every link the exact game text and its id. A link without text is a guess: say so.

- Read the main skill to its last line: a limit, a cooldown, a button that turns into another skill while it runs.
- Read each support's first line against its skill: "you use yourself", minions, triggered, channelled, teleports, Payoff.
- The skill that applies a debuff often can't collect it, and a trigger rarely feeds itself. So split **maker** and
  **spender**, and put supports that forbid one half on the other.
- For everything spent, write income and cost a second.
- Run it in three rooms: a pack; an empty corridor; **minute two of a lone boss that you can't kill quickly**. Fuel from kills
  is gone in the last two. Name what feeds it there.
- Take out each piece. Those that stop the engine are the price of entry; the rest are upgrades.
- Then one rough line against the bars (`builds.py bar`): base hit x rate x copies x the multipliers you can name, and how far
  from you a pack dies. Far short of either? Change the payout now; supports won't close the gap.

## 3. Scale what the engine counts

List the separate multipliers: base, gem level, increased, more, crit, rate, copies, gained as extra, enemy takes more,
resistance. The next point goes to the smallest one that truly applies, not to the biggest.

| Damage comes as | Buy | Leave |
|---|---|---|
| Flat amount per hit, or a trigger per hit | hits, copies, levels | weapon damage |
| A stack at its limit, or only the strongest one counts | size of one hit | rate |
| A stack without a limit | rate and duration | |
| Hits at a fixed interval | size, area, duration | attack speed |
| Damage over time | its own type, levels, what the enemy takes | "gain as extra", penetration |
| One hit stored, then carried by another skill | all damage in the stored hit | damage on the carrier |

- Judge the passive tree by **value per point**, travel included. Whole clusters often win, but not by rule: when something raises
  small passives (Titan), a few small ones can beat any notable. Compare both.
- Funnel into one damage type. Then lower the enemy's resistance **or** ignore or invert it: paying for both wastes one. Move leech before you convert.
- Crit is bought whole or not at all. With a low base chance, skip it. It can also be just a switch for "on crit" effects.
- Levels raise cost. Skills that only carry an effect stay low, unless the level decides whether that effect works.

## 4. Clear, boss, buttons

- Clear must reach past the screen while you move. Say what kills the pack: area, chain, spread, explosions, copies.
- What clears by itself often eats the stack a boss burst needs. Choose drip or burst, or change one support or skill for bosses.
- Remove buttons by giving the job away: to a mirage, totem, minion, aura or trigger first, to an item last. Sum the Spirit first.
- The second weapon set is a tool slot for long debuffs, charges or one cast, with its own passives. It counts only where the
  game swaps by itself: never the swap key, never one skill with two set-ups. Check that the effect outlives the swap.

## 5. Stay alive

- Pick layers that don't fail together. "Not hit recently" layers all end on the first hit: add one that works **while** you are hit.
- Enemies that can't act are the first defence of the fast builds. It ends just below the damage that freezes or kills,
  on immune bosses and against damage over time. So reach that damage before you buy speed.
- Prefer a slot that pays twice: a defence that is also the damage base, or one layer turned into another.
- Say how each ailment and big chaos hit is met, and where Life, Energy Shield and mana come back from without a flask press.

## 6. Order

- Cheap version: **same engine, worse parts**. If it needs another skill, it is another build: level with that one, and
  name the item, gem or level that ends it.
- First money: the piece the engine dies without. Then the threshold that makes it reliable; overbuy that, and trade it for
  damage later. Last: breadth (slots, pickup range, conditions, a freed ascendancy point), and take out the scaffolding.
- Swap the whole engine at once, from a list of what must be owned.

## 7. What kills most builds

Mana after the + level item. Spirit or attributes that don't add up, or only on one weapon set. A skill on the wrong set. A
weak second ignite over the big one. A debuff counted at full strength on a unique. A conditional line counted as always on.
An engine from before 1.0: a guide's version tag proves nothing. PoB's blind spots (`ledger.py corrections`), in both directions.

## What you hand over

**An idea**, in eight lines, before any PoB work: engine as a chain with ids; what is scaled and why; clear; boss at minute
two; staying alive; mapping buttons; pieces it dies without, and their price; weakest link and what would prove it. Novel
means a crossing of systems nobody runs, not a twist on a ladder build. Give the one you would play, not a list of maybes.

**A build**: the same eight lines, now with numbers from the tools against the owner's bars (`builds.py bar`), and what beat
the runner-up. Every gem and passive has a job: judge it by that job, not by single-target DPS. Add before you replace; name what
takes over a removed job.

**A change**: what goes and what comes, each with its text; the points or sockets it costs; what it does to maps and to bosses.

**"This skill is weak"** is a verdict only after its own tree, jewels, ascendancy and gear, never after one swap on another build.

Stuck on one concept, with this page and the tools tried? `python tools/deep_dive.py list`: a last resort that you must announce.
