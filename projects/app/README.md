# Companion app: every page of the project in one place

Id: `P-app` · Status: active

## Goal

The owner opens one page for everything: what to craft next, sales, builds, guides and tools, on a PC or a phone. New pages show up in its
menu without a change to its code.

## Layout

| File | What it is |
|---|---|
| `page/index.html`, `app.js` | The shell: menu, addresses, search (Ctrl+K), pins, the start page, the guides. A private Claude artifact with the capabilities `files` (the project that holds the private folder), `db` (owner only), `ui`, `downloads` and `desktop` |
| `page/first.js` | What is painted before anything else: the picked colours, the menu, and the asked page as grey shapes (`Bones`). See "While a page loads" |
| `page/saved.js` | What the Firefox add-on saved on the owner's PC, brought in by the refresh button. See "What Firefox saved" |
| `page/hanken.woff2` | The app's font, Hanken Grotesk (OFL, `licenses/`), so that no other site is asked for it |
| `gather.py` | Collects the files to publish, Python for the browser (`pyodide/`, from `python tools/price_page.py`), the passive tree's art too (`tree/`, from `python tools/tree_art.py`, `atlas/`, from `python tools/atlas_trees.py`, and `campaign/`, from `python tools/campaign_kit.py art`); `--without` leaves a view out and shows its stand-in |
| `page/tests.js`, `tests.css` | The Questions tab, `Views.tests`: what only the owner can answer, one question at a time, tests to record, and what came of both. It reads `tests/questions.json` and `tests/tests.json` in the private folder, made from the tables `owner_question` and `owner_test` by `python tools/owner_questions.py` and `python tools/owner_tests.py` |
| `page/app.css` | The shared look, "plain graphite": variables for every colour, corner and font, bare elements, shared classes. A view takes its colours only from here, item rarity (`--i-rare`) and the ground behind game art (`--pit`, `--slot`, `--frame`) included. `color-scheme:dark` on a block turns the variables in it dark |
| [test-lab](../test-lab/app/README.md)'s `recorder.js`, `recorder.css` | The item recorder, `Recorder.mount(el, ctx)`: every list and a field for a new one, in the Gear tab; with `{id, title, why}` only that list, and with `{id, title, follow}` no list: every copied item goes to `follow(text)`. It uses the capability `desktop` (installed app on the PC, permission `full-access`, asked once per published version) and `lists/<id>` in the store. A new version that loads while the owner records stops the recorder: the items are kept and it goes on, or offers to |
| `page/skins/` | Styles that dress a page made on its own in the app's look. `common.css` first, then one per page. Copied to `app/pages/` in the private folder, where the app reads them |
| `tests/` | `test_app_page.py` runs `test_page.js`: the app in Chromium with made-up files |
| [refs.md](refs.md) | Library pages used |

Keep the artifact's link outside the repository.

## Adding a page

`python tools/app_menu.py example` shows a page to fill in, `save <file>` puts it on the menu, and `set`, `drop`, `hide` and `unhide` change it. The menu is the table `app_menu`; the app reads
`app/menu.json`, which that command makes from it, so nobody edits the file. Never put a page in the app's code.

| Field | Meaning |
|---|---|
| `id`, `title`, `blurb`, `icon`, `updated` | The address (`#guide--<id>`), the words on its tile, an icon named in `LINES` in `app.js`, the date of its content |
| `group` | An id in `groups`. A group with `old` is in the archive |
| `kind` `page` | `file`: an HTML page in the private folder with everything it needs inside it. `css`: its skins. It runs in a frame of its own; what it keeps in `localStorage` goes to the app's store, so ticks are the same on every device. `feed`: a document under `pages/` that others write; the page gets it as the message `{ feed }`, when it opens and at each change |
| `kind` `live` | `link`: another artifact, shown live inside the app, with a link where that doesn't work. For documents, and pages with their own data |
| `to` | The parts of an address, like `["money", "route"]`: the page became part of that section, so its tile, pin and old address open it there |
| `first` | On the start page before the owner has opened or pinned others |

`stand_ins` names the artifact shown for a section that has no view of its own yet. `hidden` puts a section or page away for now, `{"crafts": "why, in the owner's words"}`: it leaves the menu, the
search and the start page, its address shows why, and `ctx.off(name)` tells other views. Nothing is deleted, and `unhide` brings it back at the next opening, without publishing.

## Views

A section is a script that sets `Views.<name> = { mount(el, ctx) -> { route(parts), search(), home() } }`, loaded in `index.html` before `app.js`.
Its container stays alive when the owner leaves it. The shell shows the title, the back button and toasts, and keeps the scroll position.

- `ctx`: `read(path)` (JSON in the private folder, kept; a `.gz` file is unpacked), `bytes(path, mark, right)` (any other file; kept under the mark its index names, and `right(bytes)` can refuse one of another version), `watch(path, fn)` (also read again every five minutes), `waiting(parts)` and `bones` (grey shapes, below), `db` (a promise of the store, or
  null), `go(...parts)`, `href(...parts)`, `toast(text, undo)`, `copy(text, said)`, `title(text)`.
