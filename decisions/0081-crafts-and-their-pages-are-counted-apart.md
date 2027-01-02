---
id: "0081"
title: Crafts and their pages are counted apart
summary: Two streaks of five clean first reviews, one for crafts and one for their pages; each fault breaks only its own.
status: accepted
date: 2027-01-02
---

## Context

Crafts are read until five in a row have nothing wrong at their first review. One count stood for the craft and its page together, so crafts whose readers found nothing kept the count at 0 because of a word or a button on their page.

## Decision

- **Two counts**, each five first reviews in a row without a fault: one for crafts, one for their pages with the reader who only uses them (the owner, 2027-01-02, in the project's chat).
- **As strict as before.** One reader's fail breaks a count, and what passes after a fix was not right the first time.
- A fault of the page breaks only the page's count, a fault of the craft only the craft's.
- `python tools/craft.py streak` counts both from the saved reviews. Nobody counts by hand.

## Consequences

A craft whose own readers passed it may be offered while its page is still being mended, and says so.
