# Craft planner: the owner's crafts as a page

Id: `P-craft-planner` · Status: active

## Goal

The owner sees what to craft now, ticks off what is bought and made, opens any recipe, is warned about old prices, and keeps their listings there. Nobody edits the
page for a new craft: it reads the list of crafts itself, each time it is opened and every five minutes while it is open.

## Layout

| File | What it is |
|---|---|
| `page/index.html` | The page, published as a private Claude artifact (capabilities `files`, for the project that holds the private folder, and `db`, where `mine`, `items` and `status` are read and written by the owner only) |
| `page/listings.js` | The Listings view: `Market` puts the last check together with what the owner pasted and marked, `Listings` shows it |
| `app/planner.js`, `app/listings.js`, `app/planner.css` | The same as two views, `Views.crafts` and `Views.listings`, for the owner's one app, whose shell gives them files, store, addresses and toasts. Load `listing.js`, `listings.js`, `planner.js` in that order. The app is live since 27 December 2026; `page/` is the page from before it, kept until the owner is settled in the app |
| `app/sim.js` | The simulator's rules: what each material does to an item, chances, and playing a walkthrough. No data, no page; also runs in Node |
| `app/sim-view.js`, `app/sim.css` | The guided run of an item on a craft’s page (`live`), the bench and own crafts. Load `sim.js`, `batch.js`, `sim-view.js`, then `planner.js` |
| `app/batch.js` | Several items of one craft at once: which item a press or a copied item is about, and the card that covers them all. Load before `sim-view.js` |
| `app/proof.js` | The numbers behind a recipe: per step the wanted line's weight in the pool, chance, tries and currency to hit. Plays the walkthrough 400 times, always with the same dice; also runs in Node |
| `app/rules.js` | What the crafting tables (`schema/craft.sql`) say, made by `python tools/craft_sim.py rules`. Load before `sim.js` |
| `finder.js` | The route finder's engine for `tools/route_finder.py`, in Node, with the rules of `sim.js`. Not part of the page |
| `app/recipe.js`, `app/recipe.css` | A craft’s page: a track (Buy, the steps, Sell) and one card for what to do now, with the item beside it. Every step, the costs and odds, every line of the base, practice and the counter are folded under it. A step says its chance in one line; its weights and costs open from there. A craft without a walkthrough shows its written steps and why it has no odds. Also what each craft leaves over, for the to-do. Load `proof.js`, `recipe.js` after `sim.js`, before `planner.js` |
| `walkthroughs.json` | The examples every copy of the toolkit has |
| `../my-listings/page/listing.js` | Reads a copied item. Published beside the page as `listing.js` |
| `tests/` | `test_craft_planner_page.py` runs `test_page.js`, the page in Chromium with made-up crafts, `test_app.js`, the views in the stand-in `app_shell.html` and `app_shell.css`, and `test_sim.js`, the simulator with a made-up item type (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

Keep the artifact's link outside the repository.

## Where each thing comes from

| On the page | Source, in the private folder |
|---|---|
| Recipes, steps, list prices | `crafting/steps.json`, read as it is |
| Trade links, what they ask for, material prices, item types, age limits | `crafting/doc/page.json`, written by `python tools/craft_doc.py build --out <private folder>/crafting/doc` |
| The to-do | `next` in `steps.json` (`id`, `count`, `since`, optional `note`), plus what the owner added. A row they finished or put off comes back only with a newer `since` |
| Links to other pages, at the top | `pages` in `steps.json`: a name and an address |
| Listings, sales, prices to tell | `sales/my-listings/page.json`, written by `python tools/my_listings.py check` and `advise` after a read of their listings |
| Pasted items, prices they set, what they marked | the page's `items` collection, a document per item: the fields of [my-listings](../my-listings/README.md), plus the states `waiting` (for a price) and `gone`, and `marked`, when the owner last touched it |
| Ticks, counts, what is done | the page's `mine` collection, a document per craft: `got` holds how many of each thing are bought (`true`, from before 26 December 2026: all), `off` that it was put off. `short` lists each time too few bases were for sale (`at`, `base`, `got`, `wanted`, `most`): read it before setting the next batch size or price cap. `status/last` says whether the owner's page could read the lists |

- A craft in `steps.json` shows at once. Until the next build its links read "link on its way". A link made for an older search is never shown.
- `priced_at` is when a craft's sale prices were last read, or when it last sold. Prices are marked old after 12 hours and out of date after 24,
  the limits measured in `tools/prices.py`. Set it again after every new reading, also when the price stayed the same.
- A mark the owner made after a check wins over it; the next check wins over older marks. Sold comes only from their mark or the sales history. A
  listing that a check no longer shows goes to "Not on sale at the last check".
- An item up for 8 hours that was never cut, without a price from `advise`, gets a fifth less as a suggestion.
- The Listings view names an item by its skill levels, base, damage and strongest lines (`Market.label`), since several share a base, and shows the name written on it first, with a button that copies it. The
  name comes from the check's `name` column or a pasted copy; without one the button copies a line no other listing has (`Market.find`). Sold and missing items are under History; items that read the same share a row.
- Finished crafts come in with the item recorder too (Add item, Run, Ctrl+C in the game, Save): the list `lists/finished-crafts` in the store. The page puts each item with those waiting for a price and
  writes the save it took as `taken`, so that nothing comes in twice and the next Run starts an empty list. `my_listings.py save` makes every item, and each roll, a row of the records database (`my_item`, `my_item_roll`).
- Listings is a list with the opened item beside it, or over it on a phone. "Do now" above it holds prices to change and items without a price, and is gone when there is nothing to do. An item can be pasted anywhere on the page. "Taken down" saves `down`, so that an item the last check still showed waits for a price at once.
- "Not enough bases" cuts a craft to the bases the owner got, or puts it off and offers it again after 4 hours (a guess, not measured).
- `outs` in a craft are its ways out, each shown at its step, beside the buying or beside the selling (`tools/craft_doc.py template`). One at a step
  with a `worth` is also offered under "List a result".
- Optional in a craft: `unit` (`tries` or `made`; an `amount` with "batch" or "tries" means tries) and `rounds`, the most rounds, which adds a counter.
- A finished item is priced by the craft's `prices` table (or `worth`, or `sells`). Every row counts, also one in chaos and the "below" row, so nothing stays without a price. In
  the top quarter of a row the price leans towards the next row's: 599 damage is priced close to 600, not like 550. Such a price, and one from a row that says "guess", is marked as a
  guess, with a "Look it up" link: the craft's own search whose damage range holds this item (else `finished`), from just under its damage. Under half a div it is shown and listed in chaos.
- A finished item goes back to the rune step when the walkthrough has a rune for a socket that is still free (`Sim.lacking`), and is priced with it in. "Sell it as it is" leaves it out.
- The to-do has one line and one button for each craft, and its button opens the part of the page that comes next. It counts a base at its top price. A craft’s average cost and what it leaves over come from its walkthrough and price table; without either it says "by the hit".
  The sentences above the list give cost and profit of the same crafts, those with worked-out figures, and name the others apart. Items already made are in neither number.
- Optional: `no_odds`, why a craft without a walkthrough shows no chances, as the end of a sentence.
- Quantities are written for the number in the first `buy` row, and the page scales them to the number the owner wants.

## The craft simulator

| Data | Source, in the private folder |
|---|---|
| Lines, odds, essences, runes, material prices, the examples | `crafting/sim/`, written by `python tools/craft_sim.py build`. Again after a patch, `get.py weights` or a change to the examples |
| Walkthroughs of the owner's crafts, by craft id | `crafting/guides.json`. `craft_doc.py build` writes the usual weapon recipe (`"made_by": "recipes"`); others by hand, then `python tools/craft_sim.py check` |
| Recorded crafts (`own-<name>`), and where a real item is (`run-<id>`, and `run-<id>--2`, `--3` and so on for the others of a batch; one with `example: true` and no uses is an empty place) | the app's `walks` collection. Practice and the bench stay on the device |

A walkthrough with no `steps` and a `later` text is an item saved for later: the to-do lists it with that text.

A walkthrough: `base`, `ilvl`, `goal`, `budget` (stop after so many div), `worth` (`[[least damage or defence, div]]`, best first; without it the
craft's price table), `sells` (for a craft priced by its lines: `[{if, row, price}]`, the first that holds: how the row in the price table starts, and a
pattern for the price in it when it isn't the first number), `start` (`rarity` and `mods`, a condition for each line, with `made: "soul"` for one that Medved's Tending opens, or `paste`, a copied item, with `worth`, what it sells for as it is) and `steps`. A step:

| Field | Meaning |
|---|---|
| `id`, `title`, `check`, `why` | Its name, what to look at before the click, the reason |
| `use`, `omens`, `count`, `also` | The material (`Reveal` for the Well of Souls), omens switched on, how many, other materials it takes |
| `gives` | For an essence or alloy: part of the line it adds, compared with the game tables |
| `mark` | The lines a forgemark or Bloodvial marks: a line condition, `n` at most. `more` `{if, mark}`: others too, on an item that `if` holds for |
| `hold` | The forgemark is only put on, and the reforge comes with a later forgemark step, which turns every mark at once and pays only for new ones. A marked line reads as `made: "mark"`, and a bone can land again |
| `first`, `past`, `leave` | `{if, go, not}`: an item that `if` holds for goes to an earlier step first, and `not` is said of the others there. Where that step is passed over to. `[{if, say, go}]`: buttons to leave a step undone |
| `when`, `skip` | The item is ready for this step (used to place a pasted item); the step isn't needed |
| `take`, `else`, `gain` | At a reveal: `"damage"`, or line conditions in order; if none fits `"low"` or `"high"` (lowest, highest level) or `"damage"`; the least gain that saves the reroll; `ele` as above |
| `values` (of the whole walkthrough) | `[{if, worth, ele}]`: finished items that `if` holds for sell by a table of their own, the first that fits, and the rest by the craft's. `ele`: what a point of fire, cold or lightning damage counts for in it |
| `keep` (of the whole walkthrough) | `[{if, say, worth}]`: an item worth far more as it is than the craft counts on. It stops with `say` before anything is used on it, and the rest of a batch goes on. Set it wherever a start can come with a line that sells for more by itself |
| `over`, `limit` | A rune that goes over one that is there. `{spent, go, say}`: once that much is spent in all, or since step `since` was first reached, go there instead |
| `want` | The lines the step is after: the target on its card, and the chance shown first. Without it: the lines named by its `take` or by the outcomes in `next` that go on |
| `next` | `[{if, say, go}]`, the first that holds. `go`: a step, `again`, `next`, `new` (another base), `done`, `stop`. `miss: true` on an outcome that goes on but isn't what the step is after |

A line condition: `is` (its text with # for numbers), `has`, `min`, `sum`, `tier` (at worst), `level`, `side`, `made` (`roll`, `craft`, `abyss`, `blood`, `mark`), `locked`,
`any`, `all`, `not`. An item condition: `open`, `full`, `rarity`, `damage`, `defence`, `count`, `line`, `last` (what just landed), `lowest`, `score`, `second`, `any`, `all`, `not`,
or a line it has. `app/sim.js` says each in full above `fits` and `holds`.

What a craft starts from comes from the searches of its `buy` rows, never from the walkthrough's `base`, which only stands in for practice and averages: a search with a
`category` and no `item` means any base of that kind, and any of them can be pasted. A `bases` text on the row says which bases work or are better. The averages then follow the base of the
owner's first item, and the odds of a step that of the item itself.

A craft asks for the owner's item first: pasted, or by hand, where only the lines that differ between bases are asked for (`start`). Made-up items are for
practice; a walk saved with `example: true` and some uses is from before that, and its page says that the item isn't the owner's. The game always wins over
what the page expects to land: any line can be entered at a step, picked or as typed, a line of the same kind on the card is then asked for again, and each
line on the card can be changed.

A copied item (Ctrl+C in the game) can be pasted anywhere on a craft's page: it is placed at its step, and a new base after a finished item starts the
next one. A step that goes on the same way whichever line lands says "any suffix is fine" and takes one press; the line can be entered there too.
What the item already has is passed over (`Sim.had`): its rune or one as good, the line of an essence, a bone or a forgemark, full sides. With another rune
in every socket the step says what the new one adds and lets it stay. A step the item doesn't fit can always be passed or the craft ended there.
At the end one press lists the item, counts it as made and starts the next. Listing the last one wanted finishes the craft (`listed` in `mine`
counts them for crafts without a walkthrough); crafts counted in tries or rounds are finished by hand on the Sell card.
On a finished item the page works out whether one more forgemark pays by the price table, and offers it as a step of the item's own run (`extra`).
### Several at the same time

A craft with more than one item left to make covers the whole batch on one card (`app/batch.js`); with one left, or for crafts counted in tries or rounds, it is the
page of one item. Every item is a run of its own, so all of the above holds for each of them.

- Start: each item is shown once, in any order. It starts by itself when all are there, or with fewer on a press; one shown later joins in.
- At a reveal the page says "Take" or "Reroll" once all three lines are in: it plays the rest of the walkthrough with each line and with what a reroll would bring, and compares what the finished item lists for. A craft that is after one named line, or has no prices, goes by the step's `take`, `else` and `gain`.
- When the page has lost track, "Paste them all again" empties the batch and each item left is pasted afresh, one by one or several in one text; the page finds the step of each. Undo brings the old batch back.
- The card is about the items furthest behind, and stays until the last of them is entered. A line under the track says how many items are at each step, and those steps are tinted.
- A step that ends the same way for every item is one press for all, or for some of them. Otherwise each item has a row: paste it, or press what came of it.
  Where the items differ (the line to mark, sockets, a rune that can stay), the row says so.
- A copied item finds its row by its own name once it is rare, before that by the lines that were read from it, less what the step takes away (`fits`). Lines entered
  by hand may have other numbers. An item that is none of them is refused, and a new base takes a free place or that of one that has to start over.
- A step can be for some of them only: a weak line from the bone is marked and gets a second bone (`redo` in a craft of `steps.json`: `{physical, flat, elemental}`, the least
  that is kept), while the others are listed under it as good enough and wait. An item that was already past that step is sent back to it when its walkthrough learns this.
- "See it" opens one item's own card, and "Only this one" keeps it there. Undo takes the last action back on every item it changed.
- Sell: a price for each by the table, which can be changed, and one press lists all of them; one without a price goes to the listings to be priced.

On a PC each step asks for a paste, with entering by hand a press away; on a touch screen what is entered by hand is all it shows.

- Bone reveals: one of the three lines is always from the bone's own list, and each other one is in about 10% of cases (5 to 20% shown as a range), counted on 32 real
  reveals (crafting/desecration-and-forgemarks). Which of the bone's own lines it is counts as equally likely: nobody publishes their weights.
- Types without weights (swords, axes, flails, claws, armour with three attributes) practise with those of a similar type and show no chances.
- Not in it: corruption, sanctifying, catalysts, quality steps, recombining.

## Limits

- The page can't read new prices. It copies a request that names the crafts, for the owner to paste to an agent.
- Listings are matched by base, item level and modifiers. A result added from a recipe has no modifiers, so it is matched by its price and base.
- Agents on this sub-project form their picture of the game from the library first and cite harness ids (`governance/agent-brief.md`).

After a change under `app/`: run the tests, then publish the app (`projects/app/README.md`). After a change under `page/`: run the tests, then publish the three files over the same artifact.
