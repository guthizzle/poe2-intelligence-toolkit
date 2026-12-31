# Jobs: the rules and tools for each kind of work

`python tools/task.py start <kind> "<job>"` prints the toolkit's prompt (`CLAUDE.md`), then the job's: how to think about it, then the page for its kind. So they reach an
agent when the job starts, also in a thread that is days old. `task.py prompt <kind>` prints only those. One place per rule: don't copy one into another prompt.

| Kind | Page |
|---|---|
| build | [build.md](build.md) |
| craft | [craft.md](craft.md) |
| price | [price.md](price.md) |
| research | [research.md](research.md) |
| tool | [tool.md](tool.md) |

How to think about a job stands at the top of its page. For builds and crafts it is longer and split by step: [how-to-build.md](../how-to-build.md) and
[how-to-craft.md](../how-to-craft.md). The first step comes with the start, each later one from the tool that is run then (`tools/job_guide.py`, decision 0071). A lesson
about thinking makes a page better, not longer: at most 5,000 characters for a first step, 3,000 for a later one. One that a function can check becomes the check instead.

A new kind of job is a page here plus a row in `PROOF` in `tools/task.py`, which says what proves its result. Each page
has a table of tools and what each one **can't** do: when a tool gains or loses a limit, change it here, in the
same push. Keep a page under 8,000 characters. Where the rules came from: decision 0026.
