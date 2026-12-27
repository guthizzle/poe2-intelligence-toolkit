# Price jobs: what something costs, is worth or did cost; trade links

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/exchange_feed.py now "<item>"` | What currency and materials really sold for, from the official feed | Never rares or uniques; `check "<item>" "1.4 div"`: does it trade at that price? |
| `python tools/prices.py show\|history "<item>"`, `diff`, `age` | Every saved price, dated | Labels each price exact, any roll or wide; the last two say nothing about a copy with particular rolls |
| `python tools/get.py prices` (or `fetch_data`) | Fresh prices for currency, gems and uniques, saved, built and checked in about a minute | No trade search, so rare items and exact rolls stay as old as they were |
| `python tools/item_value.py <item.txt>` | What a rare is worth, from every factor, also without a true match | Learns from asks: about 1.3 times off with close listings saved, 1.6 with some, over 2 with none like it, and it says which. "To sell quickly" needs 10 of the owner's own gear sales. A copy without saved listings only guesses; about 20 of the item's own kind, one search, are enough to start. `test` measures it |
| `python tools/listings.py find`, `value`, `trends` | The saved trade listings themselves, also those the owner browsed (`browsed.py show`) | Only what was searched before, and true matches only. `backtest` shows how far off its estimates are |
| `python tools/listings.py plan` | The fewest searches that would answer it | Sends nothing |
| `python tools/trade_service.py` | Books and counts every trade search, each a visit to the trade page in the owner's Chrome | Off unless its owner turned visits on (`governance/trade-access.md`) |
| `python tools/trade_link.py` | A link to one item, with mods and rolls filled in | Can't know what is listed. For a whole build: `tools/shopping_list.py` |
| `python tools/my_listings.py show\|item` | What the owner has for sale and asks, copied in game by them. `show --crafts`: what they made, its cost and what it sold for | As old as their last check. "unseen" and "check" aren't sold, and a cost is known only if they gave it. Look-alike items count as one |
| `python tools/wombgifts.py rank` | What a wombgift is worth with each found Genesis Tree. `prices` first when they are a day old | The odds of orbs, minion modifiers and special amulets are estimates; the "guessed" column says how much rests on them. Rares have one ask for a whole kind |
| `python tools/sold.py show` | What the owner's rares really sold for, beside what like ones asked then | Only their own sales, and only kinds of item that saved listings cover. No other seller's sales |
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

## Pricing an item to sell

- **Start with `python tools/item_value.py <the copied item>`**, for every rare; a price job doesn't finish without it. It gives one
  estimate with a range, and a table of factors: what each suggests, what it rests on, how far to trust it.
- **A cheap item can be worth buying for one line** (owner, 2026-12-25): crafters buy a ring, amulet or belt with a near-perfect roll of the
  best tier of a Genesis Tree modifier (spell levels, spell damage, spell critical hits, mana cost of spells) to fracture it, whatever else
  is on it. `item_value.py` then says "DON'T LIST IT AT THAT" and prints the search. Its estimate leaves that buyer out.
- **A "Missing" row means your own decision.** The estimate then rests on the same lines on other items and on equal damage. Read what
  each factor rests on, decide, and tell the owner it is an estimate and why.
- **Disagree with a factor? Change it, don't swap the price:** `--set damage=60 --why "<the evidence>"`. Evidence is a listing, a sale, a
  calculation or a library id, not a feeling. The change is saved, and `sold.py show` puts it beside the sale.
- "TOO ROUGH TO LIST BY" means what it says: get the one search it prints (about 7 requests) through the trade service before listing.
  A sweep of the market leaves 30 of the 200 requests free for this.
- After any search, `listings.py add` its file at once. Listings that aren't added can't be used by anyone.
- An estimate is what similar items ask. "To sell quickly" is what the owner's own sales fetched of such estimates: list there when it
  should go within hours. Only items that sold are counted, and many were priced low on purpose, so it leans low.
- After every read of the owner's sales page: `python tools/sold.py add <the visit's .json>`. An item sold without that: add its copied
  text with the price and time. Never add one because its listing vanished.
- Value it by what it does for a buyer, not by whether it fits a pattern crafted here: a weapon by its damage (one hit, and per
  second), gear by the lines people search for. Leave out runes, which any buyer adds cheaply.
- The trade site's damage and defence filters count every item at 20% quality, but the listing (and our saved `pdps`, `es`)
  shows it as it is. Bring both sides to 20% before comparing (weapon physical and armour x1.2 from 0%), and never advise
  adding quality to sell for more. Caster weapons don't change.
- Compare like for like: search for the item's own strongest lines. The cheapest ten of a broad search are mostly weaker
  items, so never undercut them blindly. An unfinished item that can still be crafted isn't the match of a finished one, and a
  sanctified or corrupted one can't be improved any more.
- Fewer than three true matches: start near the top of the likely range and give steps down. Never cut a price hard on a guess.
- Give each price with its matches and how sure it is. Asks don't show how fast something sells.

## After every read of the owner's own listings

`python tools/my_listings.py check <notes.md>` puts it on their craft planner page (format: `--help`). Price what waits there (the page's `items`,
state `waiting`), and give every price you tell them, also a cut, with `advise`.

## Save what you learned

Prices are dated rows, never overwritten: `python tools/prices.py add <file>`. Saved listings are kept by `listings.py`. The
owner's own listings are marked with `python tools/prices.py own`, so they never count as evidence. An
upgrade priced for a build: `python tools/ledger.py add stat-prices`.
