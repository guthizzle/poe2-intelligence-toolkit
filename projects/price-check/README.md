# Price check: what an item is worth, in the app

Id: `P-price-check` · Status: active

## Goal

The owner pastes an item, or copies it in the game, and sees at once what it is worth, why, and how sure that is.

## Layout

| File | What it is |
|---|---|
| `app/prices.js`, `app/prices.css` | The view, `Views.prices`, for the owner's [app](../app/README.md). Address: `#prices`. It only shows an answer |
| `app/prices-worker.js` | Runs Python in the browser (Pyodide), and in it `tools/price_page.py` on a packed copy of what `tools/item_value.py` needs |
| `tests/` | `test_prices_page.py` runs `test_prices.js` with made-up answers. With a gathered app, the packed prices and a list of items, `test_prices.js` prices real ones and takes pictures |
| [refs.md](refs.md) | Library pages used |

## Where each thing comes from

| Data | Where | From |
|---|---|---|
| The estimate | `app/price/` in the private folder: `index.json`, `pack.tar.gz` (tools, game tables, what was learned), `near-<slot>.gz`, `python.zip` | `python tools/price_page.py`, by itself after every `my_listings.py check`. A page can't reach the databases, so this is a copy of them: never edit it |
| Python | `pyodide/` beside the app, the version pinned in `price_page.py` | The npm package, checked against its sum, kept in `app/price-engine/`. `gather.py` adds it |
| Items copied in the game | The recorder on the owner's PC, `follow` | [test-lab](../test-lab/app/README.md). Nothing is kept as a list |
| Items checked before | `prefs/price` in the store: `{checked: [{at, name, base, rarity, text, price, least}]}`, the newest 20 | The page. Opened again they are priced anew |

## Rules

- The trade link searches for the lines that carry the price (`comparable()` in `price_page.py`), on any base of the kind, so the cheapest results are real competition.
- One way of pricing: `item_value.py`. What the page should say differently changes in `price_page.py`, never in JavaScript.
- The big price is what items like it ask. Only "to sell within a day" rests on sales, the owner's own.
- A line that no saved listing has is named as not priced, never as worthless. Above all that is saved, the price is a minimum.
- Prices are whole numbers of one currency, as the game takes them. The page opens no trade search by itself.

## Limits

- Rare gear only. Jewels, tablets, magic and plain items have no estimate; uniques, gems and currency show poe.ninja's price, a unique at any roll.
- The first item of a visit takes about 7 seconds on a PC, later ones under a second. The first visit after new prices reads about 13 MB and one slot, up to 6 MB. A phone reads them only when an item is pasted.
- Copying from the game needs the installed app on the PC, like the recorder.
