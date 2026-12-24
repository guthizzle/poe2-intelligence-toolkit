---
id: D-keywords
title: Keyword glossary
summary: The game's own definition of all 911 keywords (Detonator Skills, Culling Strike, Bleeding...), one row each.
game_version: 1.0.1
rows: 911
source: R-0686 (client keywords, dat-export f583c80) via tools/get.py
updated: 2026-12-24
---

> **The tables are not in Git.** First setup builds them, and `python tools/get.py keywords` does it again at any time.
> It reads the client's own glossary (KeywordPopups in dat-export), so every row is the 1.0 client's text. That gives 911 rows:
> the 919 of the older poe2db table without its empty placeholders (`[DNT]`). The rest of this page describes the older table from poe2db.

The text the game shows when you hover a highlighted word. It is the best source for what a term means, and it often
holds rules that no gem or item page repeats (Death's Chords, Bloodstained, Infusion).

**Game version: 1.0.1**, from the client's own table (R-0686). The older table from poe2db stated none, so it was checked against the client. Our raw notes quote 126 of these
definitions from the 1.0.0.5.3 client's own table, and all 126 are the same text here (`client` names the notes). No quoted
definition differs. So the other 793 are very likely the same version too: with 126 of 126 right, fewer than about 1 in 40
can be expected to be older. `find.py` marks those "version likely"; check one against a gem, unique or patch note before a
decision hangs on it.

A term being listed does not prove that the thing is in the game: some rows are placeholders (`[DNT]`) or older text.
Check with `tools/obtainable.py`.

## Schema (`keywords.jsonl`)

| Column | Type | Meaning |
|---|---|---|
| id | text | `keyword/<name>`, with `-2`, `-3` when one term has several texts |
| term | text | The keyword as the game writes it |
| text | text | Full definition, line breaks kept |
| client | list | Raw notes that quote the same text from the 1.0 client; empty when nobody has checked that row |

## How to look things up

`python tools/find.py --open keyword/detonator-skills`, or `python tools/find.py --kind keyword "gas explode on contact"`
when you don't know the name. Never load the whole file.

## How it is built and refreshed

Save https://poe2db.tw/us/Keywords, then `python tools/keywords_build.py capture <page> --out research/raw/<date>_poe2db-keywords.jsonl`,
land it raw, and run `python tools/keywords_build.py build <that file>`. The build drops exact repeats (1 of 920).
