# Craft jobs: what to make, odds, cost, profit

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/craft_profit.py list\|ev\|risk\|odds` | Known crafts: cost, chance, expected profit, risk of going broke | Only the crafts in `projects/profit-crafting/crafts.json` |
| `python tools/craft_profit.py pace [<craft>] --bank <div>` | Every craft with known wearers, ranked by profit a day, with the largest batch to sell in two days | An estimate from ladder wearers and inferred sales on seven bases. The seller's own sales: `--own-sold`, `--own-days` |
| `python tools/weapon_craft.py list\|show\|batch` | Weapon crafts simulated from the base up | Some sale prices come from too wide a search: check the row |
| `python tools/tablet_craft.py list\|show\|risk\|strings` | Tablets: which to roll, stash search strings | Tablets only |
| `python tools/craft_plan.py "<base>" --ilvl 81 --start magic --has "<mod>" --do "<step>" --want "<mod>"` | Any other recipe: chance, cost, and the price of buying the item instead | No desecration or corruption. Misses count as worth nothing unless `--worth "<mods> = <price>"` says what they sell for. An unknown weight gives "unknown" |
| `python tools/craft_routes.py "<base>" --ilvl 82 --key "<mod>" --want "<mod>" --white <div> --magic <price> --fractured <price> --ask <price>` | The four standard routes side by side | No omens, essences or bones. `--weights-from` borrows odds when a base has none published: say so |
| `python tools/top_gear.py lines "<base>"\|items <creator>\|rank` | What to make: lines most worn, creators' items, wearers per listing | Wearers aren't buyers; any roll counts. `plan`: new capture |
| `python tools/craft_search.py routes\|better\|score\|check` | The planner's crafts played from base to sale: profit after what own sales brought, better versions, the known mistakes | Only crafts with a walkthrough. No gold, no number of buyers, no proof that the odds are right |
| `python tools/craft_batches.py plan\|done\|sold\|show` | Real results beside the prediction, and the share of the ask that sales bring | Only what the seller reports. A listing gone is no sale |
| `python tools/craft_doc.py build --out <folder>` | The owner's craft steps document and planner links, from the private `crafting/steps.json`, with material prices | Doesn't judge a craft or import the document: see below |
| `python tools/craft_sim.py check` | Walkthroughs for the app's simulator (`projects/craft-planner/README.md`) | No profit |
| `python tools/craft_rules.py "<base>" --ilvl 80 --use "<material>" --want "<mod>"` | Whether a craft can be made at all: materials, item level, mods. `--clears`: what clears a missed reveal; `--lords`: sure lord omen results | No odds or order: "nothing known against it" is no proof |
| `python tools/mods.py "<base>" [text]` | What a base can roll: tiers, levels, chance per roll | Many weights are estimated or unknown; it says so |
| `research/curated/crafting/INDEX.md` | What each orb, omen and bone does | Not prices |
| `python tools/exchange_feed.py now "<item>"` | What currency really sold for | Never rares or uniques |

## Rules

- Pick the method and its way out of a miss first: `crafting/crafting-methods`.
- Prices come from the newest saved row, and the answer says when it was taken. Never type a price into a craft file: name
  the price row. Rules for prices: `governance/jobs/price.md`.
- Start with `craft_search.py routes`, and run `better` on a craft before sending it. What it lists under gambles is called one (decision 0043).
  Never pay more for a start than "pays to".
- Every other craft tool assumes the same sale: every result sells, at 0.675 of its ask (`SOLD_AT` in `tools/sale_pace.py`, a
  judgement). Say so with any profit, and where it stops paying: `ev` prints the break-even share of the ask.
- Give the cost of a try, the chance, the expected profit and the chance of going broke together, never profit alone.
- Count gold (`crafting/gold-costs`): put the total for a batch in its steps, before the first purchase, and prefer few bought items
  (owner, 2026-12-24). No craft tool counts it yet.
- Pay for an Omen of Crystallisation only when the removed modifier could be on either side: with the new modifier's own side full,
  only that side can lose one (`crafting/essences`, Steering; owner, 2026-12-24).
- Fill the side you don't care about first (owner, 2026-12-25): with three suffixes on a staff, later Exalted Orbs and bones can only
  add prefixes, so they need no Sinistral omen. Compare both orders before posting a recipe.
- Before calling a craft a loss, price its near misses with `--worth`: an item with two of three good mods still sells
  (owner, 2026-12-24). An old "loses" verdict that counted misses as nothing has to be rerun.
- Before calling a slot unprofitable, cost its best-selling item with `craft_routes.py`, all routes (owner, 2026-12-23).
- Rank crafts with `craft_profit.py pace`, never by profit a try. A niche base is fine when its profit holds up against how
  few people buy it (owner, 2026-12-23), but no batch goes over the size `pace` gives.
- An estimated weight or a sale price with few listings makes the whole result an estimate: say so.
- A modifier must be in the base's pool, and the finished item must pass `tools/affix_check.py`.

## The craft steps document

Never edit it by hand and never paste a link into it (owner, 2026-12-26). Change `crafting/steps.json` in the private folder
(`craft_doc.py template` prints an empty craft), then:

1. `python tools/craft_doc.py build --out <private folder>/crafting/doc`. When it refuses, fix the list, not the document.
2. Import each .docx over its own tab: upload it as an asset of the document, record it as a blob, make a new prose node from the
   blob (`"as": "docx"`) and point the tab at that node. Nothing is retyped, so no link can be lost or changed. Then link each
   craft's name in the first table to its heading: links inside the document don't survive the import.
3. Save the document as .docx or text and run `python tools/craft_doc.py check <copy>`: every link present, no others.

The craft planner page (`projects/craft-planner/README.md`) reads the same list, and step 1 makes its links. Read the list again
right before you write it. It needs:

- `"priced_at"`: the UTC time the sale prices were last read or it last sold.
- `"outs"`: ways out at a step, `buy` and `sell`.
- `"next"`, beside `"crafts"`: what to make now, in order: `{"id", "count", "since": <now, UTC>, "note"}`. Add a row when you send
  the owner a craft, give it a new `since` to ask again, and take out what no longer holds.

A craft that ends gets `"status": "old"` and a `"why"`; one that waits for a sale gets `"wait"` and a `"wait_for"`.

## Save what you learned

What the owner has made, still holds or sold: `python tools/my_listings.py show --crafts`. Read it before advising the next batch.
When someone starts a batch, save the prediction first (`craft_batches.py plan`); when they report results, `done` it.

A new craft goes into `crafts.json` or `weapon-crafts.json` with its price rows, the item level and mods it needs (`made`)
and who wears it (`worn`) or why nobody does (`not_worn`), a new price through `prices.py add`, how a
currency works through the research pipeline, and a craft that turned out not to pay as a combo row
(`python tools/ledger.py add combos`), so nobody works it out again.
