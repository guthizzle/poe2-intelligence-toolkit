# My listings: what the owner has for sale and is making

Id: `P-my-listings` · Status: active

## Goal

Agents see the owner's items for sale and their crafts, with prices and costs, without a trade site request. The owner copies each item in game with
Ctrl+C; a page saves the text; any session reads it, also when the owner's PC is off.

## Layout

| File | What it is |
|---|---|
| `page/index.html` | The page, published as a private Claude artifact (capabilities `desktop` and `db`). Installed as a Windows app it runs checks; on a phone it shows the list |
| `page/listing.js` | Reads an item's text: price, name, and which listing it is |
| `page/ListingWatch.cs` | The clipboard reader the page builds and starts on the PC. Published beside the page as `ListingWatch.txt` |
| `tests/` | `test_my_listings_page.py` runs both JavaScript tests (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

The agent side is `tools/my_listings.py`. Keep the artifact's link outside the repository.

## How it works

1. The owner presses Check my listings, opens the tab they sell from, hovers each item and presses Ctrl+C. High beep: saved, and the text
   had a price. Low beep: saved, but no price was in the text, so it is typed into the page.
2. "Done, that was everything" marks listed items that weren't copied as `unseen`. "Done, only some of them" changes nothing else.
3. The owner marks an unseen item sold or taken down. Only that, or their own sales history, ever says sold.
4. "Add crafts I'm making" saves what is copied without a price as `making`; an item with a price is always `listed`. Rows move between
   the two on the page, one by one or all that are shown. A rare craft keeps its name while its mods change, so when it is copied
   again on sale its row becomes `listed` and keeps its cost. Cost and sale price are typed in on the row.

| `state` | Means |
|---|---|
| `making` | Being crafted |
| `listed` | On sale at the last look |
| `check` | Last known from older notes, with no copy yet. An agent may add such rows (`db_write`, `craft` true, a `note` with the source, `loose` true: its times come from notes) |
| `unseen` | Was listed, and missing from the last full check |
| `sold`, `removed` | Sold (`sale` holds the price where known), or taken down |

An agent reads the page's `listings` collection with `db_list` (`as_file` true, `limit` 1000), then
`python tools/my_listings.py save <file>` and `show`. The collection `checks` holds a row per check: `full`, `copied`, `unseen`.

## Limits

- The copied text holds the price: 22 of 22 items copied on 23 December 2026 (1.0.0c, Ctrl+Alt+C style text) ended in a line such as
  `Note: ~b/o 12 divine`. The raw text is kept in `text`.
- Two items that look exactly alike count as one; the owner sets "How many" on the page.
- A changed item (new mod, quality) is a new listing. Items merged from Ctrl+C and Ctrl+Alt+C can differ, so use one of them.
- "Up" counts from the first copy, not from when it was listed.

## Rules

- The reader looks at the clipboard only while the game's window is in front, only for text starting "Item Class:", and only during a
  check. It sends no key and never opens the game process (decision 0011).
- Listings are private data: they live in the page's database and the private folder, never in Git.
- After a change under `page/`: run the tests, then publish the three files over the same artifact.
- Agents on this sub-project form their picture of the game from the library first and cite harness ids (`governance/agent-brief.md`).
