# Price jobs: what something costs, is worth or did cost; trade links

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/exchange_feed.py now "<item>"` | What currency and materials sold for (official feed) | Never rares or uniques; `check "<item>" "1.4 div"`: does it trade at that price? `history "<item>"`: day by day. `moves --days 7 [--group omens]`: against the market, and trade per group |
| `python tools/flips.py` | Exchange flips | No live offers |
| `python tools/prices.py show\|history "<item>"`, `diff`, `age` | Every saved price, dated | Only a price labelled exact holds for particular rolls |
| `python tools/get.py prices` (or `fetch_data`) | Fresh prices for currency, gems and uniques, saved and checked in a minute | No rares or exact rolls |
| `python tools/item_value.py <item.txt>` | What a rare is worth, from every factor, also without a true match | The first answer after new listings were saved takes a minute or two, then seconds. Learns from asks: about 1.3 times off with close listings saved, 1.6 with some, over 2 with none, and it says which. Without saved listings it guesses; about 20 of the kind start it |
| `python tools/listings.py find "<base>" --stat dps:600 [--sanctified no]` | Saved listings, damage and defences at 20% quality | Only what was looked at |
| `python tools/listings.py value`, `trends` | An estimate from saved listings, also browsed ones (`browsed.py show`) | True matches only. `backtest`: how far off |
| `python tools/asking_prices.py "<base>" --mod "<words>:<least>"`, `--craft <id>` | What listings of a base with these modifiers ask | Asks. Go by the second cheapest: the middle is too low |
| `python tools/market_report.py mods\|combos\|bases` | What modifiers, sets of them and bases are worth | `times` needs 3 listings with and without in one search |
| `python tools/listings.py plan` | The fewest searches that would answer it | Sends nothing |
| `python tools/trade_service.py` | Books and counts every trade search, a visit in the owner's Chrome each | Off unless its owner turned visits on (`governance/trade-access.md`) |
| `python tools/trade_link.py` | A link to one item, with mods and rolls filled in; `"desecrated: ..."`, `crafted:`, `fractured:` match only that kind | Can't know what is listed. For a whole build: `tools/shopping_list.py` |
| `python tools/my_listings.py show\|item` | What the owner has for sale and asks, copied in game by them. `show --crafts`: what they made, cost and sold for | As old as their last check. "unseen" and "check" aren't sold. Look-alikes count as one |
| `python tools/sold.py show` | What the owner's rares really sold for, beside what like ones asked then | Only their own sales |
| `python tools/money.py`, `money.py sells [Amulets]` | The mirror's price; the hours until half of a kind had sold | Not profit. Only the owner's own sales: how fast others' items sell isn't known |
| `python tools/ledger.py value` | Ranking upgrades by gain per price | Only rows with a price |

## Rules

- Saved listings first (owner: market lookups must use far fewer requests). A new search only when it was
  asked for and changes a decision, and only through the service: at most 200 requests in 6 hours for everyone (or the owner's own number).
- **Never** open a trade search page or call the trade site any other way, or test a link.
  If visits are off or stopped, no search runs: say so.
- Use the newest price and say when it was taken. An average is context only. Pass on "old" warnings.
- Quote a valuation with its confidence and sample size. A listing that disappeared is never "sold".
- Never quote an any-roll price where the roll matters: say the price is unknown and give the value per roll.
- Links: always from `trade_link.py`, with the mods the build needs and their minimum rolls. For a unique, ask for good
  rolls on the mods it is bought for, not the cheapest copy. How: `data/trade/README.md`.

## Pricing an item to sell

- **Start with `python tools/item_value.py <the copied item>`**, for every rare; no finish without it, or `--no-price`. It gives one
  estimate with a range, and what each factor rests on.
- **A cheap item can be worth buying for one line** (owner, 2026-12-25): crafters buy a ring, amulet or belt with a near-perfect roll of the
  best tier of a Genesis Tree modifier (spell levels, spell damage, spell critical hits, mana cost of spells) to fracture it, whatever else
  is on it. `item_value.py` then says "DON'T LIST IT AT THAT" and prints the search.
- **A "Missing" row means your own decision.** The estimate then rests on the same lines on other items and on equal damage. Decide, and say why.
- **MIRROR TIER** (weapons only): people pay a mirror for a copy, so it is worth more than one. "NO PRICE, ONLY A MINIMUM": rings and boots asked 5 times it.
- **Disagree with a factor? Change it, don't swap the price:** `--set damage=60 --why "<the evidence>"`. Evidence is a listing, a sale, a
  calculation or a library id. `sold.py show` puts the change beside the sale.
- "TOO ROUGH TO LIST BY": get the one search it prints (about 7 requests) through the trade service first. A sweep of the market
  leaves 30 of the requests for this.
- After a search, `listings.py add` its file.
- It is what similar ones ask. "To sell quickly" rests on the owner's sales and on what stood unsold for a day (margins per
  modifier: `price_error.py`). List there to sell within hours. It leans low.
- After every read of the owner's sales page: `python tools/sold.py add <the visit's .json>`. Otherwise add its copied
  text with the price and time. Never add one because its listing vanished.
- Value it by what it does for a buyer, not by whether it fits a pattern crafted here: a weapon by its damage (one hit, and per
  second), gear by the lines people search for. Leave out runes: any buyer adds them.
- The trade site's damage and defence filters count every item at 20% quality, but the listing (and our saved `pdps`, `es`)
  shows it as it is; `listings.py find` does it for you. Bring both sides to 20% to compare (weapon physical and armour x1.2 from 0%). Never advise
  adding quality to sell for more. Caster weapons don't change.
- **A page shows only the cheapest 50** (owner, 2026-12-28). Of a search that finds more, they price the weakest and rule
  out no craft: narrow it (exact base, own strongest lines) or split it (`trade_link.py --min-price`). Marked `CHEAPEST SLICE ONLY`.
- An item that can still be crafted doesn't match a finished one, and a sanctified or corrupted one can't be improved.
- **Whole numbers only** (owner, 2026-12-28): the game takes no "2.5 divine". Give what lies between two divine prices in chaos or exalted.
- Under three true matches: start near the top of the range, with steps down. Never cut hard on a guess.
- Give each price with its matches and how sure it is. Asks don't show how fast something sells.

## After every read of the owner's own listings

`python tools/my_listings.py check <notes.md>` puts it on their craft planner page (format: `--help`). Price what waits there (the page's `items`,
state `waiting`), and give every price you tell them, also a cut, with `advise`.

## Save what you learned

Prices are dated rows, never overwritten: `python tools/prices.py add <file>`. Saved listings are kept by `listings.py`. The
owner's own listings are marked with `python tools/prices.py own`, so they never count as evidence. An
upgrade priced for a build: `python tools/ledger.py add stat-prices`.
