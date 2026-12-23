---
id: build-craft/review-checklist
title: Build review checklist and the format for every suggestion
summary: Standard build-review steps and suggestion formats: gem swaps, skill drops with the gap filled, tree node + points.
domain: build-craft
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0100, S-0239, S-0245]
updated: 2026-12-22
reviewed: 2026-12-22 by Claude (separate session, not the owner)
---

Every thread that reviews, scores or changes a build runs this list. The
agent brief (governance/agent-brief.md point 10) points here. Rules marked
**player** come from an experienced player (R-0100) [S-0100].

## In short

1. Read the build before judging it: jobs, loop, both modes.
2. Judge each gem by its job, not PoB's DPS.
3. Add before you replace; never drop without filling the gap.
4. Write each suggestion in the formats below, with what it costs.
5. Save variants as loadouts in one `<build> - dev.xml`, never as new files.

## Checklist

**A. Read the build** ([how-builds-work](how-builds-work.md))

- [ ] Load the file; note class, ascendancy, level, game version of the tree.
- [ ] List keystones, notables and ascendancy nodes:
      `python tools/tree_path.py list <build.xml>`. Note every "when you
      consume", "on pickup", "instead", "per charge" line.
- [ ] Write the **job map**: for every skill group and Spirit gem, its job
      (damage, clear, mobility, defence, sustain, enabler, setup) and what
      each support in it adds to that job.
- [ ] Trace the **loop**: what makes each resource (charges, Infusions,
      Remnants, Energy, mana) and what spends it. Read rates from game text
      and the tree; don't assume them.
- [ ] Note **open slots**: groups with under 5 supports, spare Spirit (add
      campaign Spirit PoB leaves out), unused weapon-set or jewel sockets.
- [ ] Ask what the player wants it to do (mapping, bossing, both) if it
      isn't stated. Default: both.

- [ ] Run `python tools/ledger.py pitch-check "<build and plan>"` and read
      the archetype template and post-mortems of this build type
      (ledgers/README.md). Answer every past verdict it prints.

**B. Measure**

- [ ] **Levelling stages** (player rule, 2026-12-21): each campaign and
      early-map stage's tree only adds to the last; no taking nodes and
      refunding them later (gold). At most one full respec per campaign run,
      for a build that plays differently until some level. Take the most
      important parts first and leave nodes the build can't use yet (e.g.
      Frenzy Charge nodes before it makes charges) until it can. Check with
      `python tools/levelling_tree.py <build.xml>` (orders stages by "lvl N"
      in the spec titles; fails on refunds outside one respec).
- [ ] **Full DPS** (player rule, 2026-12-21): in every loadout tick
      "Include in Full DPS" on each damage source the build really uses
      (main skill, triggered payloads, heralds, minions, totems) and on
      nothing it doesn't use; report the sidebar's **Full DPS** as the
      build's DPS, plus the main skill's own number if useful.
      `python tools/build_feel.py <build.xml>` lists damage skills with the
      tick on and off per loadout, and `juice_boss.py` reads FullDPS first.
- [ ] **Everything in the build exists in 1.0** (player rule, 2026-12-22:
      PoB contains many things that are not in the game): run
      `python tools/obtainable.py <build.xml>`; it must print OK. It checks
      gems, uniques, bases, passives and every modifier against what the base
      can roll. A PoB number with something removed in it is not a number.
      **player**
- [ ] **Items can exist as a whole**: `python tools/affix_check.py <build.xml>`
      must print OK (affix counts, crafted mods). PoB doesn't check this.
- [ ] **Floors in every loadout** (player rules, 2026-12-21): fire, cold and
      lightning resistance capped, and at least 100% increased item rarity,
      ideally 150% ([items/item-rarity](../items/item-rarity.md)). **player**
- [ ] PoB numbers with a sane config (Full Mana off if a cast drops you
      below it; boss preset for bossing). Say what config you used.
- [ ] **Bossing is judged against the full-juice map boss, never PoB's
      boss preset alone** (player rule, 2026-12-21): run
      `python tools/juice_boss.py ttk --pob <export.xml> --loadout "<name>" --element <type>`
      (add `--burst-dps/--burst-seconds/--dps` if DPS falls off) and report
      TTK for the expected and worst boss and the per-type max hit in juice
      ([endgame/juiced-map-boss](../endgame/juiced-map-boss.md)). Bars: 10 s
      easy, 20 s acceptable. Its times are ceilings: the boss model is the harsh
      end of what the evidence allows. PoB's Delirium option is pre-1.0: leave it off.
- [ ] **Build feel** (player rule, 2026-12-21): run
      `python tools/build_feel.py <build.xml>` and report each loadout's
      mapping buttons (count and names; bossing-only extras listed apart).
      The count should not rise from stage to stage and should fall with
      investment; one is ideal ([build-feel](build-feel.md)).
