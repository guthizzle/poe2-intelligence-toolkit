---
id: "0060"
title: One page on how to build, and deep dives that must be announced
summary: One short prompt replaces five build pages; long pages open only with a reason that is announced and filed.
status: accepted
date: 2026-12-30
---

## Context

A build job asked for 37 KB of reading: its rules and five pages on judging builds. The owner wants the least reading that makes the best
builds: one strong prompt, no table for what is a way of thinking (chat, 2026-12-30). An agent read 210 community guides for 1.0 and wrote
that prompt from what their builds have in common. In a blind test of three tasks, a judge preferred the answers made with it each time, narrowly.

## Decision

The owner approved the replacement and asked for the deep dives (chat, 2026-12-30).

- `governance/how-to-build.md` is how to think about a build. `task.py start build` prints it. It stays under 8,000 characters.
- It replaces the library pages how-builds-work, review-checklist, build-feel and worked-examples. judging-supports keeps only its lookups:
  socket rules and PoB's miscounts. Facts and numbers stay in the databases, minimums in `builds.py bar`, rules in `governance/jobs/build.md`.
- `research/deep-dives/` holds long pages on one concept. They should almost never be read. `tools/deep_dive.py` opens one only in a started job,
  with what the agent is stuck on and what the prompt or tool lacked. The agent announces that to the owner and the coordinator at once.
- The lack is filed as a tool gap. It is fixed in the prompt or tool when nothing else gets worse by it; otherwise, and always when it is
  critical, it goes to the owner.

## Consequences

- Reading for a build job falls to about 14 KB.
- `find.py` doesn't show the deep dives, so nobody meets one by accident. An agent can still open the file by hand; the rules forbid it.
- The old pages remain in Git's history.
