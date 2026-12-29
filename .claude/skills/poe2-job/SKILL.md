---
name: poe2-job
description: Start or finish any Path of Exile 2 job in this toolkit - a build, tree, gear, craft, price or mechanics question, including a follow-up in an old thread. Use before the first PoE2 answer, plan, calculation or web search.
---

# PoE2 job

1. `python tools/task.py start <build|craft|price|research|tool> "<the job, naming the build, skill or item>"`. It brings up past
   verdicts, library matches, earlier results, and the tools for this kind of job with their limits. Read what it prints.
   Do this for every new job, also in a thread that has done PoE2 work before.
2. Work with the tools it names. If none fits, use what does and record why:
   `python tools/task.py own-method "<tool you looked at>" --limit "<what it can't do here>"`.
   When a tool is wrong, slow, missing or crashes, say so at once: `python tools/gaps.py tool <tool> --needed "..." --instead "..."`.
3. `python tools/task.py finish <kind> ...` before giving anyone the result, and put the receipt line it prints beside it.
   Without a receipt, call the result unchecked.
