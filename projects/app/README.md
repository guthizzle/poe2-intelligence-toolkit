# Companion app: every page of the project in one place

Id: `P-app` · Status: active

## Goal

The owner opens one page for everything: what to craft next, sales, builds, guides and tools, on a PC or a phone. New pages show up in its
menu without a change to its code.

## Layout

| File | What it is |
|---|---|
| `page/index.html`, `app.js` | The shell: menu, addresses, search (Ctrl+K), pins, the start page, the guides. A private Claude artifact with the capabilities `files` (the project that holds the private folder), `db` (owner only) and `ui` |
| `gather.py` | Collects the files to publish, the passive tree's art too (`tree/`, from `python tools/tree_art.py`, and `atlas/`, from `python tools/atlas_trees.py`); `--without` leaves a view out and shows its stand-in |
| `page/tests.js`, `tests.css` | The Questions tab, `Views.tests`: what only the owner can answer, one question at a time, tests to record, and what came of both. It reads `tests/questions.json` and `tests/tests.json` in the private folder, written only by `python tools/owner_questions.py` and `python tools/owner_tests.py` |
| `page/app.css` | The shared look, "plain graphite": variables for every colour, corner and font, bare elements, shared classes. A view takes its colours only from here, item rarity (`--i-rare`) and the ground behind game art (`--pit`, `--slot`, `--frame`) included. `color-scheme:dark` on a block turns the variables in it dark |
| `page/skins/` | Styles that dress a page made on its own in the app's look. `common.css` first, then one per page. Copied to `app/pages/` in the private folder, where the app reads them |
| `tests/` | `test_app_page.py` runs `test_page.js`: the app in Chromium with made-up files |
| [refs.md](refs.md) | Library pages used |

Keep the artifact's link outside the repository.

## Adding a page

Add an entry to `pages` in `app/menu.json` in the private folder. Never put a page in the app's code.

| Field | Meaning |
|---|---|
| `id`, `title`, `blurb`, `icon`, `updated` | The address (`#guide--<id>`), the words on its tile, an icon named in `LINES` in `app.js`, the date of its content |
| `group` | An id in `groups`. A group with `old` is in the archive |
| `kind` `page` | `file`: an HTML page in the private folder with everything it needs inside it. `css`: its skins. It runs in a frame of its own; what it keeps in `localStorage` goes to the app's store, so ticks are the same on every device. `feed`: a document under `pages/` that others write; the page gets it as the message `{ feed }`, when it opens and at each change |
| `kind` `live` | `link`: another artifact, shown live inside the app, with a link where that doesn't work. For documents, and pages with their own data |
| `first` | On the start page before the owner has opened or pinned others |

`stand_ins` names the artifact shown for a section that has no view of its own yet.

## Views

A section is a script that sets `Views.<name> = { mount(el, ctx) -> { route(parts), search(), home() } }`, loaded in `index.html` before `app.js`.
Its container stays alive when the owner leaves it. The shell shows the title, the back button and toasts, and keeps the scroll position.

- `ctx`: `read(path)` (JSON in the private folder, kept; a `.gz` file is unpacked), `watch(path, fn)` (also read again every five minutes), `db` (a promise of the store, or
  null), `go(...parts)`, `href(...parts)`, `toast(text, undo)`, `copy(text, said)`, `title(text)`.
- On a phone the first four sections of `NAV` stand in the bottom bar and the others behind More.
- A view with `full: true` gets the whole width under the top bar and no margin.
- `up(parts)`, where a view has pages under pages: `{label, parts}` of the one above, for the button at the top; `null` hides the button.
- `route(parts)`: the address after the section's name. Parts join with `--`, because an artifact's address holds no slash.
- `fill(id, change)` in `ctx` changes what a guide page remembers before it opens: the [money report](../money-report/README.md) hands its number to a guide that way.
- `search()`: `[{title, sub, parts}]` for the search box. `home()`: `count` for the menu, and, where the view has them, `ids` (the to-do's craft ids, first one now), `on` (listings on sale), `asked` (their total in div) and `reprice` (`called`, the name on the item, `name`, `from`, `to`, `why`) for the start page.
- `ctx.changed()`: call it after a redraw, so the menu's counts and the start page follow. Every view is mounted out of sight at the start, so it must not need the screen to mount.
- Styles go under the view's own class. `--top` and `--bottom` are the heights of the fixed bars.

## Store

`prefs/app` holds the pins, `pages/<id>` what a page in a frame remembers, `status/app` the last file that couldn't be read. `tests/q-<id>` holds the owner's answer to a question
(`pick`: an answer's label, `figure`, `unknown` or empty, and their own words in `note`). The page can't tell an agent: save the collection with db_list and run
`owner_questions.py answers <file>`. `tests/<id>` holds what the owner marked on a test: `runs` done, and `state` (`recorded`, or `skip` when it isn't worth their time). `prefs/money` belongs to the [money report](../money-report/README.md). `prefs/womb` belongs to the [wombgift planner](../wombgift-planner/README.md) and `prefs/atlas` to the [atlas trees](../atlas-trees/README.md). `mine`, `items`, `walks` and `status` belong to the
[craft planner](../craft-planner/README.md).

## Limits

- The app reads files as the owner, after they allowed it once.
- An artifact shown live needs the owner's own access, and can fall back to a link.

After a change here or in a view: run the test, then `python projects/app/gather.py <folder>` puts the app's and the views' files in one folder, each at the path it is served at. Publish them over the same artifact.
