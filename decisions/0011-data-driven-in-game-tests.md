---
id: "0011"
title: In-game tests are protocols read from hard data, with no memory reading
summary: Tests follow a protocol template with controls; Claude reads logs, clipboard, OCR and frames; memory reading is out.
status: accepted
date: 2026-12-21
---

## Context

The owner (2026-12-21): test results must be read by Claude from hard data, not their
eyeballing, and each test needs a full scientific method (control runs, fixed
conditions, explicit steps). The owner would read game memory only if it is safe from
anti-cheat bans, and pointed at community tools (Exiled Exchange 2, Exile UI)
as models for safe, integrated data capture. The first video tool
(P-burst-meter) asked them to drag a box and run Python, which the owner found clunky.

What their PC offers (checked 2026-12-21 over the linked device): PoE2 on Steam
at 1920x1080 borderless; Client.txt at
`C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2\logs\` (409 MB,
every line with a millisecond tick; F8 writes "Screenshot saved."; NPC
dialogue is logged because `output_all_dialogue_to_chat=true`); F8
screenshots in `Documents\My Games\Path of Exile 2\Screenshots`; Xbox Game Bar
(`Videos\Captures`); `show_life_levels=true` (numbers on the globes).

How the community tools get data:

- Exiled Exchange 2: "When you press Ctrl + C Path of Exile 2 copies the
  item's text (under cursor, if any) to the clipboard", and the app parses it
  (kvan7.github.io/Exiled-Exchange-2/quick-start).
- Exile UI (formerly Lailloken UI, AutoHotkey): "reads the game's client.txt
  log-file for certain statistics/events: current character level, area &
  transitions, NPC dialogues"; "checks screen-content on key-press" (pixel and
  image checks); "reads on-screen text" with Windows OCR (its README on
  GitHub).

Memory reading, the evidence:

- GGG Terms of Use forbid modifying the client or its data with third-party
  tools (7.2), bots (7.3), and reverse engineering the services (7.9); the
  privacy policy says GGG collects the running process list and "user
  behaviour and status that may be related to cheating software" to detect
  cheating (pathofexile.com/legal/terms-of-use-and-privacy-policy, read
  2026-12-21).
- GGG staff will not clear any tool: "we cannot comment on the legality of
  third-party tools" and "we do not encourage the creation or use of
  third-party tools" (forum thread 3734853).
- The PoE2 client has its own detection: after hotfix 0.1.1f players got "You
  have been detected running cheating software" warnings, including for an
  ultrawide black-bar patcher (Sportskeeda report).
- Memory readers (ExileApi, PoeHUD, ExileHUD) are listed by the community as
  ToS violations that result in permanent bans (poe-aio API ecosystem page);
  no GGG statement or test shows any read-only memory access to be safe.

## Decision

1. No memory reading of any kind. "Read-only" is not a defence: detection
   sees the process and its handle on the game, not intent, and GGG certifies
   nothing. Nothing that injects, hooks, overlays inside the game, or sends
   input for the owner either.
2. Use the same channels the tolerated tools use: Client.txt, the clipboard
   text the game itself copies on Ctrl+C, screen capture/OCR, plus F8
   screenshots, Game Bar recordings and PoB/exports.
3. `projects/test-lab` holds the capture script (`capture.ps1`, Windows
   PowerShell, nothing to install, never presses keys) and the analysis tool
   (`testlab.py`, run by Claude). The owner never calibrates or runs analysis.
4. Every test is a protocol from `governance/templates/test-protocol.md`,
   following `governance/testing.md`.

## Consequences

- Questions that only memory could answer (exact enemy life, hidden rolls)
  are answered by ratios against a known yardstick on screen (as burst-meter
  does with Plague Bearer's stored hit), or by counting events.
- The capture script's screen-region grab is unproven on their borderless setup
  until the calibration test T-0001 runs; Game Bar recording is the fallback.
- Each new test costs a protocol file and an index row; results land raw.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
