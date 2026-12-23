---
id: build-craft/worked-examples
title: Worked examples: three builds that were sent back, and the fixes
summary: Toad Stormweaver, Frenzy Spiral, banner Knight: what looked right in PoB, what was wrong, the fix and its number.
domain: build-craft
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0561, S-0100]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Each of these scored well in Path of Building and was sent back within minutes. The faults repeat: passives nobody
tested alone, a cost PoB doesn't charge, a PoB tick left off, a support judged by damage when its job was something else.
The Lich has its own page: [worked-example-lich](worked-example-lich.md).

## Toad Stormweaver: a tree of leftovers

| Shipped | What was wrong | Fix | Result |
|---|---|---|---|
| 120 points, 24.7M | attack speed passives and a poor route through attribute passives, and small passives without a purpose | Took out every passive alone: eight did nothing. Rebuilt the route | 26.7M at the same 120 points [S-0561] |
| 23% chaos resistance | 23% chaos resistance leads to one-shots (target 50-75%) | Two suffixes swapped on ring and gloves | 75%, no damage lost; largest chaos hit survived 3,702 to 11,402 |
| Mana as an average | does the mana hold? | Simulated cast by cast; four extra curses held at total level 18 | 229 to 92 mana a cast, same damage |
| Dynamism rated zero | It was added by hand | Tick "Triggered a skill Recently" before any search | It is worth 4.3%; the final tree does 28.1M at level 100 |
| Budget set with a +5 curse helmet | +5 curses costs about 100 divines | Price the roll you need, not any roll | Moved to an upgrade ladder |
| Doedre's Undoing at level 32 | Doedre's is a Lineage gem | 82 of the 87 Lineage supports need level 65; Kulemak's Dominion and Kurgal's Leash need 25, three show no level | `tools/support_check.py` now flags it |

## Frenzy Spiral Deadeye: damage nobody pays for

| Shipped | What was wrong | Fix | Result |
|---|---|---|---|
| The Lethal Draw always on | is the life flask being used constantly? | Income against cost: 14.4 flask charges a second needed, 0.75 earned | 69% of the damage was that line |
| 5% uptime | consider Overflowing Chalice | Count every source: Uhtred's Rite gives 2 charges a second | About 18% on a boss (inferred) |
| Frenzy nodes in acts 1-2 | where do Frenzy Charges come from in Acts 1-2? | A stage takes a charge passive only once it makes and spends the charge | Rule for every stage |
| Empty sword set | the parry stacking on weapon set 1 is missing | Tick the parry debuff, refill the free set | The tick: 3.67M to 5.45M. The 15 refilled passives: 5.45M to 7.34M |
| Efficiency II for a damage support | dropping a support for efficiency is the wrong fix | Mana from items, as the ladder does (Efficiency on 2% of 786) | Supports kept |
| 49% cold resistance | Rejected | Cap elemental resistance first | Rule for every loadout |

## Banner bomber Knight: the wrong job

The build slams with Hammer of the Gods and keeps a Squire. The advice gave the Squire warcries and on-hit debuffs to raise
its damage. The Squire does almost no damage; it is there for its buff [S-0561]. A support or minion is judged by
its job. PoB made it worse by missing the build's own buffs then (War Banner's aura, the Kalguuran runemark, Fist of War on
a Glory slam): see `python tools/ledger.py corrections`.

## What to do before you show a build

1. Take each passive out alone in PoB and name its job: `python tools/tree_weights.py`.
2. For every line that spends something, write income and cost a second: `python tools/charge_budget.py`,
   `python tools/build_check.py`.
3. Tick the PoB conditions the build really meets **before** searching a tree, and no others.
4. Write each support's job first, then judge it at that job: [judging-supports](judging-supports.md).
5. Chaos resistance 50% or more at endgame, elemental capped at every stage.

The full list: [review-checklist](review-checklist.md).

## Open questions

- None. The Effigy poison Assassin and the Eye of Winter Invoker are not here: no correction is on record for either.
