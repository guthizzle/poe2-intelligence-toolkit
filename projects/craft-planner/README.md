# Craft planner: crafts and listings in the owner's app

Id: `P-craft-planner` · Status: active

## Goal

The owner picks a craft their money can take, sees how it can go, makes it one step at a time with a way on after every miss, and sees what it really brought.
Their listings are kept there too.

## Layers

| Layer | What | Where |
|---|---|---|
| Storage | Saved crafts, their places and what they rest on; real tries | `craft_run`, `craft_try` and the tables beside them in the records database (`schema/records.sql`). What materials do: `schema/craft.sql` |
| Logic | Finding a craft, pricing it, ranking | `tools/craft.py`, with `route_finder.py`, `craft_market.py` and the engine here: `finder.js` (every way from every start), `sim.js` (how a use plays out), `rules.js` (made from the crafting tables by `python tools/craft_sim.py rules`) |
| Serving | For the app: `app/crafts.json.gz`, written by `tools/craft_page.py` after each `find` and `tried`. For agents: `craft.py`, `get_crafts` | nothing reads the app's file back |

| File | What it is |
|---|---|
| `app/crafts.js`, `app/crafts.css` | The Crafts view: what is offered, how a craft can go, results. Its older making screens stay, not shown, until `tools/craft_follow.py` reads the new ones |
| `app/screens.js`, `app/screens.css` | The screens a craft is made on: the list, buy and check a base, several made at once, a reveal, on sale. Asks `lookup.js`, draws |
| `app/bench.js` | Which of the items being made a pasted one is, and a reveal as a short guide, best first. Draws nothing |
| `app/lookup.js` | What a screen asks about one item of any craft: read it, the next step, its results, a reveal's lines, the price. Draws nothing; asks `plan.js` or `weapon.js` |
| `app/plan.js`, `app/keys.js` | A craft that comes with its whole plan (`tools/craft_plan.py`): the item in hand is looked up by the finder's own key, and every chance comes from `sim.js` |
| `plan_run.js`, `plan_follow.js`, `follow.js`, `fuzz.js` (plays several at once carelessly), `screen.js` (reads the making screen) | The page without a browser: its figures, and the checks of `tools/craft_follow.py` |
| `desk.js` | The page in a browser beside a pretend game, for a reader who only uses it (`tools/craft_desk.py`) |
| `app/listings.js` | `Market` puts the last check together with what the owner pasted and marked; `Listings` draws it |
| `app/listings-view.js`, `app/listings.css` | The Listings view: reads the files and the store for `listings.js`. Load `listing.js` (from [my-listings](../my-listings/README.md)) and `listings.js` before it |
| `tests/` | `test_craft_planner_page.py` runs `test_crafts.js`, `test_screens.js`, `test_listings.js` (all in the app, in Chromium, with made-up data) `test_plan.js`, `test_bench.js` and `test_sim.js` |
| [refs.md](refs.md) | Library pages used |

## The Crafts view

- Addresses: `#crafts`, `#crafts--craft--<id>`, `#crafts--make--<item>`, `#crafts--results`. An id's own `--` is written `~`.
- **Pick** shows what fits the money typed, as `craft.py best` ranks it; by default the best one of each item type. The figures have titles in
  whole words (`PROFIT`, `COST`): a row above the list on a PC, on each card on a phone. Never "a try" or "1 in 10" there.
- **One craft** shows the way it goes most often. Each step lists its likeliest results; a press on one shows what comes after it.
- **The most to pay** is the start's price plus half of the profit, as a whole number of one currency.
- **Its figures add up**: middle, loses, cost and what to have ready all come from playing out the places on the page (`needs` in `tools/craft_page.py`), not from the finder's own test.
- **A loop is one box** (`Crafts.loopOf`): how many rounds, what one costs, when the craft stops paying, and in Make it "I did n more rounds". Each step says what it takes off (`Crafts.goes`)
  and a reveal says what to take (`Crafts.take`).
- **Locks that end a craft**: `blocks` names the lines that keep out what the craft is after. A pasted item with one fractured gets "Stop here" (`Crafts.dead`).
- **A place stands for many items**, so its lines are examples. A line the item had keeps its own words (`Crafts.carry`), and a pasted item brings its own (`Crafts.own`).
- **Make it** goes on by a press on what landed, or by pasting the item (Ctrl+Alt+C gives the lines and their sides). `Crafts.placeOf` finds the place whose
  counting lines are all there. An item the plan never wrote down says so and hands over a question for an agent, who answers with `craft.py next`.
- Several of one craft go step by step together: after each result the item furthest behind comes up.
- The items being made are in the app's store, `makes/<id>`: the craft as it was when it was started (a newer search doesn't change a craft in hand), the
  place, the steps done with their cost, and how it ended. **For agents:** save each finished one with `python tools/craft.py tried`, so that later prices learn from it.

## The Listings view

- Source: `sales/my-listings/page.json`, written by `python tools/my_listings.py check` and `advise`; `rates` in it is what chaos, exalted and a mirror are worth in divines.
- Pasted items, prices they set and what they marked are in the store's `items` collection, a document per item, with the fields of my-listings plus the states
  `waiting` (for a price) and `gone`, and `marked`, when the owner last touched it.
- A mark the owner made after a check wins over it; the next check wins over older marks. Sold comes only from their mark or the sales history. A
  listing that a check no longer shows goes to "Not on sale at the last check".
- An item up for 8 hours that was never cut, without a price from `advise`, gets a fifth less as a suggestion.
- An item is named by its skill levels, base, damage and strongest lines (`Market.label`), since several share a base, and shows the name written on it first,
  with a button that copies it. Without one the button copies a line no other listing has (`Market.find`). Items that read the same share a row.
- Finished crafts come in with the item recorder too: the list `lists/finished-crafts` in the store. Each item goes to those waiting for a price, and the save it
  took is written as `taken`, so that nothing comes in twice.
- Listings are matched by base, item level and modifiers.

## Limits

- The page can't read new prices or work out a new plan: an agent does, and the page has it at the next refresh.
- `sim.js` still holds the language of the old walkthroughs (`holds`, `play`, `find` and what they use). Nothing but its test calls it (29 December 2026).
- Agents on this sub-project form their picture of the game from the library first and cite harness ids (`governance/agent-brief.md`).

After a change under `app/`: run the tests, then publish the app (`projects/app/README.md`).
