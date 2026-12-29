# Builds page: the owner's builds as a view of their app

Id: `P-builds-page` · Status: active

## Goal

The owner finds a build, compares up to three, reads one in full (gear, skills, passives, what it leans on) and takes its files, on a phone and on a PC. Nobody edits the page for
a new or changed build: it reads the data each time.

## Layout

| File | What it is |
|---|---|
| `page/builds.js`, `page/builds.css` | The view, `Views.builds`: mounted by the owner's app, which gives it reading, addresses, the menu, the back button and the shared look |
| `page/tree.js` | The passive tree, `window.PassiveTree`: drawn with WebGL 2 from `tree/<version>.json` and its pictures, and only when something changes. `ground()` holds what a build doesn't change, `scene()` what it takes, `top()` the pointer, the search and the plan. Keep that split: it is what makes a press quick on a phone |
| `tests/` | `test_builds_view.py` runs `test_view.js`, the view in Chromium with made-up builds (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

Addresses: `#builds`, `#builds--<build>--<overview (Play), gear, passives (Tree) or numbers>--<version, from 1>`, `#builds--compare--<build>.<version, from 0>--...` A build with a levelling run on the [Campaign tab](../campaign-stash/README.md) has a Stash tab that goes there.

## Where each thing comes from

`python tools/build_data.py` writes `build-gallery/data/` in the private folder, and `python tools/task.py finish build` calls it for the build it checked.

- Numbers, gear, skills and passives come from PoB. The state (Checked, Conditional, Not checked, Failed) comes from the build's receipt.
- The tree and its art come from `python tools/tree_art.py`, which packs the pinned Path of Building's into `app/tree/` in the private folder. `projects/app/gather.py` puts them beside the page.
  It is drawn by Path of Building's rules (`PassiveTreeView.lua`): untaken icons at half brightness, paintings at 15% until taken, weapon sets in its colours. Only lines and
  taken passives keep a least width when zoomed out. The ascendancy sits in the middle, as in the game.
  The art is the game's own, so it never goes into Git. A build opens about 4 MB of it.
- A plan made on the tree is kept in that browser only, per build and version.
- Words, the average on a boss, buttons and travel speed come from the build's rows: `python tools/builds.py entry <build>` prints them, `save` stores a changed copy (format in `tools/builds.py`).
- Which builds are the owner's and which are dropped comes from their status: `python tools/builds.py status <build> <status> --why "..."`. The reason of a dropped build is shown on the page, so write it to the owner.
- A dev file without an entry shows with PoB's numbers only.
- Saving a file needs the app to declare the `downloads` capability. Without it the page offers the share code only by copying.
- What a build leans on is told for a player, never in the check's own words: what has to be true, the damage if it is and if it isn't. General sentences are
  `LEANS` in `tools/build_data.py`; an entry's `leans` goes before them, and `low` is the damage shown beside the headline. Write both for a new build that
  rests on something untested. Lower numbers without a measured one are the headline times the share PoB's Full DPS keeps, so they are estimates.
- `making` says how far an unfinished build is, `fault` marks a known error.

The list shows builds being made on top (`making()`: no version from level 90 up yet, or the entry says how far it is), then one line for each build. Yours shows the owner's picks and what is being made for them. On a phone a line holds only the number the list is sorted by, and comparing starts inside a build.

Play lists the steps and the skills, Gear the slots and jewels. From 1000 pixels wide the chosen one stays open beside its list (`#b-detail`); below that it opens over the page (`showTip()`).
Copy the code takes the file the version shown is in (`pob`, written by `tools/build_data.py`).

The Tree tab fits the window: from 1200 pixels wide the build's top is two rows, the tree and its list take the rest and only the list scrolls; below that the list sits under the tree (`fitStage()`).

## Limits

- Planning on the tree counts points and finds the shortest way. It doesn't change the build's damage or life: only PoB can say those.
- Radius jewels show no circle, and what a jewel grants inside one shows only where the build's own text has it.
- The minimums in `LEAST` in `builds.js` are the owner's. Change them there when they change them.
- "One button on maps" reads the first word of `buttons`, so start that text with the number.
- Damage is the typed average on a boss, else PoB's Full DPS: two builds can be compared on different measures. The page says so.
- Agents on this sub-project form their picture of the game from the library first and cite harness ids (`governance/agent-brief.md`).
