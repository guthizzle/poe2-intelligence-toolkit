---
id: "0053"
title: Saved items point at the game's bases and modifiers by key
summary: Listings, crafts, sales and gear hold a base id, each line a modifier id; key tables make the keys real.
status: accepted
date: 2026-12-29
---

## Context

Listings, crafts and sales held a base as a word, and modifiers as one text for the whole item. A price for a craft meant reading every listing. The owner asked (chat, 2026-12-29)
for listings with the base as a foreign key, modifiers as keys too so that one that doesn't exist can't be saved, and an efficient lookup from a craft's base to its prices, with reports
on modifiers and combinations on top. A skew in what was searched is for the report to handle, not a fact of the tables.

The game's tables and the saved records are two SQLite files, and SQLite can't enforce a foreign key across files.

## Decision

- `db/records.sqlite` gets a key table for each game table that saved rows point at: `known_base`, `known_modifier`. They hold ids only, taken from `db/game.sqlite`, and are filled again when
  the game's tables change. Real `REFERENCES` point at them and every connection has them enforced. An id that leaves the game stays with `gone` = 1, so saved rows keep their key.
- `base_id` stands on listings, crafts, sales, items for sale, owned gear and crafting rolls. Each line of a listing or a sale is a row (`listing_mod`, `own_sale_mod`) with its number, tier, kind and modifier.
- `tools/item_links.py` finds the ids. A modifier is linked only when that base can have it, and the row says by which way: its pool, a bone, an essence, a rune, the Genesis Tree, corruption.
- What can't be linked keeps its words, and `unmatched_word` says why. Nothing is put on a near match. Lines of uniques, runes and anointments have no id, as the game's tables have no modifier for them.
- `base` stays beside `base_id`: it is what the site said, and the proof for the id.
- Tools on top do one job each: `asking_prices.py` looks prices up, `market_report.py` compares. Only they know about searches that read just the cheapest.

Not chosen: one file for both. The game's part is thrown away and built again with each data update, and it is the same for everybody, while the records are one owner's and slow to fill.
Also not chosen: checking keys in Python only, which nothing would enforce.

## Consequences

- An id the game doesn't have is refused by the database.
- A new game table that saved rows should point at needs a line in `records.KNOWN` and a key table.
- A change to the matching rules raises `item_links.RULES`; every copy then matches its saved rows again by itself.
- One process at a time makes the records database new; the others wait.
