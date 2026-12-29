# PoE2 knowledge harness: rules for agents

This repository gives AI agents a working knowledge of Path of Exile 2 (PoE2) and the tools to calculate with it.
In a fresh copy run `python tools/setup_toolkit.py` first (`governance/setup.md`): the game tables aren't in Git. "The owner" is the
person this copy works for; what they said is recorded reworded. "The workspace" is `workspace/`, a folder Git ignores, for their
builds and records; older pages may name files there that this copy doesn't have.
Sub-projects live inside it and lean on its curated library instead of re-researching.

## Every job, also a follow-up in an old thread

1. **Start:** `python tools/task.py start <build|craft|price|research> "<the job, naming the build, skill or item>"`. It updates
   this copy and prints past verdicts, library matches, earlier results, and the tools and rules for that kind of job
   (`governance/jobs/`). Those rules bind like these.
2. **Work.** If a tool there doesn't fit, use what does and record why: `python tools/task.py own-method "<tool>" --limit "<why>"`.
   Say it whenever a tool is wrong, slow, missing or crashes: `python tools/gaps.py tool <tool> --needed ... --instead ...`.
3. **Finish:** `python tools/task.py finish <kind> ...` before anyone gets the result. Put its receipt line beside the result.
   Without one, call the result unchecked.

A tool's WARNING that this copy is behind main means: merge main before you rely on the answer.

## Knowledge

- Form your picture of the game from the library and `data/`, not from memory. Cite the ids you relied on. Where memory or
  the web disagrees, the library wins until a new source is landed raw: report the conflict.
- One question: `python tools/ask.py` lists its tools (items, mechanics, builds, prices, tests, verdicts). By hand:
  `python tools/find.py "<question in the game's own terms>"`, read all the refs, then `--open <n>`. The right one is often
  second to fifth. No match: try another term, then the indexes from `INDEX.md`. Only then is it a gap.
- Read little: never list or open whole folders. `research/raw/` and `research/sorted/` are for checking a library page, not
  for answers. A page's `summary` usually says whether to open it.
- Pass labels on: `unreviewed` (give its confidence and say so), `unverified`, `version unknown`, `STALE`, `UNEVALUATED`.
  `unavailable` means it can't be read here, not that it doesn't exist.
- PoE2 changes every patch: every fact carries a `game_version`. A new patch follows `governance/new-patch.md` and
  marks its pages `stale`. Never present a stale page as current.
- **The library holds only what changes what an agent would build, craft, price or play** (decision 0032). Can't name that
  change? Then it is no page: it stays in the log or your private notes, and that is a finished job.
- Log every web lookup of game data in the same session: `python tools/gaps.py log` (`gaps/README.md`). Where the missing data
  passes that test, fill a small area and report a big one as a "Library gap" with a `status.md` line.

## Where things go

The command picks the place, so never choose one or save these by hand. `python tools/paths.py` prints the private folder.

| You have | Command | It goes to |
|---|---|---|
| A verdict, checked combo, PoB correction, upgrade price | `python tools/ledger.py add <ledger>` | private folder |
| A levelling run's gear, gems and currency by level | `python tools/campaign_kit.py save` | private folder |
| Prices, saved listings | `python tools/prices_refresh.py`, `prices.py add`, `listings.py add` | private folder |
| A tool that fell short, a web lookup | `python tools/gaps.py tool`, `gaps.py log` | private folder |
| A job's log and receipt | `task.py start` and `finish` do it | private folder |
| A build, its guide, post-mortem or test results | `--out` into the private `builds/`, `ledgers/postmortems/` or `tests/` | private folder |
| Game tables | `python tools/setup_toolkit.py` | this copy; Git ignores them |
| Game knowledge that changes a build, craft, price or play: library pages, a combo or PoB correction worth sharing | `python tools/land.py`, `python tools/ledger.py share <id>` | Git, pushed to main |
| Tools, tests, rules, decisions | edit them | Git, pushed to main |

Nothing in the private folder needs a commit: it is saved once the command says so. `python tools/check.py`
fails when private data is about to go into Git (`tools/private_check.py`, decision 0028).

## Honesty

- Mark guesses. Never invent a number: `unknown` only for what nobody has published, saying where you looked.
- **No data here isn't an answer** (owner, 2026-12-25): say what is missing, then make your own reasoned decision and say that it is yours.
- Close open questions, don't park them (owner, 2026-12-21): give the best-evidenced answer and how sure you are. If only the
  game can settle it, add the exact test (`governance/testing.md`), read from hard data and never by eye.
- Nothing may read the game's memory or touch its process (decision 0011).
- **Never open or call the trade site** except on a visit booked with `tools/trade_service.py` (decision 0024).

## Changing this repository

- **Research** goes raw, sorted, curated (`governance/pipeline.md`). Raw is append only. New library pages go in as
  `reviewed: pending`; only a separate review clears that (`governance/review.md`).
- **Indexes** are part of the change: a file added, renamed, removed or re-summarised updates its folder's `INDEX.md`.
- **`python tools/check.py` must pass** before you finish.
- **Nothing here identifies the owner** (owner, 2026-12-23: anonymised and fit for public release). Commit as
  `harness maintainer <maintainer@example.invalid>`, without session links or "Generated by" lines. Their words go in reworded; their name, builds, sales, prices and verdicts never do.
- **Never open a pull request or push a branch: push the checked commit straight to main.** GitHub is public, a pull request can't be
  deleted, and a "Generated by" link to the session is added to its text by itself; its edit history keeps every version, and only the
  owner can clear that by hand. GitHub's merge button also writes the account's mail address into the history. The push check refuses
  other branches. Before a push: newest main merged, `check.py` and `python tools/tests/run.py` passed. Every push is public at once.
  GitHub then runs the tests on Linux and Windows: a red run is yours to fix before you stop. Report the push. (Only somebody
  whose commits aren't the maintainer's contributes by pull request, from a fork.)
- **Structural or policy choices** get a record in `decisions/`: `accepted` only when the owner confirmed it (say where), `working` when
  in force without that, `proposed` when not in force (decision 0021).
- **Sub-projects** live in `projects/<slug>/`, start from `projects/_template/`, name library ids in `refs.md` and never copy
  library content. What they find out that passes the library's test goes back through the pipeline.
- **Path of Building** is pinned in `vendor/pob-poe2.lock` (`python tools/pob_sync.py`). Its files are huge: search for the name and
  read that block. Facts from it land raw as `pob-data` with the commit. Datasets in `data/` are built by tools, not by hand.
- `status.md` holds only work waiting on someone. Templates for every file type: `governance/templates/`.
- A new tool: a line in `COMMANDS.md` (plain words, for people), a row in `tools/INDEX.md`, its limits in `governance/jobs/`, and its last lines as `tools/toolkit.py` shows.
  Then its steps are measured by themselves; name parts, work and quality with `tools/metrics.py` where a function's name can't. Changing a tool for speed or
  quality: `python tools/metrics.py tool <name>` first, `changes <name>` after. If it now recommends other trees, gear or builds,
  `python tools/blind_pick.py` against the old version before main (decision 0041).

## Other agents

A subagent, another thread or another AI client doesn't get these rules by itself. Give it the text from
`python tools/agent_brief.py --text`, word for word.
