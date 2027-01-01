# Price jobs: what something costs, is worth or did cost; trade links

## How to think about a price

A price is what **one buyer pays for one item on one day**. Everything saved is a hint at that: a sale is worth more than an ask, the same lines more than the same base,
today more than last week.

- **Who buys it, and for what?** To wear it, to craft on, or to resell. Each pays for other lines. The price is what the keenest of them would pay, not the sum of its lines.
- **What would they buy instead?** Look at the next better and the next worse one listed. A price above a better item is wrong, whatever a tool says.
- **What does the seller of a cheap one know?** A cheap look-alike has a worse roll, a dead line, or waits because nobody wants it. Name the difference before you use it.
- **What does it cost to make?** Nobody pays much more than a sure way to craft it. No sure way, all best tiers? Then what is listed is only a floor.
- **An old sale is a price of its day**, and one that sold in a minute was too cheap.
- Say one price, what it hangs on, and what you would see within hours if it is wrong.

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/exchange_feed.py now "<item>"` | What currency and materials sold for (official feed) | Never rares or uniques. `check "<item>" "1.4 div"`: does it trade at that; `history`: by day; `moves`: risers |
| `python tools/flips.py` | Exchange flips | No live offers |
| `python tools/prices.py show\|history "<item>"`, `diff`, `age` | Every saved price, dated | Only a price labelled exact holds for particular rolls |
| `python tools/get.py prices` (or `fetch_data`) | Fresh prices for currency, gems and uniques, saved | No rares or exact rolls |
| `python tools/item_value.py <item.txt>` | What a rare is worth, from every factor, also without a true match | Learns from asks: about 1.3 times off with close listings saved, 1.6 with some, over 2 with none, and it says which. Without saved listings it guesses |
| `python tools/listings.py find "<base>" --stat dps:600`, `value`, `trends`, `turnover` | Saved listings, and an estimate from them, also browsed ones (`browsed.py show`); how many were gone at the next look | True matches only. Gone isn't sold |
| `python tools/asking_prices.py "<base>" --mod "<words>:<least>"`, `--slot Gloves`, `--craft <id>` | What listings of a base with these modifiers ask | Asks. Go by the second cheapest: the middle is too low |
| `python tools/market_report.py mods\|tiers\|combos\|bases\|source` | Worth of modifiers, tiers, sets, bases; affix names by source | `times` needs 3 listings with and 3 without |
| `python tools/listings.py plan` | The fewest searches that would answer it | Sends nothing |
| `python tools/trade_service.py` | Books and counts every trade search | Off unless its owner turned visits on (`governance/trade-access.md`) |
| `python tools/trade_link.py` | A link to one item, with mods and rolls filled in; `"desecrated: ..."` matches only that kind | Can't know what is listed. For a whole build: `tools/shopping_list.py` |
| `python tools/my_listings.py show\|item\|values` | What the owner has for sale; `values`: each ask beside our estimate and their like sales; `show --crafts`: what they made, cost and sold for | As old as their last check. "unseen" and "check" aren't sold. Look-alikes count as one |
| `python tools/sold.py show` | What the owner's rares really sold for, beside what like ones asked then | Only their own sales |
| `python tools/money.py`, `money.py sells` | The mirror's price; hours until half of a kind sold | Not profit; not how fast others' items sell |
| `python tools/ledger.py value` | Ranking upgrades by gain per price | Only rows with a price |

## Rules

- Saved listings first. A new search only when it was asked for and changes a decision, and only through the service, which holds the
  limits (`status`). Visits off or stopped: no search runs, say so. Never test a link.
- Use the newest price, with its date. Pass on "old" warnings.
- Quote a valuation with its confidence and sample size. A listing that disappeared is never "sold".
- Never quote an any-roll price where the roll matters: say the price is unknown and give the value per roll.
- Links: always from `trade_link.py`, with the mods the build needs and their minimum rolls. For a unique, ask for good
  rolls on the mods it is bought for, not the cheapest copy. How: `data/trade/README.md`.

## Pricing an item to sell

- **Start with `python tools/item_value.py <the copied item>`**, for every rare; no finish without it, or `--no-price`. It gives one
  estimate with a range, and what each factor rests on.
- **A cheap item can be worth buying for one line** (owner, 2026-12-25): crafters buy a ring, amulet or belt with a near-perfect roll of the
  best tier of a Genesis Tree modifier (spell levels, spell damage, spell critical hits, mana cost of spells) to fracture it, whatever else
  is on it. `item_value.py` then says "DON'T LIST IT AT THAT" and prints the search; what such lines ask: `market_report.py tiers`.
- **A "Missing" row means your own decision.** Decide, and say why.
- **Every item gets a price** (owner, decision 0068): divines, range and how sure, never "mirror tier" or "one of a kind". VERY LOW confidence:
  better than everything saved of its kind, so say the whole range.
- **Disagree with a factor? Change it, don't swap the price:** `--set damage=60 --why "<the evidence>"`. Evidence is a listing, a sale, a
  calculation or a library id. `sold.py show` puts the change beside the sale.
- "TOO ROUGH TO LIST BY": get the one search it prints (about 7 requests) through the trade service first.
- After a search: `listings.py add`; an item read off the page: `listings.py seen`.
- It is what similar ones ask. "To sell quickly" rests on the owner's sales and what stood unsold for a day (`price_error.py`):
  list there to sell within hours. It leans low.
- **A sale counts for its own day only** (owner, decision 0072): `outcomes.py prices` holds each against our price of that day. Never quote an old sale as today's price.
- After a read of the owner's sales page: `python tools/sold.py add <the visit's .json>`. A vanished listing is no sale.
- Value it by what it does for a buyer, not by whether it fits a pattern crafted here: a weapon by its damage (one hit, and per
  second), gear by the lines people search for. Leave out cheap runes, any buyer adds them; an item with a dear one
  (`my_listings.py now` says HOLDS) is compared with items that have it.
- Compare damage and defences at 20% quality, as the site's filters and `listings.py find` count them. Never advise adding quality.
- **A page shows only the cheapest 50** (owner, 2026-12-28). Of a search that finds more, they price the weakest and rule
  out no craft: narrow it (exact base, own strongest lines) or split it (`trade_link.py --min-price`). Marked `CHEAPEST SLICE ONLY`.
- An item that can still be crafted doesn't match a finished one, and a sanctified or corrupted one can't be improved.
- **Whole numbers only** (owner, 2026-12-28): the game takes no "2.5 divine". Give what lies between two divine prices in chaos or exalted.
- Under three true matches: start near the range's top, with steps down. Never cut hard on a guess.

## After every read of the owner's own listings

`python tools/my_listings.py check <notes.md>` puts it on their craft planner page (format: `--help`). Price what waits there (the page's `items`,
state `waiting`), and give every price you tell them, also a cut, with `advise`. A move of over a third needs a fresh search and the reason: it says how.

## Save what you learned

Prices are dated rows, never overwritten: `python tools/prices.py add <file>`. Saved listings are kept by `listings.py`. The
owner's own listings are marked with `python tools/prices.py own`, so they never count as evidence. An
upgrade priced for a build: `python tools/ledger.py add stat-prices`.
