# Craft jobs: what to make, how, and what to do after a miss

A craft is worked out from the tables each time: the game's rules, modifier weights, saved listings, own sales, material prices. No list of
crafts and no note is a source (decision 0047). Old recipes may explain a method; they never say what pays.

## Workflow

1. `python tools/craft.py best --bank <divines>`: saved routes this money carries through bad luck, best profit a day first. It counts the lower
   of what the plan promised and what its test made, and for a base without own sales what stays when the items sell for a third less.
   A "guess" (priced beyond anything listed) comes last. The bank is what the
   account has now. Older than 3 days: find them again. `get_crafts` in
   `tools/ask.py` gives agents the same rows.
2. `python tools/craft.py find "<base>" --bank <divines>` for each base worth a look (about 100 seconds). It needs 12 saved listings of the base:
   if they are missing, one booked search is the way (`price.md`). Bases to try: what top players wear (`python tools/top_gear.py items Gloves`, under a
   second, with rolls and wearers), `wearers.py`, and what sells. No need to look players up on poe.ninja or YouTube: do that only when the date it
   prints is too old for the job, and log it.
   **You know the finished item** (what the best players wear, a dear listing)? Name it: `find "<base>" --want "<line it must have>" --any "<line>" --any
   "<line>" --least 2`. Each number is the least that will do. It then follows long loops (a reveal cleared and repeated fifty times) that a plain search
   gives up on. Name only what a buyer pays for: every line more makes it rarer. A miss counts for what the second cheapest listing like it asks.
   For +4 on a weapon or staff want the line itself (`--want "+4 to Level of all Melee Skills"`). On an amulet +4 is `--want "+3 to Level of all Spell Skills"
   --want "+20% to Maximum Quality"`: the catalysts lift it, and the price counts them. A start you have in mind instead of what is listed: `--start "<line>;
   <line> (locked)" --start-cost <div>`.
   **Fracture it or not?** `python tools/craft.py fracture <copied item> [--want ...]` (3 to 4 minutes): which ways to lock a line work on it, the odds of each line, what it is
   worth with each one locked, and whether that beats leaving it.
3. `python tools/craft.py show <craft id>`: what to buy, each point the item can be at, what to do there, and what every number rests on.
4. At every real result: `python tools/craft.py next <copied item>`. It says go on, change course or sell, from the item as it really is.
5. `python tools/craft.py tried <craft id> --spent .. --ended .. [--brought ..]` after each item, misses too. `record` compares.

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/craft.py` | All of the above | A half-finished start is one saved listing's kind: look whether it is still on sale. The odds of lines that only a rune opens (+2 projectile on gloves) are assumed: `craft_opener_weight` says from what. Catalyst quality counts only where it lifts +3 levels to +4. A run varies: two that differ by less than their error are equal. How fast it sells comes only from own sales; without enough it says so and counts one a day. `withdraw <id> --why` hides a saved craft that rests on something wrong |
| `python tools/money_route.py plan`, then `show`, `page` | What to craft at which amount of money, from nothing to a mirror | It only knows saved crafts: run `find` first. Hours for the campaign and for one item, and what farming brings an hour, are judgements. A rising mirror is one of its lines, not the headline |
| `python tools/craft.py by-hand "<base>" ...` | Saving a craft the finder can't work out yet | It refuses materials that don't work on the base or two crafted lines, not a wrong order. You vouch for the chances and the sale prices. Say where they come from in `--says`, and report the gap |
| `python tools/craft_rules.py "<base>" --ilvl 80 --use "<material>" --want "<mod>"` | Whether something can be made. `--clears`: what clears a missed reveal; `--lords`: what a lord omen offers | No odds or order |
| `python tools/mods.py "<base>" [text]` | What a base can roll: tiers, levels, chance per roll | Weights are community estimates; it says where they are missing |
| `python tools/reveals.py odds`, `rolls.py counts <kind>` | Own counts of reveals and rolls | Few: give the range |
| `python tools/top_gear.py items <slot or base> [--who <creator>] [--line "<words>"]` (agents: `get_top_player_gear`) | The exact items creators and top ladder characters wear, with rolls, wearer and date | Wearers aren't buyers. `--value` takes a minute more. About 70 characters: for how common a line is, use `lines` |
| `python tools/top_gear.py lines "<base>"` | How many level 95+ characters have each line on a slot or popular base | No rolls |
| `python tools/exchange_feed.py now "<item>"` | What currency really sold for | Never rares or uniques |
| `python tools/asking_prices.py --craft <id>` | What listings like the craft's finished items ask now | Asks, not sales; says how old the newest one is |
| `python tools/craft_sim.py build` | New weights, prices or patch data for the finder | Run it after each of those changes |

The rules behind them are rows in `schema/craft.sql`: change a row there with its library page, then `python tools/craft_sim.py rules`.

## Save what you learned

`find` and `tried` save by themselves and refresh the app (`python tools/craft_page.py`); that is all a craft job has to keep. How a material works, when the tables were wrong, is a changed row with its
page. Never write down what pays: the next run works it out from that day's prices.

## Rules for the answer

- The odds and profit you give are the ones `craft.py` or `money_route.py` prints: finish with `--run "craft.py show <craft id>"`. A rules check only shows
  that a craft can be made. With sums of your own the receipt says NUMBERS UNCHECKED, and so do you (owner, 2026-12-29).
- The archived craft files (`archive/crafting-...` in the private folder) stay closed in a craft job: they are wrong in places.
- Say what each number rests on, as `show` prints it. Without own sales of the base a craft is "unproven", never "a gamble" (owner, 2026-12-29).
- Missing data doesn't stop a craft (owner, 2026-12-29): take the safe assumption the tables give, call it assumed, and prefer what players wear.
- Every route shown has its ways out: what a miss is worth, and what it can become (owner, 2026-12-26). A route without them isn't finished.
- Give the average, the middle try, how often it loses, what it spends and what 1 in 10 spends. Never the average alone.
- Several crafts for the same buyers share them: spread over slots and methods (owner, 2026-12-26). One batch goes step by step together.
- Prices are whole numbers of one currency, priced to sell within 4 to 8 hours (owner). Name an item by the name written on it and what it is.
- Boots need movement speed. No Astrid's Creativity in a big weapon (owner, 2026-12-27).
- Bought items cost gold (`crafting/gold-costs`): the finder counts it, so say it when a craft needs many.
- The finished item must pass `tools/affix_check.py`.
