---
id: "0043"
title: Crafts are judged by what real sales brought
summary: A craft's price counts for what the owner's sales of that base brought; without them its profit is unproven.
status: superseded
superseded_by: "0047"
date: 2026-12-29
---

## Context

Every craft tool took each result to sell at 0.675 of its listed price. Dated copies of the owner's craft list, set against what the items then brought, showed that
this was too low for the base with many sales of its own and too high for bases whose prices came from asks. The owner asked (chat, 2026-12-29) for the same kind of step forward
that the build search got.

## Decision

- `tools/craft_search.py` plays each craft from the base to the sale with the app's simulator and takes each price times the share that own sales of that base
  brought. A base with few cases leans on all bases, and those on 0.675. The share is never over 1, and above the dearest sale it falls back to that of all bases.
- What our price table says about an item is saved before it sells (`note`, table `craft_said`), so the score is always on sales nobody knew yet.
- A new version of a craft is taken only when it beats the old one by more than luck on dice it wasn't chosen with.
- Known mistakes are looked for by program. A modifier the base can't have stops the craft document; a price for a mix of bases, or one that rests on asks and isn't
  called unproven, is a warning. "Gamble" is kept for the game's own gambling, such as identifying rare jewels (owner, chat, 2026-12-29).
- Real sales are the judge. A blind pick (0041) isn't needed where they can decide.

## Consequences

- On sales priced without themselves the typical miss fell from about 2.0 to 1.6 times. That is few sales: `craft_search.py score` says how it stands now.
- Odds and profit stay unproven until the tries that fail are recorded too (`craft_batches.py`).
- Several crafts that looked fine at the flat share lose, or pay only with a cheaper start.
