---
id: "0036"
title: One allowance may go on by itself after a missing count
summary: A trusted allowance waits 30 minutes after a missing request count; every other stop waits for the owner.
status: accepted
date: 2026-12-28
---

## Context

The ledger stops all visits when a visit's requests or the site's long limits aren't reported. Twice that was a false alarm, and each
time a check that runs every three hours stayed off until the owner cleared it. The owner chose "Restart after false alarms" on a
decision card (project thread, 2026-12-28).

## Decision

- `self-restart <allowance>` marks an allowance, with the owner's words. None is marked by default.
- For a marked one, a visit that showed its listings and had nothing refused, but whose count is missing, counts as all it booked. The
  allowance waits 30 minutes and goes on.
- Other allowances wait for the owner after such a visit, as before.
- A refusal, a rate limit, a sign-out, a visit never finished, more requests than booked and a count over our share of a limit still
  stop everything until the owner says so.

## Alternatives

- A program that clears stops: it can't tell a false alarm from a refusal by itself, and it would clear what the owner should see.
- Waiting for the owner each time: safest, but one false alarm at night costs every run until morning.

## Consequences

- A real fault in the counting can go unnoticed for longer. Each such visit is counted at its most, so the limit of 200 still holds.
