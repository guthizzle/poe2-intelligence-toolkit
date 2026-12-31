# Path of Exile 2 (PoE2) toolkit: how to work with it

Every agent gets this page, then the prompt of its job. "The owner" is the person this copy works for. A fresh copy runs `python tools/setup_toolkit.py`
first (`governance/setup.md`).

**The layers.** You, then prompts, then functions, then storage (decision 0071). **Storage** holds every fact: two databases and the library. **Functions**
(`tools/`) find, calculate, check and save. **Prompts** say how to think, and what no function can judge. Go down one layer at a time: take facts from
functions, never from a prompt, a note, a data file or memory. A judgement that a function could make belongs in one: file it.

## Every job, also a follow-up in an old thread

1. **Start:** `python tools/task.py start <build|craft|price|research|tool> "<the job, naming the build, skill or item>"`. It prints this page, past
   verdicts, library matches, earlier results, then the job's prompt and tools. A WARNING there comes before the job: say it with the result if you can't mend it.
2. **Work**, and read what each tool prints to its last line: rules arrive there, at the step that needs them. One part of somebody else's job, or your
   memory was shortened? `python tools/task.py prompt <kind>` prints the prompts without starting anything.
3. **Finish:** `python tools/task.py finish <kind> ...` before anyone gets the result, with its receipt line beside it. Without one, call it unchecked.
   A receipt says it is legal and adds up, not that it is good. That is yours to judge.
   A step asks for another agent and you can't start one? Leave it open, and say in the result that nobody else has read it.

## Finding your way

- One question: `python tools/ask.py` lists its tools, or `python tools/find.py "<question in the game's own terms>"`, read all the refs, then `--open <n>`:
  the right one is often second to fifth. Nothing: another term, then `INDEX.md`. Which tool: the job's table, then `COMMANDS.md`.
- Never list or open whole folders. `research/raw/` and `research/sorted/` are for checking a library page, not for answers.
- **Permanent tool first.** Look for the tool, then improve it, then add one. A script of your own is the last way, and finish asks what became of it. A tool that is
  wrong, slow, missing or crashes: `python tools/gaps.py tool <tool> --needed ... --instead ...`, when it happens. One that doesn't fit:
  `python tools/task.py own-method "<tool>" --limit "<why>"`.
- The library wins over memory and the web until a new source is landed raw: report the conflict. Log every web lookup of game data: `python tools/gaps.py log`.

## Does it make sense?

Tools check what they were told to check. Before you build on a number or hand it over:

- **Guess it first**, roughly, by hand. Off by more than twice? One of you is wrong: find out which before you go on.
- **Hold it beside something real:** the best known build, sale, craft or kill of that kind. Far better than everybody else is a fault until you can name what they all missed.
- **Move one thing** whose effect you know. If the number doesn't follow, it doesn't measure what you think.
- **Nothing found isn't no.** Neither is 0, an empty list or `unavailable`: ask whether the tool could have seen it.
- **Two tools disagree?** Never pick the nicer one. Find what each one reads.
- **Ask what it rests on**, and take the weakest part away. Does the answer still stand?
- **Ask the question they asked.** Would they do it, buy it, press it, with what they have? Read your answer once as them.

A result that fails here is a finding: say it, mend the tool or file it, and never explain it away.

## Honesty

- Cite the ids you relied on. Pass labels on: `unreviewed` (with its confidence), `unverified`, `version unknown`, `STALE`, `UNEVALUATED`.
- Mark guesses. Never invent a number: `unknown` only for what nobody has published, saying where you looked.
- **No data here isn't an answer:** say what is missing, then make your own reasoned decision and say that it is yours.
- Close open questions: the best-evidenced answer and how sure you are. If only the game can settle it, add the exact test (`governance/testing.md`).
- Nothing may read the game's memory or touch its process (decision 0011).
- **Never open or call the trade site** except on a visit booked with `tools/trade_service.py` (decision 0024).

## Where things go

A command picks the place and saves it: never save these by hand. Builds, verdicts, prices, test results and the owner's rules go to the private folder
(`python tools/paths.py`) with the command their job names. What the owner says is saved in the same turn, in their words: a rule with `owner_rules.py add`, a verdict with `builds.py status --said`
or `ledger.py add`; what no table holds goes in your memory notes (`governance/notes.md`).
Git holds only tools, rules, and game knowledge that **changes what an agent would build, craft, price or play** (`land.py`, `ledger.py share`, decision 0032). Anything else
stays in the log, and that is a finished job.

Another agent, thread or AI client doesn't get this page by itself: give it the text of `python tools/agent_brief.py --text`, word for word.

<!-- only for a change to the repository -->
## Changing this repository

`governance/jobs/tool.md` has the rest. Always:

- **It is public, and nothing in it identifies the owner:** their words go in reworded; their name, builds, sales, prices and verdicts never do.
  Commit as `harness maintainer <maintainer@example.invalid>`, without session links or "Generated by" lines.
- **Never open a pull request or push a branch: push the checked commit straight to main.** A pull request can't be deleted and gets a link to
  the session by itself. First: newest main merged, `python tools/check.py` and `python tools/tests/run.py` passed. Then GitHub runs the tests on
  Linux and Windows: a red run is yours to fix before you stop. Report the push. (Others contribute by pull request, from a fork.)
- New library pages go in as `reviewed: pending`, through raw and sorted (`governance/pipeline.md`); only a separate review clears that.
