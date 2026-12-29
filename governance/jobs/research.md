# Research jobs: mechanics, items, patches, library pages, in-game tests

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/ask.py` | Items, mechanics, builds, prices, tests and verdicts, each with source and confidence | `unavailable` means not readable here, not that it doesn't exist |
| `python tools/find.py "<question>"`, then `--open <n>` | The whole library, best source first | Matches words, not meaning. Prices, modifiers and listings aren't in it |
| `python tools/find.py --uniques --for "<build>"`, `--node "<name>"` | Uniques by what they do; one passive's PoB results | A unique marked `UNEVALUATED` has no published stats |
| `python tools/event_pairs.py "<event>"`, `--for "<piece>"`, `--uncapped` | New combinations: what makes an event happen fast (also a weak skill, a downside, a hit on yourself), beside what goes off on it | Reads words only: no proof that two things work together or are strong |
| `python tools/db.py sql "<select>"`, `tables` | Any question over all game tables at once, such as every monster with a resistance over some life | Only what the tables hold. Read the columns first: `tables <name>` |
| `python tools/table_model.py`, `keys`, `unmatched` | Whether every table has real keys; which names fit nothing | Not whether a value is right, only that what it names exists |
| `python tools/records.py sql "<select>"`, `tables`, `id <old id>` | Any question over saved prices, verdicts, combos, PoB runs, gaps and the meta; which row an old id means | Only what was saved. The ladder is as old as its last capture; job logs need `sync --logs` first |
| `python tools/metrics.py`, `tool <name>`, `changes`, `job` | Which steps of the tools are slow or fail, and what a change did | Not what an agent does between commands. Runs before 29 December 2026 have no steps |
| `python tools/blind_pick.py pack`, `score <tool>` | Whether a changed tool really recommends better things: a judge picks without knowing which version made what. The judge's own job is proven by `show <id>`; `amend` takes back a wrong fault | Slow for small changes: only when results trade one thing for another |
| `python tools/get.py [<kind>]` | Fetching game data this copy lacks, one kind at a time; without a name it lists them | No ladder without a browser capture, no trade search; weights only when asked for |
| `python tools/official_notes.py list\|fetch` | Official patch notes. **On hold**: don't run it until the owner approves a source; they paste the notes | Only the official notes |
| `python tools/land.py add <drafts>`, `index`, `merge` | Putting pages into the library: ids, file names, index rows, and ids two branches both took | Judge a claim, or sort a source for you |
| `python tools/gaps.py log G-<slug> ...` | Recording a web lookup | Doesn't fill the gap |
| `python tools/owner_questions.py add\|answers\|done` | Asking the owner what no source settles, on the Questions tab of their app. `now` shows what they answered | Look first and say where. Only if the answer changes a build, craft or price. "Just figure it out" means decide yourself, "I don't know" means never ask again |
| `python tools/owner_tests.py add\|result` | Putting a test and its result on the Questions tab of the owner's app. `example` shows the format | Only for a build the owner picked, where no firm answer exists |
| `python tools/app_menu.py save\|set\|hide` | Putting a page on the menu of the owner's app | A new page needs no publishing; a view of its own does |
| `python tools/wombgifts.py rank` | What a wombgift is worth with each found tree | "guessed" = share resting on estimated odds |
| `python tools/atlas_trees.py plan [<farm>]` | Which atlas points to take first for a farm, and what to pick | Orders and picks are judgement unless `basis` names a guide; the game can't import a tree |
| The item recorder (`projects/test-lab/app/README.md`, "Recording items with Ctrl+C") | Getting items from the owner: gear, gems, crafts. Put up a list, they press Run, Ctrl+C on each item, Save | Only what the game copies: no stash place, no worth. Two identical items count once |
| `python tools/map_times.py show` | How long the owner's own maps took, by character and area level, with deaths. SQL: `records.py sql` on `map_run` | Whether a map's boss died, what its waystone rolled, or what dropped. The character is empty where the log never named it |
| `get_decorations`, `save_decorations` (`python tools/decorations.py`) | Which hideout decorations exist, what the owner has, sizes | Only what the owner showed is known as theirs; sizes only where measured |
| `get_hideout`, `save_hideout`, `set_hideout_piece`, `check_hideout`, `make_hideout_file` (`python tools/hideout.py`) | A hideout layout: read it, change it, check it, write the file. `preview` draws it: look at that before the owner gets the file | How it looks in game, the hideout's own trees and rocks, the edge of any hideout but the Alpine Plateau, portals of any map device but the Throne of the Ruler |
| `python tools/database_page.py` | Filling the Database section of the owner's app; runs by itself after a job | It only copies tables: for a question use `db.py sql` or `records.py sql` |
| `projects/test-lab` | Reading an in-game test from logs, clipboard, screenshots and frames | Never reads the game's memory |

## Rules

- Library first. Then the web, only to confirm or fill a gap, and every web lookup of game data is logged in the same session
  (`gaps/README.md`).
- **Does it change what an agent would build, craft, price or play?** Only then does it go in the library. Most answers don't
  need a page: give the answer, leave the lookup in the log, and finish.
- **Pipeline:** land the source raw, sort its claims, then curate (`governance/pipeline.md`, `review.md`). New pages go in as
  `reviewed: pending`. Raw entries never change. A gap that passes the test: fill a small one now; a big
  one gets a `status.md` line and a "Library gap" report to whoever started you.
- Where the library and your memory or the web disagree, the library wins until a new source is landed raw. Report it.
- **Proof, not guesses:** a lead isn't an answer until it is shown. Mark inference, never invent a number, and write
  `unknown` only after saying where you looked.
- **Close every question** with the best-evidenced answer and how sure you are: library, game text, PoB source, client files,
  dev posts, community tests. If only the game can settle it, add the exact test (`governance/testing.md`): two hypotheses,
  control and variable runs, fixed conditions, numbered steps, a threshold, read from hard data and never by eye.
- Ladder data: weigh notable creators above raw popularity (decision 0013).

## Save what you learned

The answer is the result: `finish research "<result in a line>" --run "<command>" --skip saved="changes no build, craft, price or play"`.
Did it pass the test? Then finish with the library page, and name the raw entries and the gap it filled in `--saved`.
