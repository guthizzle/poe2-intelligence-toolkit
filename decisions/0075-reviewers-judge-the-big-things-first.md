---
id: "0075"
title: Reviewers judge the big things first, and a fault that comes back has its cause mended
summary: One brief for every reviewer asks first whether it does its job; a fault named twice has its cause mended first.
status: working
date: 2027-01-01
---

## Context

Readers went through every part and listed each odd thing. Round after round named new examples of one cause, each was patched, and nobody said that the design was at fault.
The owner asked for reviewers who think about the whole and not about small things (chat, 2027-01-01). Of 68 reads before that, most failed on a list of eight or more small points, and the same rules came back in round after round of the same work.

## Decision

- **One brief.** `tools/last_read.py brief <build|craft|page|library>` prints it, `pack` puts it in the last reader's prompt, and every other review prints the same text. First: does it do its job, and is the approach right?
  Then causes, each with what else it spoils and what would stop the whole kind. Slips last, in one line.
- **Slips alone are a pass.** They are mended in the reply, without another reader.
- **A fault that comes back is the maker's.** `save` says which topic an earlier reader named too, and `pack` refuses another reader until `--cause` says what was changed for the whole kind, or why it stays. `show` keeps it.

This changes the order of reading in decision [0064](0064-the-owners-rules-are-rows-and-one-last-reader-holds-work-against-them.md). The owner's rules still come last.

## Consequences

- A topic is wide: two different faults of the gear count as one that came back. `--cause` may say so.
- A reader who stops at the big thing leaves small ones unnamed. The next reader sees what is left once the big one is mended.
- Tried on one draft that an older reader had failed with eight single points: the new one named the tree as a whole, a headline that was the best case and a clear nobody had judged. One case, so no proof.
