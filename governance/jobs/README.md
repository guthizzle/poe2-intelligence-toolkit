# Jobs: the rules and tools for each kind of work

`python tools/task.py start <kind> "<job>"` prints the page for its kind, so rules reach an agent when the job starts, also
in a thread that is days old. Don't copy these rules into CLAUDE.md or a prompt.

| Kind | Page |
|---|---|
| build | [build.md](build.md) |
| craft | [craft.md](craft.md) |
| price | [price.md](price.md) |
| research | [research.md](research.md) |
| tool | [tool.md](tool.md) |

A build job prints [how-to-build.md](../how-to-build.md) first: how to think about a build, in one page under 8,000 characters. A lesson
about thinking goes in there by making it better, not longer (decision 0061).

A new kind of job is a page here plus a row in `PROOF` in `tools/task.py`, which says what proves its result. Each page
opens with a table of tools and what each one **can't** do: when a tool gains or loses a limit, change it here, in the
same push. Keep a page under 7,000 characters. Where the rules came from: decision 0026.
