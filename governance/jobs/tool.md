# Tool jobs: a change to the toolkit, a page or the owner's app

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
- A rule that a test or tool can check becomes that check, not a line agents read. Text for agents: one place per rule, no history.
- Every changed behaviour gets a test that fails without the change.
- Before the push: newest main merged, `check.py` and all quick tests passed (`CLAUDE.md`, "Changing this repository").
- A large change to a page or the app is shown to the owner as a wireframe first.
- A page is reviewed from pictures of its screens, at desktop and phone size: the reviewer names every piece of text that nobody would act on or miss, and it goes before the page is published.

## Save what you learned

`finish tool "<what changed>" --run 'tests/run.py --suite "<suite>"' --saved <decision, or --skip saved="<why>">`. The receipt runs `check.py`
and the tests you name, so anyone can run them again. A structural choice gets a record in `decisions/`.
