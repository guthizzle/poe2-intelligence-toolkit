# Craft jobs: what to make, how, and what to do after a miss

A craft is worked out from the tables each time: the game's rules, modifier weights, saved listings, own sales, material prices. No list of
crafts and no note is a source (decision 0047). Old recipes may explain a method; they never say what pays.

## Workflow

1. `python tools/craft.py best --bank <divines>`: saved routes this money carries through bad luck, best profit a day first. It counts the lower
   of what the plan promised and what its test made, and for a base without own sales what stays when the items sell for a third less.
   A "guess" (priced beyond anything listed) comes last. Older than 3 days: find them again. Agents: `get_crafts`.
2. `python tools/craft.py find "<base>" --bank <divines>` for each base worth a look (2 minutes). It needs 12 saved listings of the base:
   if they are missing, one booked search is the way (`price.md`). Bases to try: what top players wear (`python tools/top_gear.py items Gloves`, a
   second, with rolls and wearers), `wearers.py`, and what sells. Look players up on the web only when the date it
   prints is too old for the job, and log it.
   **You know the finished item** (what the best players wear, a dear listing)? Name it: `find "<base>" --want "<line it must have>" --any "<line>" --any
   "<line>" --least 2`. Each number is the least that will do. It then follows long loops that a plain search gives up on. Name only what a buyer pays for.
   For +4 on a weapon or staff want the line itself (`--want "+4 to Level of all Melee Skills"`). On an amulet +4 is `--want "+3 to Level of all Spell Skills"
   --want "+20% to Maximum Quality"`: the catalysts lift it, and the price counts them. Your own start: `--start "<line>;
   <line> (locked)" --start-cost <div>`.
   **A total, not single lines?** `find "<base>" --total "400 Energy Shield" --total "60 Elemental Resistance"` (evasion, armour and damage per second too), at 20% quality with iron runes.
   **A jewel, or a base without 12 listings?** `find "Emerald" --want ... --sells 8 --start white --start-cost 0.01`: Liquid Emotions and one Preserved Cranium are in it. You say what a
   finished one sells for, so say where that comes from; a miss counts as nothing.
   **Fracture it or not?** `python tools/craft.py fracture <copied item> [--want ...]` (3 to 4 minutes): what works, the odds, and whether it pays.
3. `python tools/craft.py show <craft id>`: what to buy, each point the item can be at, what to do there, and what every number rests on.
   **Corrupt it or not?** `python tools/craft.py vaal <copied item> [--omen] [--sacrifice]`: every result with its chance and price, and what an Orb of Sacrifice then makes of it.
4. At every real result: `python tools/craft.py next <copied item>`. It says go on, change course or sell, from the item as it really is.
5. `python tools/craft.py tried <craft id> --spent .. --ended .. [--brought ..]` after each item, misses too. `record` compares.

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/craft.py` | All of the above | Look whether a half-finished start is still on sale. The odds of lines that only a rune opens (+2 projectile on gloves) are assumed: `craft_opener_weight` says from what. Catalyst quality counts only where it lifts +3 levels to +4. Tablets: nobody has weights, so use `by-hand`. Two runs that differ by less than their error are equal. How fast it sells comes only from own sales; without them it counts one a day. `withdraw <id> --why` hides a wrong craft |
| `python tools/money_route.py plan`, then `show`, `page` | What to craft at which amount of money, from nothing to a mirror | It only knows saved crafts: run `find` first. Hours for the campaign and for one item, and what farming brings an hour, are judgements. |
| `python tools/craft.py by-hand "<base>" ...` | Saving a craft the finder can't work out yet | A wrong order gets through. You vouch for chances and prices: say where they come from in `--says`, and report the gap |
| `python tools/craft_rules.py "<base>" --ilvl 80 --use "<material>" --want "<mod>"` | Whether something can be made. `--clears`: what clears a missed reveal; `--lords`: what a lord omen offers | No odds or order |
| `python tools/mods.py "<base>" [text]` | What a base can roll: tiers, levels, chance per roll | Weights are community estimates; it says where they are missing |
| `python tools/reveals.py odds`, `rolls.py counts <kind>` | Own counts of reveals and rolls | Few: give the range |
| `python tools/top_gear.py items <slot or base> [--who <creator>] [--line "<words>"]` (agents: `get_top_player_gear`) | The exact items creators and top ladder characters wear, with rolls, wearer and date | Wearers aren't buyers. `--value` takes a minute more. About 70 characters: for how common a line is, use `lines`. [above a natural N] marks a roll that quality, sanctifying or corruption raised |
| `python tools/top_gear.py lines "<base>"` | How many level 95+ characters have each line on a slot or popular base; `lines Jewel` counts jewels on the characters read | No rolls |
| `python tools/top_gear.py rank` | Popular targets: wearers against listings, and the best saved route or the command that makes one | A search cut off at its cheapest prices no good item, and it says so |
| `python tools/exchange_feed.py now "<item>"` | What currency really sold for | Never rares or uniques |
| `python tools/asking_prices.py --craft <id>` | What listings like the craft's finished items ask now | Asks, not sales; says how old the newest one is |
| `python tools/craft_sim.py build` | New weights, prices or patch data for the finder | Run it after each of those changes |

The rules behind them are rows in `schema/craft.sql`: change a row there with its library page, then `python tools/craft_sim.py rules`.

## Save what you learned

`find` and `tried` save by themselves and refresh the app (`python tools/craft_page.py`); that's all a craft job keeps. How a material works, when the tables were wrong, is a changed row with its
page. Never write down what pays: the next run works it out from that day's prices.

## Rules for the answer

- The odds and profit you give are the ones `craft.py` or `money_route.py` prints: finish with `--run "craft.py show <craft id>"`. A rules check only shows
  that a craft can be made. With sums of your own the receipt says NUMBERS UNCHECKED, and so do you (owner, 2026-12-29).
- The archived craft files (`archive/crafting-...` in the private folder) stay closed in a craft job: they are wrong in places.
- Say what each number rests on, as `show` prints it. Without own sales of the base a craft is "unproven", never "a gamble" (owner, 2026-12-29).
- Missing data doesn't stop a craft (owner, 2026-12-29): take the safe assumption the tables give, call it assumed, and prefer what players wear.
- Every route shown has its ways out: what a miss is worth, and what it can become (owner, 2026-12-26). A route without them isn't finished.
- Give the average, the middle try, how often it loses, what it spends and what 1 in 10 spends. Never the average alone.
- Crafts for the same buyers share them: spread over slots (owner). A batch goes step by step together: `craft.py batch <id>:3 ...`
- Prices are whole numbers of one currency, priced to sell within 4 to 8 hours (owner). Name an item by the name written on it and what it is.
- Boots need movement speed. No Astrid's Creativity in a big weapon (owner, 2026-12-27).
- Bought items cost gold (`crafting/gold-costs`): the finder counts it: say it when a craft needs many.
- The finished item must pass `tools/affix_check.py`.
