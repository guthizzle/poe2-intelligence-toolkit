---
id: "0042"
title: Sales and gear are kept apart per account
summary: A label (main, crafting-alt, unknown) on every sale and owned item, by Firefox profile; prices come from all.
status: accepted
date: 2026-12-29
---

## Context

The owner starts a second game account to craft on, with a Firefox profile of its own (chat, 2026-12-29). Its money and its gear must not mix with the first one's.
The add-on doesn't know which profile it runs in, and each change to it has to be signed by hand.

## Decision

- Three labels only: `main`, `crafting-alt`, `unknown`. No account or character name is kept. The account isn't named after what is done on it: a zero to
  mirror is one run on it, with a start and an end.
- `tools/browsed.py` finds the profile it was started from by the lock file a running Firefox makes when it starts (on Windows by its time: Windows names no holder), and `tools/accounts.py` turns it into a label.
  What is on the sales page has to fit: a sale already known as the other account's, or a short page without any known one, makes it `unknown`.
- A wrong label is worse than none. `unknown` is settled by a later look or by the owner's word, never by a guess.
- Rows from before have no label and are main's. An owner with one account notices nothing.
- What sells, how fast and at what price is learned from both accounts, since buyers can't tell them apart.
- Gear counts as owned only for the account a job is for (`task.py start --account`).

## Consequences

- The regular check of listings covers main only. The other account needs a way to be read before it is added.
- The add-on leaves out the listings of whoever is signed in. One account's listings seen from the other's profile count as the market's until they sell or a check reads them.
