---
id: "0079"
title: A very fast batch counts as a whole, and fits one inventory
summary: About 40 divines for the usual batch is enough when it is very fast; items and materials fit in one inventory.
status: accepted
date: 2027-01-02
---

## Context

Every craft had to bring so much for each item: about 10 divines at the lower end of a medium one, 20 for a long one. Six weapons made side by side in a few minutes failed that bar though the batch made more than a long craft.

## Decision

- **A very fast craft counts by its batch.** About 40 divines for the usual batch is good (the owner, 2027-01-02, in the project's chat). Every other craft keeps what it has to make for each item.
- **Very fast** means five uses of a material or fewer for each item on average. That number is ours: the owner said it of a batch of four uses each.
- **One inventory.** The items and what is used on them have to fit in 12 by 5 cells (the owner, same day). `tools/craft_batch.py` counts the cells of the base and one cell for each kind of material, more where a stack of ten isn't enough.
- **What stays:** the bases are on sale that day and all count at the dearest one's price, a batch sells within two days, it costs no more than a quarter of the bank, and it still doesn't lose when all sell for a third less.
- The numbers are rows of `craft_batch` in `schema/craft.sql`. `craft_weapon.py`, `craft.py batch`, `craft.py finish` and the gate of `craft.py review` read them there.

## Consequences

Batches got smaller for big items: six staves, six one-hand weapons, where more were on sale. Small items are held back by how fast they sell, not by room.