- [ ] Hand-calculate what PoB can't read (Remnants, charge paybacks,
      re-hits) and label it. `python tools/ledger.py corrections` lists the
      known PoB misses and measured game/PoB ratios.
- [ ] Check the library pages for the mechanics involved and cite them.
- [ ] **Before calling a skill or build weak** (player rule, 2026-12-22:
      "you need to think much much more broadly"): it must have been tried
      as a whole rebuild, not one part changed on someone else's tree and
      gear. That means (1) its own tree from scratch for that skill
      (`python tools/tree_weights.py optimise`), (2) a jewel-focused version
      with every jewel socket used and jewel scaling tested (The Adorned with
      corrupted magic jewels, Time-Lost and other radius jewels), (3) the
      ascendancy and gear picked for that skill. A score on shared sweep gear
      is a screen, not a verdict; say which it is. **player**
- [ ] Grep the 1.0.0, 1.0.0b and 1.0.0c notes (R-0090 to R-0093) for every
      gem, node and unique in a pitch, and state any change before quoting a
      number. **player**

**C. Propose**

- [ ] For each gem you'd touch, re-read its job. If PoB says it adds nothing,
      find what it is for ([judging-supports](judging-supports.md)) before
      calling it dead weight.
- [ ] Fill open sockets and spare Spirit first; replace only when nothing
      is free.
- [ ] Check every swap against the socket rules (category, Lineage once,
      global persistent supports once, Spirit, attributes).
- [ ] No blocked supports: a skill with "Cannot Pierce", "Cannot Chain",
      "Cannot Fork" or fixed projectiles gets nothing from those supports,
      and PoB lets you socket them silently (R-0329: Chain I on
      Electrocuting Arrow). Run `python tools/support_check.py <build.xml>`;
      it must print OK.
- [ ] The main skill sustains its mana. Fix a shortfall with gear, flasks,
      charms and jewels, not by giving up a support for efficiency:
      `python tools/mana_fix.py <build.xml> --loadout "<name>"` re-rolls the
      rares and leaves the supports alone. Tell it about mana on kill and
      flasks, which PoB leaves out. **player**
- [ ] Every removal names the job it did and what now does it. **player**
- [ ] Check the change in both modes; state any trade, including buttons
      added or removed while mapping.
- [ ] Rejected ideas: one line each, with the reason.
- [ ] After the player answers, record each verdict (`tools/ledger.py add
      verdicts`); when the build is done, write its post-mortem.

## Suggestion formats

**Support change**

> Spark: add Abundant Remnants II in the free socket. Job: sustain. Effect:
> 35% chance for an extra Remnant. Cost: no socket lost. Mapping +, bossing +.

**Skill change** (only with the gap filled)

> Drop X (job: clear). Clear now comes from Y because Z. If nothing covers
> the job, don't suggest the drop.

**Saving variants** (one dev file, loadouts inside) **player**

> Never write a new build file per idea, and never touch the player's own
> file. Keep every variant in one file next to it, `<build> - dev.xml`. Give
> each variant its own named loadout: a tree spec, item set, skill set and
> config set that share one title ending in `{n}` (for example
> `Snap + Boundless Energy {5}`). PoB's Loadouts dropdown links sets by
> that `{n}`. If a later variant needs a fix, add the change to the dev
> file instead of starting a new one. The owner, 2026-12-21: agents making many new build files instead of variants inside one.

**Tree change** (always all four parts) **player**

> Swap **Brain Freeze** (24721: 20% increased Cold Damage; enemies you
> freeze have -8% cold resistance) for **Raw Destruction** (51184, Raw Power
> as Witch: 16% increased Spell Damage; minions 16% increased damage; +10
> Intelligence). Points: refund 1, spend 1, net 0. Path: adjacent, no
> travel nodes. Why: ...

Get the numbers from `python tools/tree_path.py swap <build.xml> --drop
"<node>" --add "<node>"` (also `add`, `remove`, `node`). It reads the pinned
PoB tree, shows the per-class name of switchable nodes, lists every travel
node on the path with its stats, and leaves nodes a jewel such as From
Nothing allocated without a connection out of refunds.

To find which tree changes to suggest, don't scan every notable in PoB:
`python tools/tree_weights.py rank <build.xml>` shortlists candidates from
weights learned on earlier builds, `optimise` searches the whole tree of one
loadout and `stages` those of every stage, each adding to the one before
([tree-weighting](tree-weighting.md)). Their picks are PoB-only: check each
dropped node's job before proposing it.

## Pitfalls

- A list of PoB-ranked swaps with no job check (the 2026-12-21 Lich thread:
  the owner called it a misunderstanding of the game).
- "Drop Blink or Explosive Transmutation to fit Spirit": two jobs lost to
  gain one support. **player**
- Tree suggestions by node name only. Say the stats and the points.
- A folder full of `- fix.xml`, `- upgrades.xml`, `- snap.xml` files
  (the Lich thread made 8). Use one dev file with loadouts. **player**
