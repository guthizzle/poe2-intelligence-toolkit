---
id: D-stonefist
title: Glove modifiers under Way of the Stonefist
summary: What each explicit glove modifier becomes on a Martial Artist with Way of the Stonefist.
game_version: 1.0.1
rows: 413
source: poe2db.tw/us/Way_of_the_Stonefist via tools/get.py
updated: 2026-12-30
---

> **The table is not in Git**, and first setup doesn't build it: `python tools/get.py stonefist` reads one page of poe2db. Run it again after a patch.

## Schema (`changes.jsonl`, tables `stonefist_change`, `stonefist_modifier`)

| Column | Type | Meaning |
|---|---|---|
| id | int | The row's place on the page |
| was | text | The modifier on the gloves, rolls as (3-5), its lines apart by a newline |
| becomes | text | What it is while the gloves are Fists of Stone |
| side | text | prefix, suffix or cultivated (a Vaal Cultivation Orb's) |
| comes_from | text | The essence, alloy, Lineage gem or orb it comes from; empty for an ordinary one |
| modifiers | list | Ids in `item-mods/mods.jsonl` with exactly that text |

Unique gloves have changes of their own, which aren't here. Path of Building applies none of this.

## How to look things up

`python tools/stonefist.py list "area of effect"`; a build's gloves measured with it: `python tools/stonefist.py worn <build.xml>`.
