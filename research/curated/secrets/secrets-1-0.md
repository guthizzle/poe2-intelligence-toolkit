---
id: secrets/secrets-1-0
title: Hidden content and secrets in 1.0 (activation chains)
summary: 1.0.1 secrets as step chains: 5 confirmed; exchanges 2, 5, 6 and new 7 unsolved, with client chains and tests.
domain: secrets
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0005, S-0010, S-0011, S-0012, S-0013, S-0014, S-0015, S-0016, S-0017, S-0232, S-0500, S-0505, S-0510, S-0513, S-0514, S-0516, S-0568, S-0572, S-0573, S-0574, S-0578, S-0579, S-0580, S-0581, S-0582, S-0583, S-0584, S-0585, S-0586, S-0587]
updated: 2026-12-24
reviewed: pending
---

## In short

As of 2026-12-22 the community has solved Makoto (exchange 4), Hinekora's Will (exchange 3),
Devotion to the King and the Imprisoned Seer, and the Martyr event has happened. GGG pulled Silver
Wolves Heirloom and, on 2026-12-16, said "a couple of secrets" were still undiscovered. Exchanges 2,
5 and 6 (Eye of the Dreamer, the Sacred Flame forge, Coalesced Essence and Kalandra's blade) are
those: each has a client-data chain and an in-game test below. 1.0.0b and 1.0.0c added no new
secret flags or lines [S-0500, S-0513]. Labels: **confirmed** (official, ladder data,
or two or more independent player reports), **likely** (client data, no player report),
**unsolved** (best answer plus a test).

**Patch 1.0.1 (2026-12-23), checked 2026-12-24.** By then nobody had reported a new secret and GGG had said nothing
more [S-0574]. The client changed two chains. Exchange 6 was rebuilt: in 1.0.0c it borrowed exchange 5's storage,
which may be why it never worked; it now has its own slots, no output slot, and asks "Cast them into the fire?".
Echo of Kalandra got a gold price, but GGG says it is still off until a crash bug is fixed (section 6). A new exchange 7 takes
Elysium, probably for Requiem (section 12). Exchanges 2 and 5 are byte-identical to 1.0.0c. No quest flag was
added [S-0572, S-0573].

## How it works

The best way to find secrets is through 1.0's new player reaction lines. The `Misc_01`..`Misc_20`
events give every class a voiced line for a hidden action, and most fire on a named quest flag.
Their order and wording sketch each chain [S-0017]. The two exchanges that have been solved both sit
in level-65 endgame maps, not in the campaign [S-0005, S-0011].

## 1. Devotion to the King / Queen's Procession (Ritualist). Confirmed
1. Ritualist: allocate As the Whispers Demand (Ritual Sacrifice).
2. Atlas: unlock Mysterious Rites by beating the quest Bodach (the Ritual pinnacle).
3. Run maps with Ritual until one is a Queen's Ritual (8% chance). Players report finding one in 4
   maps to 6 hours.
4. Kill the Queen in the Mists and use Ritual Sacrifice on her corpse.
5. Chat shows "You have proven your Devotion to the King", and Movement Speed and Devotion to the
   King appear.
6. Spend 2 points (Movement Speed, then Devotion to the King) to gain Queen's Procession.

Evidence: 516 of 2,262 level-90+ Ritualists have the node allocated. A hidden node can't be taken
unless it is unlocked. poe2wiki, poe2db and a Mobalytics build guide all describe this chain. The
"not implemented" note from 0.5.5 no longer applies [S-0010].

**Since 1.0.1** the swarm's damage is based on your Weapon, each hit inflicts 2 Impales with 200% more magnitude, and
the radius is 3.5 m [S-0568]. The rest of this section describes 1.0.0 to 1.0.0c.

What the swarm did for a build before that (unverified): it hits for 25% (gem level 1) to 78% (level 20) of a base damage that
no client file, poe2db or PoB gives, and "not based on your Weapon's damage". The best reading is a base of 0 plus
flat attack damage from other gear, so don't plan it as a damage skill. Edyrn's Tusks ("Cannot be Heavy Stunned while
Sprinting") probably stops the swarm's own Heavy Stun, because it only runs while you sprint [S-0232]. In-game test
for the damage: film ten seconds of the swarm on one boss with no flat added attack damage on gear, then again with a
ring that has it. No visible life loss in the first and some in the second confirms the reading.

## 2. Eye of Chayula to Eye of the Dreamer (exchange 2). Switched off in 1.0.1 (client data)
**Switched off in the client** (likely, about 90%): the Dreamer's "Gift the Eye of Chayula" line needs the
flag `NEVER_SET`, the gate GGG puts on dialogue that is off in 1.0 (old endgame Expedition vendors, Navali's
card trade, the Act 4 ship helm), unchanged since 1.0.0 [S-0582, S-0583]. Echo of Kalandra is off
without it (server-side, no dialogue), so the Eye is the only exchange switched off in the client itself. A player did every step below on 2026-12-24, with Keepers of the
Flame completed, after several relogs and on a fresh Acolyte of Chayula character, and never got the line
[S-0580]. Gold prices say nothing either way [S-0581]. Carry the Eye in the bag: worn, the Dreamer doesn't react.
On each new patch or hotfix, check whether NPCTalk row 2225 still lists flag 72, and whether GGG says the
exchange is live. The chain below is what should work once it is on.

1. Atlas Breach: kill Esh and Tul. This removes the blockers on the Monastery of the Keepers back
   door. The quest can't reach Xesht without it.
2. Give the Breachlord Sac to the Dreamer. The **Mysterious Acolyte** in the back room talks only while
   you hold the Sac; after that it is scenery that can't be targeted.
3. Kill Xesht. Back in the Monastery a Chayula gives a victory speech; speak to them, then to Ailith.
4. Ailith meets you at the training area at the west end and jumps off the cliff. The step becomes
   "Find Ailith": she is back at her usual spot by the old back-door blockers, on the minimap. Talk to
   her; the quest ends ("the Dreamer may not be as he appears").
5. The speech-giving Chayula is removed and the real Dreamer appears in the back room (client data; that
   quest completion triggers it is inference).
6. Carry Eye of Chayula and walk up: "What is that you have?... Return it to me". Talk to them and pick
   the dialogue line **"Gift the Eye of Chayula"**: only that line turns on the unlabelled back-room
   object, which is level with them to their right, by the right-hand brazier. What shows the line is
   server-side; a player who heard "Return it to me" on 2026-12-24 got no line (try carried, then worn,
   then a fresh visit) [S-0579].
7. Insert the amulet in that object: "Take this gift... I shall aid you", then "Our bond...
   strengthens". Take the output.
In-game test: do steps 3 to 7, first carried, then worn, and keep Client.txt. Pass: an item comes out
(expected Eye of the Dreamer). Lore agrees: the PoE1 copy of the amulet was transformed by Chayula
[S-0516]. A player reached step 4 on 2026-12-24 and saw the cliff jump and the untargetable acolyte, as
the client predicts.

## 3. Hinekora's Sight to Hinekora's Will (exchange 3). Confirmed
1. Carry Hinekora's Sight in your inventory. It does not need to be worn.
2. Open a **Sinkhole** map (endgame map, area level 65). Not Act 4 Halls of the Dead.
3. Kill Yama the White, the map boss.
4. Take the Ancestor portal behind the boss arena into the fixed `hinekora` room (it looks like the
   Act 4 Trial of the Ancestors).
5. Exchange with **Hinekora** there: give the Sight, get Hinekora's Will ("Thank you, Hinekora").

Evidence: poe2wiki, a poe2db player note, a video, 551 listings; the client Sinkhole graph has the
room with Hinekora, Navali and the exchange object [S-0011, S-0510, S-0513].

## 4. Hiltless to Makoto (exchange 4). Confirmed
1. Get Hiltless (Arced Blade). It drops as a normal unique and is easy to buy.
2. Run Hushed Sanctuary, the travelling-merchant map in the Atlas desert (area level 65).
3. Wield Hiltless. You attack with it, so carrying it is not enough for this step.
4. Attack the statue with Hiltless. Sources say only "a certain statue". The map's Asala statues are
   the candidates, so hit each one until it reacts. The lines are "resonates strangely here", then
   "draws my hand".
5. An exchange window opens (the client has no separate bench object; the statue opens it). Put
   Hiltless in it ("shove it in") and take Makoto ("Two halves... reunited"). On console the window
   can't be dragged into (reports on PS5 and Xbox, still on 1.0.1).

Evidence: poe2wiki (since 2026-12-15), a poe2db player note and three video titles. Makoto has 309
listings and 67 ladder wearers on 2026-12-24 [S-0574]. 1.0.1 changed nothing here [S-0573]. It can't be chanced [S-0005].

## 5. Sacred Flame exchange (exchange 5). Unsolved
Sacred Flame drops from the Arbiter of Ash. The slot takes a 2x3 sceptre; the only output the client
names, Edge of Confluence, is attached to no slot and drops normally, so the output is unproven.
In 1.0.0c exchanges 5 and 6 shared one storage grid; 1.0.1 split them, so that is no longer a reason to look for
one forge [S-0572]. Exchange 5's slots and every candidate area are unchanged in 1.0.1, and no new object in the
client takes items [S-0572, S-0573]. No report anywhere [S-0513].
Best answer: the Burning Monolith (the Arbiter's arena), theory. Its effects all use the Arbiter's
internal name, matching exchange 5's red-claw screen art, and a room opens after the Arbiter dies.
Lore names Orbala and Garukhan (Edge of Confluence) [S-0510, S-0516].
In-game test:
1. Wield Sacred Flame, with a spare in your inventory.
2. Kill the Arbiter of Ash. Check the arena, then the room that opens after the kill, for a
   target or a reaction line.
3. If nothing, try Orbala's Crossing, then Trial of the Sekhemas floor 4, then Confluence.
4. Insert the sceptre and record the output. Carry Elysium too: exchange 7 reuses exchange 5's screen
   art, so one place may open both (inference).

## 6. Four uniques to Coalesced Essence to Kalandra's blade (exchange 6). Unsolved, rebuilt in 1.0.1
No one has made Coalesced Essence or Echo of Kalandra (0 listings and 0 of 124,056 indexed characters on
2026-12-24) [S-0574]. Echo is a two-hand sword on Primordial Blade, level 90, and the Swordmaster hideout trader
has a line for listing it [S-0505, S-0510].
What 1.0.1 changed in the client [S-0572, S-0573]:
- Exchange 6 has its own input slots (Redbeak, Bluetongue, Greentusk by name and class, Mageblood as a belt),
  no output slot, and a confirm prompt "Cast them into the fire?".
- Echo's gold price went from 0 to 50,741, but **GGG said on 24 December that Echo is not enabled yet**:
  its hidden condition has been met, and a crash bug holds it back until a fix [S-0581]. A gold price is
  therefore no sign that a unique is enabled.
- The Fractured Lake throw point is finished: a throw animation, the "Sword_Start" music, the lake goes dark.
  Kalandra has a new line: "Swear to me. Be my herald. Echo my coming across your domain. Do you accept?",
  and a new player reply event ("Yes." / "Aye.") follows it.
- New "Perfect" and "Depleted" Coalesced Essence quest items, a "Throw Coalesced Essence" point beside the
  Act 2 Well of Souls, and a hidden second reactor in the Origin Engine room that takes Coalesced Essence plus
  an Origin Spark. What each does is unknown.
- The forge's `ForgeController` was retimed: it becomes usable when the lava flow reaches its last stage while
  the fight is not running, not at the moment Gulzal dies. It sits about one lift-width in front of Gulzal's
  lift, on the entrance side.
Best chain (theory, client data plus an organised player hunt) [S-0572, S-0573, S-0014]:
1. Collect Redbeak, Bluetongue, Greentusk and Mageblood. Carry them. Verisium-upgraded swords keep their
   names, so they should still count (inference).
2. Run a **Molten Vault map** (endgame, boss Gulzal, the Living Furnace). Not the Act 3 area.
3. Start the lava flow and kill Gulzal. Stay until the lava stops, then use the unlabelled target in front of
   the lift.
4. Insert all four and confirm "Cast them into the fire?" ("It breaks my heart...", "Something entirely new
   remains..."). With no output slot, look in your inventory and on the ground for Coalesced Essence.
5. Finish Varek's Conquerors reforging-bench step (its flag gates the lake's throw point).
6. Carry the Essence into The Fractured Lake. At the mirror: "Come... do not be afraid."
7. Walk the causeway to its end ("Please... give it to the lake") and throw it. The lake goes dark.
8. Answer Kalandra's question (accept). You receive "A gift... from Kalandra", probably Echo of Kalandra.
**Gulzal idle bug.** Five players reported Gulzal stopping after "I must fan the flames..." on 1.0.0c. The
1.0.1 notes and both hotfixes don't mention him. The 1.0.1 client fixes a doubled lift area he spawns on and
keeps the fight state through a death, which may be the fix (inference). One post-1.0.1 kill was reported
without the idle [S-0574, S-0572].
In-game test: two Molten Vault runs, without and with the four uniques, Client.txt kept. In each, wait 30 s at
the lift edge before the fight and sweep the cursor in front of the lift; kill Gulzal, wait 60 s for the lava to
stop, sweep again. Pass: a target and the fire prompt appear in the run with the uniques. Record whether Gulzal
moves. Then throw a plain Essence at the Well of Souls and note which variant comes back.

## 7. Silver Wolves Heirloom soul tempering. Not in 1.0
GGG, 2026-12-16: the sword was "pulled for the time being. You can stop looking for it!" The
Soulflame chain (kill a listed boss or a Rogue Exile, use the wisp, the soul replaces the sword's
mods) can't be done until it returns [S-0012]. Still pulled in 1.0.1: gold 0, and its stash slot is now hidden
while empty [S-0573].

## 8. Shadow crypt and Prospero's Offer. Likely
1. As a Shadow, go near the secret grave in Act 1 Cemetery of the Eternals. It opens.
2. Enter the crypt through the side door, which is invisible to other classes. Talk to Prospero's
   shade.
3. As an Assassin with Prospero's Blade, return for the Offer.
4. Pick 1 of 3 level-22 Prospero's Coins. poe2db adds that coins also drop from unique bosses
   while Prospero's Blade is allocated [S-0013].

In-game check: steps 1 to 2 on a Shadow. Pass if the grave opens.

## 9. Imprisoned Seer (Conquerors). Confirmed
1. Run the Act 3 Foreboding Village mission and kill Viper Napuatzi.
2. Take her Cultist's Key and open the Treasury.
3. Free inventory space first: a full inventory soft-locks the window.
4. Talk to the Seer and pick one unique before closing the menu. Closing without picking uses up the
   gift.
Evidence: five independent forum reports [S-0015, S-0513].

## 10. Martyr of the First Edict. Confirmed
1. Kill the Site of the Chosen boss.
2. The first level-100 character in the league to enter the Chamber is voided and ranked "Martyr of
   the First Edict". It happened in 1.0 (game8 named ResurrectEndlessFlame).
3. Every other character in that league claims +1 passive point at the glowing sphere [S-0016].

## 11. Smaller items
- **Disabled uniques (official, 2026-12-16):** Thunderstep (fixed 1.0.0c) and Grasp of Undeath now
  drop. 1.0.1 turned on Zalatl's Ire, Gatecrasher and Goldshaper (gold prices set, ladder wearers seen)
  [S-0568, S-0573, S-0574]. Graveturn Bell is still off in 1.0.1: gold 0, no new mods, 0 listings [S-0573, S-0574].
- **Requiem:** see section 12.
- **Qimah's Seven Pillars:** a visible choose-one boon, not a secret. Alima's Disgrace gives +5%
  experience for small penalties to everything the other six give. 1.0 location likely the
  Conquerors Act 2 Arid Reservoir mission [S-0500].
- **Sable Edge:** drops from Sevira; not a secret [S-0017].
- **Mageblood fifth Legacy.** Likely. Apply a Bloodvial of Sevira to Mageblood, then reforge at the
  Conquerors bench, giving "of Blood" (Misc_04 line). A press article says Bloodvials only work on
  non-uniques; the client says only "an Amulet or Belt". In-game test: try it once. Refused on a
  unique = false [S-0017, S-0513].
- **Blood Mage "[DNT] Risen Flesh":** not obtainable (its path leads to a node that doesn't exist)
  [S-0505]. The only quest-gated ascendancy nodes are Devotion to the King, Archon of Chayula and
  Risen Flesh; no main-tree node is gated [S-0505].
- **Act 5 and 6:** the client places the Sin lift, the Ring of Statues, the Den of Pleasure bookshelf, the Cisterns stash
  rooms and the bells. Players describe Kaladi's waterfall gift [S-0017].
- **Ring of Statues (Act 5 Eternal Pantheon).** Confirmed by two guides: each use flips a statue and both its
  neighbours; with three down in a row use the middle one; the sarcophagus gives gold and an item. 1.0.1 added a
  server-spawned `Puzzle_Switch` there; its use is unknown (best guess a reset, about 50%) [S-0585].
- **Crypt map secret rooms.** Client data, about 85%: a "Switch" pillar opens a hidden wall onto 10 to 11 magic
  chests; no flag gates it [S-0585].
- **Prospero's Coins.** With Prospero's Blade allocated, 89 named bosses each give a coin the first time; the Act 5
  and Act 6 loot caches give coins with fixed mods (about 70%) [S-0584, S-0586].
- **No other unique payoff:** the ten hidden collection slots are off, retired or drop normally; nine "sourceless"
  uniques were internal names [S-0587].
- **Off switches (1.0.1):** 226 dialogue rows need NEVER_SET, none changed by 1.0.1. Among them: the Eye gift line,
  Navali's card trade and fishing. The Hunting Grounds standing stones and the High Templar map device are off too
  [S-0582, S-0584, S-0585].

## 12. Elysium to Requiem (exchange 7). Unsolved, new in 1.0.1
1.0.1 added `UniqueExchange7`: one slot that takes only a one-hand sword named Elysium, and one output slot of
the same size, with exchange 5's screen art. No client object opens it, so the place is server-side [S-0572].
Requiem (one-hand sword, Elysium's art, Zarokh's voice, gold price 46,020) is the likely output (inference). It
still has no modifier rows and 0 listings [S-0573, S-0574].
In-game test: wield Elysium with a spare in your inventory. Clear Trial of the Sekhemas floor 4 and kill Zarokh,
then try the Arbiter of Ash arena and the section 5 places. Pass: a one-sword exchange screen opens.

## Pitfalls

- A listing shows that an item exists, not where it came from. Edge of Confluence is named in exchange
  5 data but also drops normally [S-0011].
- Hinekora's exchange is in the Sinkhole map, not Act 4. Makoto's is in Hushed Sanctuary, not
  Confluence [S-0005, S-0011].
- The causeway end at the lake does not appear until Varek's bench flag is set [S-0014].

## Open questions

None open. Best answers and in-game checks are in sections 2, 5, 6, 8, 11 and 12.
