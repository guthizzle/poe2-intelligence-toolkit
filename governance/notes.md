# Memory notes: what may be saved, and for how long

Agents working for one owner share memory notes that load by themselves. Every line costs every agent, and a saved result leaks into jobs that
should work it out anew. So notes hold the little that no table can, and nothing else (decision 0065).

| You have | It goes to |
|---|---|
| A game fact, a number, a price, odds | the database or library, checked; never a note |
| A build or craft: result, verdict, receipt | `builds.py`, `ledger.py`, `craft.py`; longer working notes beside the build's file as `working-notes.md` |
| How a tool works or fails | its `--help`, its job page, `gaps.py` |
| A rule of the owner that a tool can check | the check |
| A rule of the owner for the work, with their words | `python tools/owner_rules.py add`; `task.py start` prints it |
| **Anything else the owner said, decided or allowed**, in their words with the date | a note |
| **The state of work that is running**, and paths or accounts only they could tell | a note |

- **One note per subject, under 4,000 bytes, about 30 in all.** The first lines carry `name` and a `description` under 80 characters that says when to read it.
- **Look for the subject's note first and replace the line** that is no longer true. Don't add a dated line below it: history stays out.
- **The name is a subject** (`crafting.md`), never a date, a part number or a finished build.
- **The index** has one line per note, is under 4,000 bytes and holds no facts.
- **When something ends** (a build dropped, a question answered), whoever ends it deletes the note the same day, after a copy went to the archive.
- Before renaming or deleting a note, look which scheduled tasks and other notes name it.
- **Who prunes:** the thread that owns the tool gaps runs `python tools/notes_check.py` weekly and merges or removes what it flags. Two weeks without a change
  is a question, not proof that a note is old: a standing permission stays.
