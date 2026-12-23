# Price jobs: what something costs, is worth or did cost; trade links

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/exchange_feed.py now "<item>"` | What currency and materials really sold for, from the official feed | Never rares or uniques; `check "<item>" "1.4 div"`: does it trade at that price? |
| `python tools/prices.py show\|history "<item>"`, `diff`, `age` | Every saved price, dated | Labels each price exact, any roll or wide; the last two say nothing about a copy with particular rolls |
| `python tools/get.py prices` (or `fetch_data`) | Fresh prices for currency, gems and uniques, saved, built and checked in about a minute | No trade search, so rare items and exact rolls stay as old as they were |
| `python tools/listings.py find`, `value`, `trends` | Rares, from saved trade listings, with a confidence | Only what was searched before. "NO VALUATION" means exactly that |
| `python tools/listings.py plan` | The fewest searches that would answer it | Sends nothing |
| `python tools/trade_service.py` | Books and counts every trade search, each a visit to the trade page in the owner's Chrome | Off unless its owner turned visits on (`governance/trade-access.md`) |
| `python tools/trade_link.py` | A link to one item, with mods and rolls filled in | Can't know what is listed. For a whole build: `tools/shopping_list.py` |
| `python tools/my_listings.py show\|item` | What the owner has for sale and asks, copied in game by them. `show --crafts`: what they made, its cost and what it sold for | As old as their last check. "unseen" and "check" aren't sold, and a cost is known only if they gave it. Look-alike items count as one |
| `python tools/ledger.py value` | Ranking upgrades by gain per price | Only rows with a price |

## Rules

- Saved listings first (owner: market lookups must use far fewer requests). A new search only when it was
  asked for and changes a decision, and only through the service: at most 200 requests in 6 hours for everyone together.
- **Never** open a trade search page or call the trade site any other way, or test a link.
  If visits are off or stopped, no search runs: say so.
- Use the newest price and say when it was taken. An average is context only. Pass on "old" warnings.
- Quote a valuation with its confidence and sample size. A listing that disappeared is never "sold".
- Never quote an any-roll price where the roll matters: say the price is unknown and give the value per roll.
- Links: always from `trade_link.py`, with the mods the build needs and their minimum rolls. For a unique, ask for good
  rolls on the mods it is bought for, not the cheapest copy. How: `data/trade/README.md`.

## Save what you learned

Prices are dated rows, never overwritten: `python tools/prices.py add <file>`. Saved listings are kept by `listings.py`. The
owner's own listings are marked with `python tools/prices.py own`, so they never count as evidence. An
upgrade priced for a build: `python tools/ledger.py add stat-prices`.
