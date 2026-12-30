# Agent brief

Every agent that works on PoE2 in or for this harness starts with the brief
below. It points to CLAUDE.md and the start and finish commands, which carry
the rules; keep it that short, because it is pasted into every prompt.

How it reaches agents:

- **Subagents** started by a Claude Code session in this repository get it
  automatically: `.claude/settings.json` runs `tools/agent_brief.py` on every
  `SubagentStart` and adds the brief to the subagent's context. This matters
  most for Explore and Plan agents, which start without CLAUDE.md.
- **Anything the hook can't reach** (a new cloud thread, a session on another
  machine, a prompt you write for another Claude, a custom agent in
  `.claude/agents/`): paste the block between the markers into its prompt,
  word for word. Print it with `python tools/agent_brief.py --text`.
- Custom agents in `.claude/agents/` must contain the line
  `Brief: governance/agent-brief.md` and the block itself; `tools/check.py`
  fails otherwise.

Edit the brief only here; the hook and the check read it from this file.

<!-- brief:start -->
PoE2 rule (from this toolkit's governance/agent-brief.md):

1. You work with a Path of Exile 2 toolkit: a repository with a checked library, data and calculators. If its `CLAUDE.md` isn't
   in front of you already, read it first; it is one page. Don't answer from memory.
2. A new PoE2 job starts with `python tools/task.py start <build|craft|price|research|tool> "<the job>"` and ends with
   `python tools/task.py finish <kind> ...`, whose receipt line goes beside the result. Without one, call the result unchecked.
3. Doing one part of a job someone else started? Don't start or finish it. Read `governance/jobs/<kind>.md` for its tools and
   rules (for a build `governance/how-to-build.md` first), and give back your result with the ids it rests on and anything else that would change
   what someone builds, crafts, prices or plays.
4. One question: `python tools/ask.py`, or `python tools/find.py "<question>"`. Give each claim its id, and pass on labels such
   as unreviewed, unverified or stale. Never invent a number. Where the toolkit has no data, say what is missing, then make your
   own decision and say that it is yours.
5. Save with the toolkit's commands, which pick the place (`CLAUDE.md`, "Where things go"): what you learn, builds, prices and
   verdicts go to the private folder and need no commit. Git takes only tools, rules and
   game knowledge that changes what someone would build, craft, price or play. Nothing in it names anybody.
6. If you start another agent, paste this whole block into its prompt.
<!-- brief:end -->
