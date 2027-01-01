# Tool jobs: a change to the toolkit, a page or the owner's app

## How to think about a change

- **Which layer?** A fact goes in a table or the library. What can be worked out, checked, refused or defaulted goes in the function that is called at that step. Only judgement that no function
  can make goes in a prompt: CLAUDE.md when it holds for every job, else that job's (decision 0071). A rule that is only words is one that somebody will miss.
- **Every process has four parts:** short steps anyone can repeat, one function for each step, a check that stops what is wrong, invalid or can't be had, and a result that says what it rests on.
  Which one is missing here?
- **Mend the cause, for everybody.** One wrong result means a kind of wrong result: which check would have caught it, and what else did it let through?
- **A check says what is missing and how to get it.** It never forbids a judgement.
- What will the next agent see, who knows nothing of today? Read the output as they would, and cut what they wouldn't act on.

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/tests/run.py --suite "<suite>"`, `--list` | The tests of what you changed; name `--suite` once for each | Not whether the change is a good one. Without `--suite` all quick tests run, about five minutes |
| `python tools/check.py` | Indexes, page formats, commands, private data | Misses a name that a merge left undefined, and doesn't run the tests |
| `python tools/gaps.py list`, `close <id> --why "<why>"` | What agents lacked, costliest first | Says what they needed, not the best way to give it |
| `python tools/metrics.py tool <name>`, `changes <name>` | A tool's time before and after your change | Only runs that were measured |
| `python tools/price_page.py` | The prices the owner's app checks items with (Price check): run it after a change to how prices are worked out | As good as `item_value.py`, on listings as old as the pack. No jewels, tablets or magic items; uniques only at their cheapest |
| `python tools/blind_pick.py` | Judging two versions' results without knowing which is which (`pack`, `show`, `score`) | Slow: only when results trade one thing for another |
| `python tools/table_model.py`, `keys`, `unmatched` | Whether every table has real keys; which names fit nothing | Not whether a value is right |
| `python tools/app_menu.py save\|set\|hide`, `database_page.py` | A page on the menu of the owner's app; its Database section (runs by itself after a job) | A view of its own needs publishing |
| `python tools/notes_check.py` | Whether agents' memory notes keep to `governance/notes.md` | Reads the listing and texts you give it; it can't reach the notes itself |

## Rules

- Facts live in the databases, tools work from those tables, and each tool does one job under a clear name (decisions 0030, 0031).
- Improve or merge a tool rather than add one that is nearly the same.
- A new tool: a line in `COMMANDS.md` (plain words), a row in `tools/INDEX.md`, its limits in the page of its kind of job, a suite in
  `tools/tests/run.py`, last lines as `tools/toolkit.py` shows. Its steps are then measured: name parts, work and quality with `tools/metrics.py`.
- Changing a tool: `python tools/metrics.py tool <name>` first, `changes <name>` after. It recommends other builds now? `tools/blind_pick.py`, old against new.
- Text for agents: one place per rule, no history.
- Every changed behaviour gets a test that fails without the change.
- Before the push: newest main merged, `check.py` and all quick tests passed (`CLAUDE.md`, "Changing this repository").
- A large change to a page or the app is shown to the owner as a wireframe first.
- A page is reviewed from pictures of its screens, at desktop and phone size: the reviewer gets `last_read.py brief page` first. Can the owner do their task with it in every case? A fail goes in with `review_causes.py failed page`, and `ready page` says whether the next may start.

## Keeping the repository in order

- **Research** goes raw, sorted, curated (`governance/pipeline.md`). Raw is append only. A new page is `reviewed: pending` until a separate review (`governance/review.md`).
- **Indexes** are part of the change: a file added, renamed, removed or re-summarised updates its folder's `INDEX.md`.
- **Structural or policy choices** get a record in `decisions/`: `accepted` only when the owner confirmed it, `working` when in force without that, `proposed` when not in force.
- **Sub-projects** live in `projects/<slug>/`, start from `projects/_template/`, name library ids in `refs.md` and never copy library content; what they find out goes back
  through the pipeline.
- **Path of Building** is pinned in `vendor/pob-poe2.lock` (`python tools/pob_sync.py`). Its files are huge: search the name, read that block. Facts from it land raw as `pob-data`
  with the commit. Datasets in `data/` are built by tools, not by hand. A new patch follows `governance/new-patch.md`.
- `status.md` holds only work waiting on someone. Templates: `governance/templates/`.

## Save what you learned

`finish tool "<what changed>" --run 'tests/run.py --suite "<suite>"' --saved <decision, or --skip saved="<why>">`. The receipt runs `check.py`
and the tests you name, so anyone can run them again. A structural choice gets a record in `decisions/`.
