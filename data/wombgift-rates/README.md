---
id: D-wombgift-rates
title: Wombgift rates
summary: What each wombgift costs and gives: Hiveblood, points, logged births, lowest levels, labelled estimates.
game_version: 1.0.1
rows: 627
source: dat-export f583c80, R-0717 and endgame/wombgift-odds via tools/get.py
updated: 2026-12-27
---

> **The table is not in Git.** First setup builds it, and `python tools/get.py wombgift_rates` does it again at any time, also by itself
> when one of its two library pages is newer.

## Schema (`rates.tsv`, table `wombgift_rate`)

| Column | Type | Meaning |
|---|---|---|
| kind | text | points, hiveblood, birth, refined birth, lowest level, gift level, orb share, quality share, chance, stack, special share, suffix count, modifier weight |
| gift | text | Lavish, Ornate, Signet, Banded, Revelatory; `any`, or empty for a level that holds for an item everywhere |
| item | text | What it is about: an item, a modifier's id, a number of suffixes |
| level | int | Gift level, for hiveblood only |
| value | number | A count, a level, a chance from 0 to 1, or a share that counts only against the others of its kind |
| evidence | text | `game` (client tables), `log` (births counted by players), `estimate` (never published: endgame/wombgift-odds) |
| basis | text | Where the number comes from |

## How to look things up

`python tools/ask.py get_wombgift_rates --gift Lavish`, or `--item "Reaver Catalyst"`. To change an estimate, edit its row in
`research/curated/endgame/wombgift-odds.md` with what it rests on, and run the get command again.
