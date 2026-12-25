# Craft jobs: what to make, odds, cost, profit

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/craft_profit.py list\|ev\|risk\|odds` | Known crafts: cost, chance, expected profit, risk of going broke | Knows only the crafts in `projects/profit-crafting/crafts.json` |
| `python tools/craft_profit.py pace [<craft>] --bank <div>` | Every craft with known wearers, gear and weapons, ranked by profit a day, with the largest batch that should sell in two days | An estimate: sale speed comes from ladder wearers and inferred sales on seven bases. Pass the seller's own sales with `--own-sold` and `--own-days` |
| `python tools/weapon_craft.py list\|show\|batch` | Weapon crafts simulated from the base up | Some sale prices come from a search that was too wide: check the row it names |
| `python tools/tablet_craft.py list\|show\|risk\|strings` | Tablets: which to roll, and search strings for the stash | Tablets only |
| `python tools/craft_plan.py "<base>" --ilvl 81 --start magic --has "<mod>" --do "<step>" --want "<mod>"` | Any other recipe: chance, cost, and the price of buying the item instead | No desecration or corruption. Misses count as worth nothing unless `--worth "<mods> = <price>"` says what they sell for. An unknown weight gives "unknown" |
| `python tools/craft_routes.py "<base>" --ilvl 82 --key "<mod>" --want "<mod>" --white <div> --magic <price> --fractured <price> --ask <price>` | The standard routes side by side at every orb tier: Chaos, fracture, Chaos; Perfect Transmute and Augment, then craft or fracture; a bought fractured base; Chaos alone | No omens, essences or desecration inside a route. `--weights-from` borrows odds when a base has none published: say so |
| `python tools/craft_batches.py plan\|done\|sold\|show` | Real results beside the prediction, per batch, and the real share of the ask that sales bring | Knows only what the seller reports. A listing that is gone is not a sale |
| `python tools/craft_rules.py "<base>" --ilvl 80 --use "<material>" --want "<mod>"` | Whether a craft can be made at all: materials, item level, mods | No odds and no prices. An unknown limit is not refused |
| `python tools/mods.py "<base>" [text]` | What a base can roll: tiers, levels, chance per roll | Weights are estimated or unknown for many bases, and it says so |
| `research/curated/crafting/INDEX.md` | What each orb, essence, omen and bone does | Not prices |
| `python tools/exchange_feed.py now "<item>"` | What currency and materials really sold for | Never rares or uniques |

## Rules

- Prices come from the newest saved row, and the answer says when it was taken. Never type a price into a craft file: name
  the price row. Rules for prices: `governance/jobs/price.md`.
- Every craft tool assumes the same sale: every result sells, at 0.675 of its ask (`SOLD_AT` in `tools/sale_pace.py`, a
  judgement). Say so with any profit, and where it stops paying: `ev` prints the share of the ask at which it breaks even.
- Give the cost of a try, the chance, the expected profit and the chance of going broke together, never profit alone.
- Count gold (`crafting/gold-costs`): put the total for a batch in its steps, before the first purchase, and prefer few bought items
  (owner, 2026-12-24). No craft tool counts it yet.
- Pay for an Omen of Crystallisation only when the removed modifier could be on either side: with the new modifier's own side full,
  only that side can lose one (`crafting/essences`, Steering; owner, 2026-12-24). `craft_plan.py` says when an omen is wasted.
- Fill the side you don't care about first (owner, 2026-12-25): with three suffixes on a staff, later Exalted Orbs and bones can only
  add prefixes, so they need no Sinistral omen. Compare both orders before posting a recipe.
- Before calling a craft a loss, price its near misses with `--worth`: an item with two of three good mods still sells
  (owner, 2026-12-24). An old "loses" verdict that counted misses as nothing has to be rerun.
- Before calling a slot unprofitable, cost its best-selling item with `craft_routes.py`, all routes (owner, 2026-12-23).
- Rank crafts with `craft_profit.py pace`, never by profit a try. A niche base is fine when its profit holds up against how
  few people buy it (owner, 2026-12-23), but no batch goes over the size `pace` gives.
- An estimated weight or a sale price with few listings makes the whole result an estimate: say so.
- A modifier must be in the base's pool, and the finished item must pass `tools/affix_check.py`.

## Save what you learned

What the owner has made, still holds or sold: `python tools/my_listings.py show --crafts`. Read it before advising the next batch.
When someone starts a batch, save the prediction first (`craft_batches.py plan`); when they report results, `done` it.

A new craft goes into `crafts.json` or `weapon-crafts.json` with its price rows, the item level and mods it needs (`made`)
and who wears it (`worn`) or why nobody does (`not_worn`), a new price through `prices.py add`, how a
currency works through the research pipeline, and a craft that turned out not to pay as a combo row
(`python tools/ledger.py add combos`), so nobody works it out again.
