---
id: "0048"
title: The way from nothing to a mirror is worked out by playing it
summary: money_route.py picks saved crafts per amount of money by simulation; the app's file is made from the database.
status: working
date: 2026-12-29
---

## Context

The route from nothing to a mirror was a file written by hand from old craft notes. Crafts now come from tables (0047), and no file or note may dictate anything (0046).
The owner asked for the route to be redone that way (chat, 2026-12-29).

## Decision

- Stages and what to know at each are rows in `schema/craft.sql` (`route_stage`, `route_tip`). A tip's prices are filled in from the exchange.
- `tools/money_route.py plan` plays an account day by day many times. One try's bad luck (1 in 10) may take at most half of the money. A craft counts for the lower of its
  two judged profits, half of that when its price is mostly beyond what is listed. An unproven craft is made once and repeated when it has sold.
- A stage shows the crafts that made most in it, one for each pool of buyers. The run, its picks and its days are saved (`money_route` and its parts).
- `page` writes `zero-to-mirror/route.json` for the app. Nobody edits that file.

## Consequences

- New finds or prices need `plan` and `page` again, nothing else.
- Days are given for good and for 30% lower sales. They assume today's mirror price.
