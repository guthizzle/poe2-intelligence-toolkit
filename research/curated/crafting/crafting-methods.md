---
id: crafting/crafting-methods
title: Crafting methods: how they work, and what each does after a miss
summary: How 1.0 methods work, and after a miss: bone loops, lord omens, marks, ladders, Hinekora's Lock. No profits.
domain: crafting
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0604, S-0600, S-0603, S-0576, S-0237, S-0617, S-0618, S-0619, S-0621]
updated: 2027-01-02
reviewed: pending
---

## In short

This page explains methods; which one pays on an item is worked out by `python tools/craft.py find "<base>"`, never read from here. Two lookups do the
item-specific part: `python tools/craft_rules.py "<base>" --clears --locked "<mod>"` (what clears a missed reveal, with prices) and
`--lords` (what each lord omen is sure to offer). "Shown" = done on screen in a 1.0 video. [S-0604]

## 1. A bone reveal missed: four ways to go again

| The item | Clear the miss with | Then | Risk |
|---|---|---|---|
| Two modifiers of that side fractured, side full, no other craft (or Astrid's Creativity) | the cheapest Perfect essence or alloy of that side, **no omen** | Necromancy omen of that side + bone | none: only the loose modifier can go. Shown on swords, maces, staves, gloves, helmets, amulets [S-0603, S-0604] |
| Nothing fractured | Sanguine Iron, Incurable Hide, Auric Gold or a Bloodvial on the revealed modifier | same omen + bone | the bone removes any loose modifier of a full side, so use it when only that one modifier of the side matters. The mark is safe only after the bench. Shown [S-0604] |
| Both crafts free (Astrid's Creativity in the socket) | Perfect essence over the miss, then Crystallisation of that side + Essence of the Abyss over that crafted modifier | bone (it eats the mark) | with loose neighbours each step can hit them. Shown [S-0604] |
| Anything else | Omen of Light + Annulment; or the side's Omen of Annulment when the other two are fractured; or Whittling when the reveal is the lowest-level modifier | omen + bone | the dear way: compare prices [S-0604] |

- Essence of the Abyss never goes straight onto a desecrated modifier. [S-0603]
- An essence can't add its modifier while its own mod group is locked on the item: `--locked` says so. The Abyss line "increased
  Global Armour, Evasion and Energy Shield" shares the group of Perfect Essence of Enhancement: clear that one with a Runic Alloy. [S-0604]
- Count a loop as rounds x (Necromancy omen + bone + reagent), rounds = 1 / chance. Abyss modifiers have no published weights, so give a range.

## 2. A result that is always offered: lord omens

Weapons, quivers and jewellery only. The three options come from the named lord (likely; five 1.0 videos, S-0600). A lord with three or fewer
modifiers on the forced side always offers the wanted one. From the 1.0.1 tables:

| Item | Omen + side | Sure to be offered |
|---|---|---|
| Bow, spear | Liege, suffix | 12 to 18% attack speed |
| Crossbow | Sovereign, suffix | attacks chain an additional time |
| Caster staff | Liege, prefix | 40 to 50% as extra chaos damage; +35 to 50 Spirit |
| Mace | Blackblooded, prefix | 110 to 154% physical damage, 15% reduced attack speed |
| Ring | Sovereign, prefix | 15 to 25% attack damage on low life |
| Ring | Liege, prefix | 15 to 25% minion damage |
| Ring | lord of the missing element, suffix | element + chaos resistance: lightning 3 in 4, fire 3 in 5, cold 1 in 2 |

Several mace and dagger modifiers carry two lords' tags; `--lords` lists both. A miss (low roll) goes into section 1. [S-0604]

## 3. Locks: marks and fractures

- **Block, then mark.** A mark rolls from what the item doesn't have yet. Buy rares whose other two modifiers on the side are common junk
  (life, mana, stun threshold, a duration), mark the third. Boots with both sides blocked: 3 of 8 pairs usable; tables say about 46% for a good
  prefix and 28% for a good suffix on energy shield boots at item level 82 with Incurable Hide. Way out: one good lock is still a base for
  a Chaos crafter. Greater material for several tries, Perfect only when one try must count. [S-0604]
- **Two marks, one orb, three locks.** Mark two junk suffixes, don't open them, use a Fracturing Orb (1 in 4 on the prefix you want), then
  reforge. An orb that hits a mark cost you only junk. Three marks and an orb no longer give four. [S-0604]
- **Bloodvial first.** On a magic base before anything else is spent: a bad result costs the base. [S-0604]
  Once that line is fractured, annul and augment again and again until the wanted other modifier lands (shown on a Greatsword). [S-0621]
- An item with a fracture can't be marked again: all marks in one reforge. [S-0237]
- Fracture the rarest modifier, or the dearest to divine; never one you mean to sanctify.

## 4. Dead side, good side

- Dead suffix, open or junk place, no craft on the item: Dextral Crystallisation + Essence of the Abyss, then a Preserved bone; the mark
  lifts it to an Ancient bone's level (said by three makers). The omen chooses what leaves, not where the mark lands. [S-0604]
- An essence or alloy whose modifier belongs on the other side, with the dead side's Crystallisation omen, trades junk for a good line. [S-0576]
- Fill a side before anything that adds to it: then the omen isn't needed (`crafting/essences`, Steering). [S-0576]
- One craft per item: a Perfect Regal instead of a Greater essence keeps it free for Horror, Hysteria or a loop. [S-0604]
- Sovereign Alloy (a prefix) on a ring or belt with three resistances adds 20 to 30% to each. Fill the prefixes with junk first. [S-0604]

## 5. Rolling

- **Ladder.** Whittling takes the lowest-level modifier: land the highest-level one first. Hover before clicking: the game marks what goes.
  A high-level reveal, wanted or not, moves Whittling off the bone. Reveal before whittling. Never whittle after Essence of Horror (level 1). [S-0604]
- **Rare side first.** Get the scarce modifier while it is alone; roll common ones last.
- **Item level just below the first unwanted modifier** removes it from the pool: check with `python tools/mods.py "<base>" --ilvl`.
- **Blocker.** A common junk modifier (accuracy, mana) already on the item can't come again: take it from a reveal before a Catalysing exalt.
- **Catalyst by its type's other members**: one whose type holds only good modifiers. With a Perfect Exalt fire resistance has a higher floor
  than cold. [S-0604]
- **Two catalysts in turn.** Catalysing Exaltation uses up the quality, so steer the exalts with one type (speed, for cast speed), then quality the item
  again with the one the finished line needs (caster, for +4 levels). On rings, quality again before each such exalt with the type wanted next. [S-0619] That both exalts of a Greater Exaltation get the bonus is said, not counted. [S-0618]
- **Four routes to compare on every item**: Chaos then fracture then Chaos; Perfect Transmute and Augment then craft; buy the fracture; Chaos
  alone (`craft.py find` weighs them).

## 6. Low-level gear (item level 35 or less)

Sanguar Resin (weapons), Thread (armour, belts), Oil (jewellery) raise one modifier a tier and lock it, essence results included: +2 minion levels to +3,
Hysteria's 30% speed to 35%, +1 melee levels to +2, +1 spell focus with crit. A marked reveal frees the next bone, so bone, mark, bone,
mark fills an item by choices of three. When all else is locked, an Orb of Sacrifice eats only the loose modifier. Way out: the materials are
cheap, the +levels line keeps its price. [S-0604]

## 7. Dear items: pay to look first

- **Hinekora's Lock** shows the next currency's result and stays until the item changes, so hold every useful one over the item (Fracturing Orb, Chaos, each
  annulment) and click the best. Pays before a use that wins with chance p when what a miss destroys costs more than lock price / (1 - p): at 1 in 4, more
  than 4/3 of a lock (our sum). Cheaper items: take the risk. [S-0617]
- Under one lock the same use shows the same result again (shown on one item). All bad: change something worthless, which ends the lock, and lock again. [S-0617]
- **Divine before you fracture.** A fractured line can't be divined later: roll it to its top while it is alone. Both ends of tier 1 flat physical on a
  Greatsword: 1 in 522 if every number is equally likely. Only for items sold on their last few percent. [S-0617]
- **Infuse first.** Quality over 20% can corrupt the item, so do it on the white base. The odds in `crafting/corruption` make 30% 1 in 15: budget 15 bases. [S-0617]
- **Blocker for Whittling:** a high-level line of a common family you don't want (life or mana per enemy killed), from a bone. A low-level one is what
  Whittling takes next. [S-0617]
- **Opener runes late.** Thrud's Might adds its lines to the pool: socket it when its line is the one still missing, or one of the last two. [S-0617]

## Pitfalls

- Dead in 1.0: Recombinator, homogenising omens, a bone as fourth modifier for a 1 in 3 fracture, four locks from three marks, whittling off
  the Breach line, several crafts without Astrid's Creativity.
- A step nobody has shown on that kind of item is a guess: test it on a junk rare first. "Nothing known against it" is no proof.
- Every random step needs a planned end: which results sell, for what, and what the next step on a miss costs.

## Open questions

- Essence of the Breach on an item that already has a fracture: two makers use it, one says it is refused; likely fine. Test: one rare
  amulet with a reforged suffix, one Essence of the Breach, item text copied before and after. [S-0604]
- Lord omens: a 1.0 reveal that shows an ordinary or another lord's modifier where the lord has three on that side would overturn section 2.
