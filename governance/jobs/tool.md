# Tool jobs: a change to the toolkit, a page or the owner's app

## Tools, and what each can't do

| Tool | For | Can't |
|---|---|---|
| `python tools/tests/run.py --suite "<suite>"`, `--list` | The tests of what you changed; name `--suite` once for each | Not whether the change is a good one. Without `--suite` all quick tests run, about five minutes |
| `python tools/check.py` | Indexes, page formats, commands, private data | Misses a name that a merge left undefined, and doesn't run the tests |
| `python tools/gaps.py list`, `close <id> --why "<why>"` | What agents lacked, costliest first | Says what they needed, not the best way to give it |
| `python tools/metrics.py tool <name>`, `changes <name>` | A tool's time before and after your change | Only runs that were measured |
| `python tools/price_page.py` | The prices the owner's app checks items with (Price check): run it after a change to how prices are worked out | As good as `item_value.py`, on listings as old as the pack. No jewels, tablets or magic items; uniques only at their cheapest |
| `python tools/blind_pick.py` | Judging two versions' results without knowing which is which | Needs results of both |

## Rules

- Facts live in the databases, tools work from those tables, and each tool does one job under a clear name (decisions 0030, 0031).
- Improve or merge a tool rather than add one that is nearly the same.
- A new tool: a line in `COMMANDS.md`, a row in `tools/INDEX.md`, its limits in the page of its kind of job, a suite in `tools/tests/run.py`.
- Every changed behaviour gets a test that fails without the change.
- Before the push: newest main merged, `check.py` and all quick tests passed (`CLAUDE.md`, "Changing this repository").
- A large change to a page or the app is shown to the owner as a wireframe first.

## Save what you learned

`finish tool "<what changed>" --run 'tests/run.py --suite "<suite>"' --saved <decision, or --skip saved="<why>">`. The receipt runs `check.py`
and the tests you name, so anyone can run them again. A structural choice gets a record in `decisions/`.
