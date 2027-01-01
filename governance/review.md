# Review

Any session may add or change a curated page or dataset; it goes in as
`reviewed: pending`. A review clears that mark. The review can be by the owner or
by a separate reviewer session that did not write the change.

## Using unreviewed pages (owner, 2026-12-22)

Pending pages may be used. State the page's `confidence` with the claim and
call it unreviewed when an answer, build or price rests on it. Check the
sorted ids behind any `unverified` claim before building on it.

## What to review first

The most-used pages. `python tools/review_queue.py` ranks pending pages by how
many other files in the repository rely on them.

## Doing one

`python tools/last_read.py brief library` first: whether the page is worth having and its main answer holds comes before single claims.

1. `python tools/review_page.py show <page>` prints every claim beside the closest
   sentence in its sources and today's game text, and flags numbers no source has.
2. Read each claim against that. A flag isn't an error (a sum gets one), and a claim
   without a flag isn't proven. Rerun any tool whose numbers the page quotes.
3. Correct the page, then `record` it with the number of claims checked and each
   error (`review_page.py --help`). They stay in `page-reviews.jsonl`, so
   `review_page.py errors` shows how far unreviewed pages can be trusted.

## Decisions

| Status | Means |
|---|---|
| `proposed` | Written down, not in force. |
| `working` | In force, but the owner has not explicitly confirmed it. Follow it; don't call it approved. |
| `accepted` | The owner explicitly confirmed it. The record says where. |
| `superseded` | Replaced; the record names its successor. |

A request from the owner that led to a decision is not by itself a confirmation of
what was decided.

## Promotion checklist (sorted → curated)

- [ ] It changes what an agent would build, craft, price or play, and the page
      leaves out what doesn't (`pipeline.md`, step 0).
- [ ] Every non-obvious statement cites a sorted id, and that note cites raw.
- [ ] `game_version` matches the newest source used; older sources are flagged.
- [ ] Conflicts in the sorted note are resolved on the page or listed under
      "Open questions".
- [ ] Confidence is honest: nothing `confirmed` without an official source or
      in-game test.
- [ ] Page is under about 150 lines and leads with the answer.
- [ ] Indexes updated; `python tools/check.py` passes.

## Record

Note the review in the page's front matter: `reviewed: YYYY-MM-DD by <who>`.
A Claude review says so (`by Claude (separate session, not the owner)`): it means the
claims were checked against their sources, not that the owner approved the page.
A rejected promotion leaves the sorted note `open` with a line saying why.
