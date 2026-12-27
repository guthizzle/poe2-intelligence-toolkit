---
id: endgame/wombgift-odds
title: Wombgift birth odds and estimates
summary: Where wombgift odds come from, the table to read them in, and every estimate with what it was fitted to.
domain: endgame
game_version: 1.0.1
confidence: unverified
status: current
sources: [S-0605, S-0597]
updated: 2026-12-27
reviewed: pending
---

## In short

Read the odds with `python tools/ask.py get_wombgift_rates --gift Lavish`: a table with one row per rate and its evidence (`game`, `log` or
`estimate`). Trust catalyst values: 4,345 logged births [S-0605]. Treat values from ordinary orbs, special amulets and minion
or caster modifiers as rough, because their odds were never published and are the estimates below. Don't spend on a tree whose worth is mostly
estimated without a log of your own.

## How it works

- `game`: node chances, points, Hiveblood and lowest levels, from the client's own tables. `log`: counted births. `estimate`: this page.
- `python tools/get.py wombgift_rates` fills the table from those three, and `wombgift_tree` fills the nodes and their links. Change an estimate here,
  with what it rests on, then run it again. The planner tab and `python tools/wombgifts.py rank` use the same table.

## Numbers

Shares count only against each other in their kind.

| kind | gift | item | value | basis |
|---|---|---|---|---|
| gift level | any | lowest | 65 | a choice: endgame maps start at 65 |
| orb share | Lavish | Orb of Transmutation | 210 | guess: common orbs first |
| orb share | Lavish | Orb of Augmentation | 160 | guess: common orbs first |
| orb share | Lavish | Exalted Orb | 140 | guess: common orbs first |
| orb share | Lavish | Orb of Alchemy | 90 | guess: common orbs first |
| orb share | Lavish | Regal Orb | 90 | guess: common orbs first |
| orb share | Lavish | Quality currency | 74 | guess: common orbs first |
| orb share | Lavish | Jeweller's Orb | 60 | guess: common orbs first |
| orb share | Lavish | Chaos Orb | 55 | guess: common orbs first |
| orb share | Lavish | Orb of Chance | 50 | guess: common orbs first |
| orb share | Lavish | Vaal Orb | 45 | guess: common orbs first |
| orb share | Lavish | Orb of Annulment | 17 | fitted to what three divine trees earned |
| orb share | Lavish | Divine Orb | 9 | fitted to what three divine trees earned |
| quality share | Lavish | Blacksmith's Whetstone | 30 | guess |
| quality share | Lavish | Armourer's Scrap | 30 | guess |
| quality share | Lavish | Arcanist's Etcher | 15 | guess |
| quality share | Lavish | Glassblower's Bauble | 15 | guess |
| quality share | Lavish | Gemcutter's Prism | 10 | guess |
| chance | Lavish | Greater orb | 0.1 | guess, from each orb's lowest level on |
| chance | Lavish | Perfect orb | 0.02 | guess, from each orb's lowest level on |
| stack | Lavish | Breach Splinter | 5 | guess, before the nodes that add splinters |
| special share | Ornate | Lament Amulet | 67 | fitted to 84 logged gifts |
| special share | Ornate | Portent Amulet | 29 | fitted to 84 logged gifts |
| special share | Ornate | Absent Amulet | 4 | fitted to one in 84 logged gifts |
| suffix count | any | 2 | 0.79 | assumes 4, 5 or 6 modifiers at 8 : 3 : 1 |
| suffix count | any | 3 | 0.21 | assumes 4, 5 or 6 modifiers at 8 : 3 : 1 |
| modifier weight | any | tree modifiers | 1000 | guess: ordinary suffixes are about 700 |
| modifier weight | Banded | MinionGemLevelBelt1 | 12.7 | fitted to about 1 in 500 to 750 belts by listing counts |
| modifier weight | Banded | MinionGemLevelBelt2 | 6.35 | half of +1, as on amulets |
| modifier weight | Signet | GlobalIncreaseSpellSkillGemLevel1 | 1 | fitted to one ring in about 5,500 gifts |

## Pitfalls

- One Absent Amulet and one +1 spell ring carry their whole rate. Half or double is as likely.
- Splash belts and Breach Rings are not estimates: their chances are printed on the nodes [S-0597].

## Open questions

Test for the orbs: open 300 Lavish gifts without catalyst nodes, with stash screenshots before and after, and count each orb. Under 1 or over 6
Divine Orbs rejects the share of 9 in 1,000.
