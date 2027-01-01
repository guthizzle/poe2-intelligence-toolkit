---
id: "0078"
title: A failed review mends causes, and the next one waits for that
summary: Each finding is a bug or a cause at the source; a cause holds up the next review until it is shown gone.
status: working
date: 2027-01-01
---

## Context

Readers were asked for causes since decision 0075, and named them. Then they got lost, in three places:

- **Nobody compared.** A build's causes were held against earlier reads of the same build only, by topic. A craft's review saved one sentence. One saved craft failed thirteen times, and the same few causes came back in other crafts and builds.
- **A sentence was enough.** `--cause` took any text as proof that a cause was mended. The same texts were carried from read to read while the cause went on.
- **The rule was only words.** "Two faults of one kind are the design" stood in the prompt for crafts, and the next reader was sent off all the same. Two readers named a page's cause, advice from the nearest example in place of the item in
  hand. It was mended for weapons, and came back with an amulet.

## Decision

- **Two sorts, the owner's rule of 2027-01-01.** A bug with no deeper cause is fixed with its test and holds up nothing. Anything in how the thing is made (a rule, a plan, a design, a missing check, more than a couple of lines) is fixed at its source.
- **One table for every kind of review** (`review_cause`, `tools/review_causes.py`): builds, crafts, their pages, other pages, the recorder, library pages. The reader sorts each finding, and says after the verdict which known cause it is.
- **The gate.** A cause at the source holds up the next review of that work. One that a second review names, a bug too, holds up every review of its kind. `last_read.py pack` and `craft.py review` refuse by themselves; for the rest, `ready <kind>`.
- **Mended means shown,** on every earlier failure and not only the newest: a check that now prints it for each, a check that no longer does, or a fresh agent who looked at each of them as they are now.
- **Worth first.** A reader says whether the thing is worth making at all. A no stands alone: no list of details under it.
- **What is missing** is asked of every reader, before what is wrong: what they would expect at its best, and which of it isn't there. A verdict without that answer isn't saved.
- **A build's idea is read before its stages are made.** One fresh agent plays the draft second by second, in a pack, between packs and on a boss (`last_read.py pack concept`). `make_build.py` makes no stages in a build job before that passed.
- **One more reader of a craft's page only uses it** (`--part use`), apart from those who look for faults: choosing, buying, going to the game and back, a reveal, five at once, mistakes, tomorrow, selling. One left unanswered, and the verdict
  isn't saved; one that fails is no pass. The craft itself is read before its page.
- **An answer on the way and an idea** are kinds of their own. A fail on one holds up no build. An idea waits for its own causes. An answer, corrected, may always go to a fresh
  reader, who is as strict as the last one: it is short and somebody waits for it. Its causes stay open until they are mended, and one named in the answers to two different requests stops the next new one. They share the causes' names with builds, so one mend can cover all three.
- **A mend counts for the kinds of work it was shown on,** and only when `last_read.py` runs that check before such a thing goes to a reader (`last_read.py again <id>`). On the first evening two causes came back in an answer: their checks had been
  tried on old answers, but ran before finished builds only.

It replaces `--cause` and the topics of 0075 and 0077. The rest of both stands.

## Consequences

- The causes of the failed reviews of 31 December and 1 January are in the table. Four of builds got a check in `message_check.py`: effective life without the biggest hit, the best case told first, no second choice for dear gear, things asked and not answered.
- A cause that no command can see costs a fresh agent for each earlier failure. That is meant: it is cheaper than one more failed round.
- Which cause is the same as an earlier one is the reader's judgement. Two names for one cause would hide that it came back, so `list <kind> --all` is worth a look now and then.
