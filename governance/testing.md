# In-game tests: hard data and the scientific method

The owner (2026-12-21): when a question needs a test in game, Claude must read the
result from hard data, not from the owner eyeballing it, and every test needs a
full scientific method: control runs, fixed conditions, explicit steps.
Decision: [0011](../decisions/0011-data-driven-in-game-tests.md). Tools:
[projects/test-lab](../projects/test-lab/README.md) (P-test-lab).

## Rules

1. **Answer first, test second.** Exhaust game text, PoB source, datamined
   files, dev posts and community tests before asking for a test. The protocol
   states the best-evidenced answer; the test confirms or overturns it.
2. **One protocol per question**, from
   [templates/test-protocol.md](templates/test-protocol.md), saved in
   `projects/test-lab/protocols/` with a `T-NNNN` id and an index row.
3. **Two hypotheses that predict different numbers.** A test that can't tell
   them apart is not ready.
4. **Control and variable runs**, changing exactly one thing, at least 3
   repeats each (more when the control spread is wide). The control's spread
   is the noise; an effect must clear it and the stated threshold.
5. **Fixed conditions** written down and checked in the data (a Ctrl+C copy
   of the gem or item at the start of each run, the area level from
   Client.txt, the same enemy type).
6. **Hard data only**, read by a tool:
   - Client.txt (the game's log): area and area level, level ups, deaths,
     NPC dialogue (the owner has `output_all_dialogue_to_chat=true`), chat,
     passives, and "Screenshot saved." on every F8, all with a millisecond
     clock. F8 is the step marker.
   - Clipboard: Ctrl+C (Ctrl+Alt+C for mod tiers and ranges) over an item or
     gem copies its exact text; the app saves each copy.
   - F8 screenshots: character sheet, tooltips, menus, read by OCR.
   - Screen regions or Game Bar recordings: numbers above the globes, the boss
     life and stun bars, buff icons, read frame by frame.
   - PoB or the in-game build export, for the fixed setup.
   Claude may also look at frames itself for presence/absence of an icon,
   but must save the frames it judged and say which.
7. **No memory reading, no input automation, nothing that touches the game
   process.** See decision 0011 for why no memory approach is safe.
8. **The owner's steps stay minimal**: the owner picks the test in the test
   pool app and follows it (projects/test-lab/app/README.md). A ready protocol
   gets a file in `app/pool/`, copied to their PC, only when it decides
   something about a build the owner has picked (owner, 2026-12-22: most of these do not matter enough to run). Any other goes to `app/pool/parked/`,
   and its best-evidenced answer is used until the owner picks that build. Claude fetches
   the result folder (`PoE2 tests\results\` in their harness folder), runs the analysis
   and reports the verdict with the numbers.
9. **Results are knowledge**: land each finished test raw (`source_type:
   in-game`, the protocol id, the session folder names, the numbers), then
   update the sorted note and curated page it settles.
   Name the result folder in the raw entry's `source_url`: that makes it a
   saved capture.
   Then set the protocol's `known_by`, which search prints beside its status:

   | Label | Meaning |
   |---|---|
   | `in-game measurement [R-NNNN]` | a tool read it from a recording, screenshot, log or copied item text; the raw entry is required |
   | `PoB result` | PoB calculated it |
   | `theoretical` | worked out from game text or data |
   | `unverified` | assumed, a player's word, seen by eye, or nobody has checked |

   Give parts their own label when they differ: `A: unverified (seen by eye);
   B: in-game measurement [R-0335]`. "Answered" alone doesn't mean it was run.
10. **Score PoB against it**: when the test measures a number PoB also
    predicts (damage, hits, rates, recovery), add a `measured` row to
    `ledgers/predictions.jsonl` with PoB's number for the same file and
    config (`python tools/ledger.py add predictions ...`,
    ledgers/README.md section 2), so later threads can correct PoB.

## Claude's loop for one test

1. Write or update the protocol (template), with the hypotheses and
   thresholds. If it decides something about a build the owner has picked, add its
   `app/pool/` file, run `tests/test_pool.py`, and copy the file to their PC;
   otherwise put it in `app/pool/parked/` and stop here.
2. When the owner says done: list `PoE2 tests\results\` in their harness folder
   (`device_list_dir`) and stage the run folders (`device_stage_files`), or
   run `testlab.py` in the linked machine's shell where the folder is mounted.
3. `python testlab.py session <folder>` for the overview, then the protocol's
   analysis commands.
4. Check the fixed conditions in the data (gem copies match, same area level,
   control spread inside the limit). If they fail, the run is void: say why
   and what to redo.
5. Fill the protocol's Result, land it raw, update the library, close the
   status.md line.
6. Add the PoB-vs-game row (rule 10) and, if the test belongs to a build,
   the build post-mortem's "In game" section (the private `ledgers/postmortems/`).
