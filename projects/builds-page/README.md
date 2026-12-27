# Builds page: the owner's builds as a view of their app

Id: `P-builds-page` · Status: active

## Goal

The owner finds a build, compares up to three, reads one in full (gear, skills, passives, what it leans on) and takes its files, on a phone and on a PC. Nobody edits the page for
a new or changed build: it reads the data each time.

## Layout

| File | What it is |
|---|---|
| `page/builds.js`, `page/builds.css` | The view, `Views.builds`: mounted by the owner's app, which gives it reading, addresses, the menu, the back button and the shared look |
| `tests/` | `test_builds_view.py` runs `test_view.js`, the view in Chromium with made-up builds (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

Addresses: `#builds`, `#builds--<build>--<overview, gear, skills or passives>--<version, from 1>`, `#builds--compare--<build>.<version, from 0>--...`

## Where each thing comes from

`python tools/build_data.py` writes `build-gallery/data/` in the private folder, and `python tools/task.py finish build` calls it for the build it checked.

- Numbers, gear, skills and passives come from PoB. The state (Checked, Conditional, Not checked, Failed) comes from the build's receipt.
- Words, the average on a boss, buttons and travel speed come from `build-gallery/gallery.json` (format: `python tools/build_view.py --help`).
- A dev file nobody wrote an entry for shows with PoB's numbers only.
- Saving a file needs the app to declare the `downloads` capability. Without it the page offers the share code only by copying.
- What a build leans on is told for a player, never in the check's own words: what has to be true, the damage if it is and if it isn't. General sentences are
  `LEANS` in `tools/build_data.py`; an entry's `leans` goes before them, and `low` is the damage shown beside the headline. Write both for a new build that
  rests on something untested. Lower numbers without a measured one are the headline times the share PoB's Full DPS keeps, so they are estimates.
- `dropped` hides a build unless the owner asks for dropped ones, `fault` marks a known error, `yours` marks the builds the owner picked.

## Limits

- The minimums in `LEAST` in `builds.js` are the owner's. Change them there when they change them.
- "One button on maps" reads the first word of `buttons`, so start that text with the number.
- Damage is the typed average on a boss, else PoB's Full DPS: two builds can be compared on different measures. The page says so.
- Agents on this sub-project form their picture of the game from the library first and cite harness ids (`governance/agent-brief.md`).
