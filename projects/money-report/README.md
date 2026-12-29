# Money report: how far a mirror is, and what sells

Id: `P-money-report` · Status: active

## Goal

One page in the owner's app that says how far they are from a Mirror of Kalandra, what they sell per day, which kinds of item sell fast, how far off our own price estimates are and whether the time of day matters.

## Layout

| File | What it is |
|---|---|
| `app/money.js`, `app/money.css` | The view, `Views.money`, for the owner's [app](../app/README.md). Address: `#money` |
| `app/route.js` | 0 to mirror, `window.Route`, drawn by the same view at `#money--route`, for a run on the crafting alt; no page links to it: the stage the crafting alt is at, what to make now, and a line per craft that links to its page in Crafts |
| `tests/` | `test_money_page.py` runs `test_money.js`: the view in the app in Chromium with made-up sales (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

`python tools/money.py` works the numbers out and writes `sales/money.json` in the private folder. `my_listings.py check` runs it after every read of the
owner's listings, so nothing has to be started by hand.

## Where each number comes from

| Number | From |
|---|---|
| Divines in the stash | Typed by the owner: no file or service we may read holds it. `prefs/money` in the app's store keeps every number typed, `{ log: [{ at, div }] }`. Sales after the last one are added. Two at least a day apart show what was spent in between |
| Whose a sale is | `tools/accounts.py`. The page switches between Main, Crafting alt and Both; each account has its own stash number (`prefs/money`, `prefs/money-crafting-alt`). Sales of unknown account count only under Both |
| A run on the crafting alt | `runs` in `prefs/money-crafting-alt`: `{ name, start, end, div }`, with the stash it began with. The mirror's progress shows while one is going |
| On sale | The last read of their listings, at the prices asked. Main's only: the alt's aren't read yet |
| Mirror price | The official exchange feed, one hour in six |
| Sold per day | Every sale the sales page gave, chaos and exalted at that day's rate. The start page counts them at today's |
| What sells fast | The owner's own listings, joined to their sales by listing id, over two weeks. A listing counts once it sold or was up for a day |
| How far off our prices are | `sales/price-error.json`, written by `tools/price_error.py` after every read of the owner's listings, from the pricing model against the owner's own sales: sold within a day supports a price, up for longer means it was too high. Its layout is at the top of `app/money.js`. Without the file the page leaves this part out |
| 0 to mirror | `zero-to-mirror/route.json`: made by `python tools/money_route.py page` from the records database (stages and tips in `schema/craft.sql`, crafts from the route finder) and never edited. A craft's steps, shopping list and trade links stay on its own page. The stage follows the crafting alt's divines. The layout is at the top of `app/route.js`. While Crafts is put away (`hidden` in `app/menu.json`), a stage shows its `plain` words and no crafts, and notes marked `craft` stay out |
| Time of day | Sales for each hour that items were on sale. A time is only named when chance alone would give such a difference less than once in a hundred |

## Limits

- What sells fast, the time of day and the price errors are learned from both accounts together.
- Gold isn't shown: nothing we may read says how much was spent.
- Sales are what buyers paid, not profit: what crafts cost isn't recorded.
- The sales page shows the newest 100. When nobody opens it for longer than that lasts, sales are missing and nothing here can tell. The page says from when the last one is.
- An item listed and sold between two reads of the listings isn't in "what sells fast".
- What is asked isn't what is paid. "Days to go" uses today's mirror price, which moves.