- On a phone the first four sections of `NAV` stand in the bottom bar and the others behind More.
- A view with `full: true` gets the whole width under the top bar and no margin.
- `up(parts)`, where a view has pages under pages: `{label, parts}` of the one above, for the button at the top; `null` hides the button.
- `route(parts)`: the address after the section's name. Parts join with `--`, because an artifact's address holds no slash.
- `search()`: `[{title, sub, parts}]` for the search box. `home()`: `count` for the menu, and, where the view has them, `title`, `lines` and `parts` (the craft to do now), `on` (listings on sale), `asked` (their total in div) and `reprice` (`called`, the name on the item, `name`, `from`, `to`, `why`) for the start page.
- `ctx.changed()`: call it after a redraw, so the menu's counts and the start page follow. Every view is mounted out of sight at the start, so it must not need the screen to mount. The open section comes first, the others one by one when nothing is waiting.
- Styles go under the view's own class. `--top` and `--bottom` are the heights of the fixed bars.

## While a page loads

- **Grey shapes or the finished page, never a third layout.** Until a view has everything that decides its layout, it draws `ctx.waiting(parts)`, or one of `ctx.bones` for a part of the page. `null` means not
  read yet, an empty list means there is nothing: never draw "nothing here" for the first. A page that changes its layout gets its shapes changed in `PAGES` in `first.js`, for a screen and a phone.
- `home()` gives `waiting: true` until its figures are true, so that the start page doesn't suggest one thing and then another.
- **Reading.** The files of the open section go first, at most four at a time. It is one at a time until the owner has allowed the app on that device, and after the files service said `rate_limited`; a failed read is tried again.
- **Copies.** A read file is kept on the device (IndexedDB `app-files`) with its revision. `watch` tells the copy first and the file after it, if that differs. A file that carries a mark (`read(path, fresh, mark)`) isn't
  read again while the mark is the same. Ticks, batches and listings are never taken from a copy: they come from the store.
- **Measuring.** `status/speed-now` (`speed-now-phone` on a narrow screen) in the store holds the last visit: `opens` (per section: when it was asked, ms until nothing was waiting, ms until nothing changed any more) and `reads`.

## What Firefox saved

The files of the project get the add-on's listings and sales only when an agent collects them, every three hours. The refresh button at the top fills that gap: in the installed app
it reads the rows on the PC itself (`page/saved.js`), finds the folder through the entry that `browsed.py setup` made for Firefox, and lays what is missing over the files it shows.

- **It only reads.** It writes nothing on the PC, starts no program of the toolkit and opens no trade page, so it never touches the trade limits or the regular check.
- **Once a minute at most.** A row is on disk the moment it was looked at and reading takes about a second; the minute saves needless reads and writes to the store. The project's files are read on every press.
- **A sale of another account than main** carries `account`; one that was written twice, because a later look could tell the account, counts once.
- **Sales** show in Listings, on the start page and in Money, and are kept in `status/fresh`, so a phone has them too. An item sold after the last check leaves "on sale".
- **Listings** show in the Database section under "Listings seen", on that PC only. Agents price from the shared rows, as before.
- **Nothing twice.** `over()` leaves out what a file has by now, so each addition goes by itself after the next check. Chaos and exalted count at today's rate until then. No seller, buyer or item id is kept in the store.
- Beside the button: when it was last read, and until the minute is over, when it can be read again.

## Store

`prefs/app` holds the pins, `pages/<id>` what a page in a frame remembers, `status/app` the last file that couldn't be read, `status/fresh` the sales the refresh button brought in. `tests/q-<id>` holds the owner's answer to a question
(`pick`: an answer's label, `figure`, `unknown` or empty, and their own words in `note`). The page can't tell an agent: save the collection with db_list and run
`owner_questions.py answers <file>`. `tests/<id>` holds what the owner marked on a test: `runs` done, and `state` (`recorded`, or `skip` when it isn't worth their time). `prefs/money` belongs to the [money report](../money-report/README.md). `prefs/price` belongs to the [price check](../price-check/README.md). `prefs/gear` belongs to the [gear page](../gear-page/README.md). `prefs/campaign` belongs to the [campaign stash](../campaign-stash/README.md). `prefs/womb` belongs to the [wombgift planner](../wombgift-planner/README.md) and `prefs/atlas` to the [atlas trees](../atlas-trees/README.md). `makes`, `items` and `lists` belong to the
[craft planner](../craft-planner/README.md).

## Limits

- The app reads files as the owner, after they allowed it once.
- An artifact shown live needs the owner's own access, and can fall back to a link.

After a change here or in a view: run the test, then `python projects/app/gather.py <folder>` puts the app's and the views' files in one folder, each at the path it is served at. Publish them over the same artifact. Take `index.html` from there too, never from a copy of your own: its `claude-artifacts-manifest` line is what lets the installed app ask for access, and `gather.py` stops when it is gone.
