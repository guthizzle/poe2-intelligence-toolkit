# Gear page: what the owner already has

Id: `P-gear-page` · Status: active

## Goal

The owner sees every item they have, by slot, with its rolls. Every build counts those items as free, so a plan buys only what is missing.

## Layout

| File | What it is |
|---|---|
| `app/gear.js`, `app/gear.css` | The view, `Views.gear`, for the owner's [app](../app/README.md). Address: `#gear` |
| `tests/` | `test_gear_page.py` runs `test_gear.js`: the view in the app in Chromium with made-up gear. `node test_gear.js <gear.json> <folder>` takes pictures of the real page |
| [refs.md](refs.md) | Library pages used |

## Where each thing comes from

| Data | Where | From |
|---|---|---|
| Items and rolls | Tables `owned_item` and `owned_roll` of `db/records.sqlite`, one row for each item and for each roll. Saved as `gear/items/<id>.json` in the private folder | `python tools/owned.py add`, `say`, `gone`, `marks`, and `characters.py save` for what a character wears |
| What the page reads | `app/gear/gear.json` in the private folder, a copy of those rows with pictures | `python tools/owned.py page`; every command above runs it |
| Items just recorded | `lists/<id>` in the app's store, once it has `savedAt` | The Ctrl+C recorder (`window.Recorder`). The page reads them itself, without a picture, until an agent runs `owned.py add` on the document |
| Items marked as gone | `prefs/gear` in the store: `{gone: {<id>: <time>}}` | The button on an opened item. An agent takes them over with `owned.py marks <file>` |

**Before a build job:** save each `lists` document and `prefs/gear` to a file, run `owned.py add` and `owned.py marks`, then plan. An item
copied again after it was marked as gone is back.

## Limits

- Every item has an `account`. Only that of the job's account is free (`tools/accounts.py`); a list may carry its own `account`, else say `owned.py add <file> --account`.
- An item's id is a hash of its text, worked out the same way in `gear.js` and `owned.py`: change both or neither.
- What a character wears is as old as its last reading. Items on sale are left out.
- One table holds every recorded list: `list` names the one an item came from.
- Two items that are the same to the letter count as one.
