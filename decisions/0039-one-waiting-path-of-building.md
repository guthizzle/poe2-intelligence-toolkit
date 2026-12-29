---
id: "0039"
title: One Path of Building waits and is copied
summary: On Linux the first Pob starts a PoB that waits, and each later one is a copy of it, in 0.02 seconds instead of 3 to 4.
status: working
date: 2026-12-29
---

## Context

The job logs of two weeks held about 14,000 starts of PoB at 3 to 4 seconds each: some 17 hours, more than a third of all the time PoB took
in agents' own scripts. Most of those scripts open a build, read a few numbers and end.

## Decision

- `Pob` asks a waiting PoB for a copy (a Unix `fork`), through a socket in a folder in the temporary directory that only its user can open.
- The place it waits at is named after every PoB file, the server and LuaJIT, so a changed or hand-patched PoB never answers for another.
- It ends 10 minutes after the last call, and holds about 330 MB until then. It opens no build itself and nothing on the network.
- Windows, macOS, `POE2_POB_WAIT=0` and any trouble with the socket: PoB is started the plain way, as before.

## Alternatives

- One PoB that serves every script in turn: scripts would share its state, and side-by-side runs would wait for each other.
- Telling agents to keep one `Pob` open: they do within a script. The starts are between scripts.

## Consequences

- A copy isn't a child of the script. `Pob` ends it with the connection.
- 43 loadouts of 16 builds gave the same numbers as before. One area radius differs, which PoB itself gives at random from run to run.
