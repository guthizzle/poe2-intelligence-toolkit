# Craft jobs: what to make, how, and what to do after a miss

A craft is worked out from the tables each time: the game's rules, modifier weights, saved listings, own sales, material prices. No list of
crafts and no note is a source (decision 0047).

## Workflow

1. `python tools/craft.py best --bank <divines>`: routes that passed their readers (step 4) and that this money carries through bad luck, most profit a craft first, with how long each is.
   Older than 3 days: find them again. Agents: `get_crafts`.
2. **What to craft?** `python tools/craft.py sweep --bank <divines>` (hours, in the background): every base with 12 saved listings, on equal terms. One base: `find "<base>" --bank <divines>`. Missing listings: one booked search (`price.md`). Starts over a day old are mostly gone: book the searches of `craft_starts.py` first, rare ones and `--magic`.
   A craft is short, medium or long (table `craft_length`, by what it starts from and how much it uses): show that beside its profit, never a profit an hour or minutes. About 10 divines is fine at the lower end of medium, a long one should bring clearly more. Dearest first, and none is left out for a small profit.
   **You know the finished item?** `find "<base>" --want "<line it must have>" --any "<line>" --any "<line>" --least 2`. Each number is the least that will do. On an amulet +4 is
   `--want "+3 to Level of all Spell Skills" --want "+20% to Maximum Quality"`. Your own start: `--start "<line>; <line> (locked)" --start-cost <div>`.
   **To keep it** (own gear)? Add `--own`: the cost until one is finished, failures sold, or not: `--misses-worthless`. Name all six lines, one of them a bone's: the search stops at what is named
   (owner, 2026-12-30: no crafts that stop half way). `craft.py lines "<base>"` shows them all. Equally good ones go in `--any`. `--short "<why>"` where less is better, and say so.
   **A total?** `--total "400 Energy Shield"`. **A jewel, or too few listings?** `find "Emerald" --want ... --sells 8`, and say where that price comes from.
   **One step from done?** `craft.py finish "<base>" --fresh 24`: every rare on sale with a place free, and what one bone or exalt makes of each, sold at once. No base: all of them. A craft that many
   starts fit can be made again and again, one that a single listing fits can't.
   **Fracture it or not?** `python tools/craft.py fracture <copied item> [--want ...]`.
3. `python tools/craft.py show <craft id>`: what to buy, each step, and what every number rests on.
   **Corrupt it or not?** `python tools/craft.py vaal <copied item> [--sacrifice]`.
   **Price links** for the reply: `python tools/craft.py links <craft id>`.
4. **Have it read before anyone is offered it** (decision 0063). `find` prints NOT OFFERED with the faults it sees. For one without:
   - **First the market:** can its start be bought today, and what do finished ones that strong ask? Drop it here if either fails.
   - `python tools/craft_follow.py <id>` does what the page says to real items and tries every line a reveal can show. Mend what it finds before anybody reads.
   - A weapon that sells by its damage is worked out by `craft_weapon.py` from the item in hand, and its figures are for the middle start on sale that pays: quote those (`craft_weapon.py <id>`), not the finder's. It doesn't weigh Omen of Whittling (about 3% of a craft) and takes all lines of a lord's omen for that lord's, which is likely, not certain.
   - Two agents on the craft and two on its page (`craft_page.py --preview <id> --out <file>`), who see neither your reasons nor each other's findings. `craft.py review <id> --part craft|page` prints
     what to ask: whether it is worth making and does its job first, slips last. Save each answer with `--reviewer <name> --verdict pass|fail --why "..."`.
   - Put their findings beside all earlier ones yourself. **Two faults of one kind, in one review or over several, are the design:** change that before anybody reads again, and add the check that
     finds every case. A fixed craft is a new run and is read again.
   **Last, the reply itself** (decision 0064): `python tools/last_read.py pack craft "<what it makes>" --asked "<their words>" --message <reply>`, to one fresh agent.
5. At every real result: `python tools/craft.py next <copied item>`: go on, change course or sell.
6. `python tools/craft.py tried <craft id> --spent .. --ended .. [--brought ..]` after each item, misses too. `record` compares. `crafts.py show`: those the screen reader followed by itself.

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/craft.py` | All of the above | Look whether a half-finished start is still on sale. The odds of lines that only a rune opens (+2 projectile on gloves) are assumed: `craft_opener_weight` says from what. Catalyst quality counts only where it lifts +3 levels to +4. Tablets: use `by-hand`. Runs closer than their error are equal. How fast it sells comes only from own sales; without them it counts one a day. `withdraw <id> --why` hides a wrong craft |
| `python tools/money_route.py plan`, then `show`, `page`, `drop` | What to craft at which amount of money, from nothing to a mirror | It only knows saved crafts: run `find` first. Its hours, and what farming brings, are judgements |
| `python tools/craft.py by-hand "<base>" ...` | Saving a craft the finder can't work out yet | A wrong order gets through. You vouch for chances and prices: say where they come from in `--says`, and report the gap |
| `python tools/craft_rules.py "<base>" --ilvl 80 --use "<material>" --want "<mod>"` | Whether something can be made. `--clears`: what clears a missed reveal; `--lords`: what a lord omen offers | No odds or order |
| `python tools/mods.py "<base>" [text]` | What a base can roll: tiers, levels, chance per roll | Weights are community estimates; it says where they are missing |
| `python tools/reveals.py odds`, `rolls.py counts <kind>` | Own counts of reveals and rolls | Few: give the range |
| `python tools/top_gear.py items <slot or base> [--who <creator>] [--line "<words>"]` (agents: `get_top_player_gear`) | The exact items creators and top ladder characters wear, with rolls and date | Wearers aren't buyers. For how common a line is, use `lines`. |
| `python tools/top_gear.py lines "<base>"` | How many level 95+ characters have each line on a slot or popular base; `lines Jewel` counts jewels on the characters read | No rolls |
| `python tools/exchange_feed.py now "<item>"` | What currency really sold for | Never rares or uniques |
| `python tools/asking_prices.py --craft <id>` | What listings like the craft's finished items ask now | Asks, not sales |
| `python tools/craft_sim.py show` | How many bases, odds and material prices the finder has | It reads the database, so nothing has to be built after a change |

The rules are rows in `schema/craft.sql`: change one with its library page, then `python tools/craft_sim.py rules`.

## Save what you learned

`find` and `tried` save by themselves and refresh the app. Never write down what pays: the next run works it out anew.

## Rules for the answer

- The odds and profit you give are the ones `craft.py` or `money_route.py` prints: finish with `--run "craft.py show <craft id>"`.
  Finishing fails for sums of your own, a craft with a fault the finder saw, and one that too few readers passed. For a practice craft give the reason: `--accept`.
- The archived craft files stay closed: they are wrong in places.
- Say what each number rests on, as `show` prints it. Without own sales a craft is "unproven": say what is unproven, make one or two first,
  and never put it lower or leave it out for that (decision 0069).
- Give the average, the middle try, how often it loses, what it spends and what 1 in 10 spends. Never the average alone.
- Crafts for the same buyers share them: one craft per kind of item (`craft.py best --kinds`), with how many characters wear it (owner). A batch goes step by step together: `craft.py batch <id>:3 ...`
- The finished item must pass `tools/affix_check.py`: `by-hand` runs it and refuses what fails.
