# Craft planner: the owner's crafts as a page

Id: `P-craft-planner` · Status: active

## Goal

The owner sees what to craft now, ticks off what is bought and made, opens any recipe and is warned about old prices. Nobody edits the
page for a new craft: it reads the list of crafts itself, each time it is opened and every five minutes while it is open.

## Layout

| File | What it is |
|---|---|
| `page/index.html` | The page, published as a private Claude artifact (capabilities `files`, for the project that holds the private folder, and `db`, where `mine` and `status` are read and written by the owner only) |
| `tests/` | `test_craft_planner_page.py` runs `test_page.js`, the page in Chromium with made-up crafts (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

Keep the artifact's link outside the repository.

## Where each thing comes from

| On the page | Source, in the private folder |
|---|---|
| Recipes, steps, list prices | `crafting/steps.json`, read as it is |
| Trade links, what they ask for, material prices, item types, age limits | `crafting/doc/page.json`, written by `python tools/craft_doc.py build --out <private folder>/crafting/doc` |
| The to-do | `next` in `steps.json` (`id`, `count`, `since`, optional `note`), plus what the owner added. A row they finished or put off comes back only with a newer `since` |
| Links to other pages, at the top | `pages` in `steps.json`: a name and an address |
| Ticks, counts, what is done | the page's `mine` collection, a document per craft. `status/last` says whether the owner's page could read the lists |

- A craft in `steps.json` shows at once. Until the next build its links read "link on its way". A link made for an older search is never shown.
- `priced_at` is when a craft's sale prices were last read, or when it last sold. Prices are marked old after 12 hours and out of date after 24,
  the limits measured in `tools/prices.py`. Set it again after every new reading, also when the price stayed the same.
- Quantities are written for the number in the first `buy` row, and the page scales them to the number the owner wants.

## Limits

- The page can't read new prices. It copies a request that names the crafts, for the owner to paste to an agent.
- "Done" means listed. What sold is on the owner's listings page ([my-listings](../my-listings/README.md)).
- Agents on this sub-project form their picture of the game from the library first and cite harness ids (`governance/agent-brief.md`).

After a change under `page/`: run the tests, then publish the file over the same artifact.
