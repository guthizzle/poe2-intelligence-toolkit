# Research jobs: mechanics, items, patches, library pages, in-game tests

## How to think about a question

- **What would change?** Name the build, craft, price or play that turns out differently for each answer. None? Answer shortly and stop.
- **Write down your answer first**, with what would prove it wrong. Then look for that, not for support.
- **Read the exact words.** A rule is in its text: which skill, whose hit, "recently", "up to", "cannot". Then what PoB does with it, then what players saw. Text beats a guide, a
  file beats a memory, a measurement beats both. Older than the last patch counts as a lead.
- **Ten pages that repeat one source are one source.** Find where it began.
- **Two answers fit?** Find the case where they differ, and look there: that is also the test.
- Players' words are evidence that something works, never of how much.
- **Asked to find something?** Their examples say what kind, not where to stop: go through everything of that kind first. Then the answer, with the number it rests on, the runners-up beside it, and the
  rest ruled out in a few words each. A gain and what pays for it are ONE variant (`try_out.py "<gain>; <payment>"`). Check the reply while you write it: `message_check.py <reply> --answer --asked "..." --show <file>`.
- Stop when another source wouldn't change the answer. Say how sure you are and what it hangs on.

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/ask.py` | Items, mechanics, builds, prices, tests and verdicts, each with source and confidence | `unavailable` means not readable here, not that it doesn't exist |
| `python tools/find.py "<question>"`, then `--open <n>` | The whole library, best source first | Matches words, not meaning. Prices, modifiers and listings aren't in it |
| `python tools/find.py --uniques --for "<build>"`, `--node "<name>"` | Uniques by what they do; one passive's PoB results | A unique marked `UNEVALUATED` has no published stats |
| `python tools/event_pairs.py "<event>"`, `--for "<piece>"`, `--uncapped` | New combinations: what makes an event happen fast (also a weak skill, a downside, a hit on yourself), beside what goes off on it | Reads words only: no proof that two things work together or are strong |
| `python tools/db.py sql "<select>"`, `tables` | Any question over all game tables at once, such as monsters by resistance, what a buff gives, dialogue that is switched off | Only what the tables hold. Read the columns first: `tables <name>` |
| `python tools/records.py sql "<select>"`, `tables`, `id <old id>` | Any question over saved prices, verdicts, combos, PoB runs, gaps and the meta; which row an old id means | Only what was saved. The ladder is as old as its last capture; job logs need `sync --logs` first |
| `python tools/get.py [<kind>]` | Fetching game data this copy lacks, one kind at a time; without a name it lists them | No ladder without a browser capture, no trade search; weights only when asked for |
| `python tools/official_notes.py list\|fetch` | Official patch notes. **On hold**: don't run it until the owner approves a source; they paste the notes | Only the official notes |
| `python tools/land.py add <drafts>`, `index`, `merge` | Putting pages into the library: ids, file names, index rows, and ids two branches both took | Judge a claim, or sort a source for you |
| `python tools/gaps.py log G-<slug> ...` | Recording a web lookup | Doesn't fill the gap |
| `python tools/owner_questions.py add\|answers\|done` | Asking the owner what no source settles, on the Questions tab of their app. `now` shows what they answered | Look first and say where. Only if the answer changes a build, craft or price. "Just figure it out" means decide yourself, "I don't know" means never ask again |
| `python tools/owner_tests.py add\|result` | Putting a test and its result on the Questions tab of the owner's app. `example` shows the format | Only for a build the owner picked, where no firm answer exists |
| `python tools/wombgifts.py rank` | What a wombgift is worth with each found tree | "guessed" = share resting on estimated odds |
| `python tools/atlas_trees.py plan [<farm>]` | Which atlas points to take first for a farm, and what to pick | Orders and picks are judgement unless `basis` names a guide; the game can't import a tree |
| `python tools/map_times.py show`; `tools/hideout.py`, `decorations.py` | The owner's own maps, timed; hideout layouts: `check` and `preview` before they get the file | No boss, waystone or loot; how it looks in game |
| `projects/test-lab`; its item recorder (README, "Recording items with Ctrl+C") | Reading an in-game test from logs, screenshots and frames; getting items from the owner, instead of screenshots | Never the game's memory; only what the game copies |

## Rules

- Library first, then the web, only to confirm or fill a gap (log it: `gaps/README.md`).
- Most answers don't need a library page: give the answer, leave the lookup in the log, and finish.
- **Pipeline:** land the source raw, sort its claims, then curate (`governance/pipeline.md`, `review.md`). New pages go in as
  `reviewed: pending`. A gap that passes the library's test: fill a small one now; a big
  one gets a `status.md` line and a "Library gap" report to whoever started you.
- Sources for closing a question, best first: library, game text, PoB source, client files, dev posts, community tests.
- Ladder data: weigh notable creators above raw popularity (decision 0013).

## Save what you learned

The answer is the result: `finish research "<result in a line>" --run "<command>" --skip saved="changes no build, craft, price or play"`.
Did it pass the test? Then finish with the library page, and name the raw entries and the gap it filled in `--saved`.
