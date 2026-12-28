# Campaign stash: one stash tab for a levelling run

Id: `P-campaign-stash` · Status: active

## Goal

The owner sees their stash tab and inventory as the game draws them, and for each level of a levelling run what to take out, what to put on and which
gems to socket. Everything has a place on the real grids, so the tab in the game can be laid out the same way.

## Layout

| File | What it is |
|---|---|
| `app/campaign.js`, `app/campaign.css` | The view, `Views.campaign`, for the owner's [app](../app/README.md). Address: `#campaign` |
| `tests/` | `test_campaign_page.py` runs `test_campaign.js`: the view in the app in Chromium with a made-up run (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

## Where each thing comes from

| Data | Where | From |
|---|---|---|
| The run: items, gems, currency, levels | `kit.json` in the build's own private folder | Whoever plans the run. Nothing else says what to wear |
| Sizes, level needed, item and gem text | `data/item-bases`, `data/uniques`, `data/skill-gems-1_0` | `tools/campaign_kit.py` looks them up and stops at a name it can't find |
| Stack sizes, item pictures | The pinned RePoE copy of the client's tables; poe2db's image host | The same tool, kept in `vendor/item-art/` |
| What the page reads | `app/campaign/run.json` in the private folder, pictures included; `kits.json` beside it keeps the lists themselves, `setups.json` tells the builds page what exists | `python tools/campaign_kit.py page <kit.json>`. A new plan shows without publishing the app |
| The empty panels | `app/campaign/art/` in the private folder, never in Git | `python tools/campaign_kit.py art`, from the newest client. Publish with the app |

The owner's ticks are one document in the app's store, `prefs/campaign`: `have` (by item id, or kind, name and number of the copy for gems and currency), `setup`, `steps` (by setup), `mode`.

## kit.json

| Field | Meaning |
|---|---|
| `build` | The build's id on the app's builds page (`build-gallery/data/index.json`). That page then links to this setup |
| `start` | Only where the run differs by class: `Ranger`. Where two ascendancies need their own list, the ascendancy after it: `Witch, Lich` |
| `name`, `updated`, `settled`, `note` | `note` shows under the panels until `settled` is true |
| `stages[]` | `act`, and `level`: the character's level at the END of the act |
| `items[]` | `id` (the same in every start's list when it is the same physical item), `name`, `base`, `unique`, `rarity` (when neither unique nor rare), `slot` (`SLOTS` in the tool), `level` it goes on, `out_level` (null: to the end), `replaces` (an id), `mods` (the owner's own rolls; else the unique's ranges), `sockets` (names in it), `owned`, `note` |
| `gems[]` | `name`, `kind` (`skill` or `support`), `level`, `out_level`, `in_skill` (also a skill an item grants), `qty`, `owned`, `note` |
| `currency[]` | `name`, `level` (when it is used at one, such as an uncut gem: it is then taken out and carried like gear), `qty` (null: not decided, and the page says so), `use`, `owned` |

## The rules of the layout

- One tab of 12 by 12: gear from left to right in the order it goes on, gems below by skill, currency in the last row. What doesn't fit gives gems and currency a second tab.
- One visit to the stash per act. What goes on later in the act is carried on the right of the 12 by 5 inventory, so what drops has one block of room; the tool prints the squares left free.
- Setups are modules: one list per build, and per starting class where the run differs. Loading one never touches another build's. Each build has its own stash and ticks. The starts of a build share its stash: the first one loaded has the best places, shared things keep their square and tick, extras take what is free, then a tab "More". `campaign_kit.py drop <setup>` takes one off. The page shows a picker once there are two; `#campaign--<setup>` opens one, and a build's id alone opens its first.
- What comes off lies where the thing that replaced it was, until the next visit.

## Limits

- It doesn't read the game: the level is pressed by hand.
- The tool checks levels, not attributes. Those are `build_check.py`'s job, on the build itself.
