---
id: T-0019..T-0023
title: 1.0 secrets tests 1-5 (Queen corpse sacrifice, Hinekora, Chayula, Fractured Lake causeway, Molten Vault crucible)
summary: Secret triggers read from Client.txt NPC/reaction lines and area codes, each with a control visit without the trigger.
game_version: 1.0.0c
status: dropped
known_by: unverified; T-0019: unverified (player reports); T-0020: unverified (player reports)
answers: status.md "Secrets test 1" .. "Secrets test 5"; secrets/secrets-1-0, S-0010, S-0011, S-0014
best_answer: per test below; expected lines come from client dialogue data (secrets/secrets-1-0)
---

These are yes/no events, and the hard data is the game log: the owner's client writes every NPC and
reaction line to Client.txt (`output_all_dialogue_to_chat=true`), with the area code and a
millisecond clock. Claude greps the log for the exact line the client data predicts. Each test
has a control visit without the trigger item or action, so a line that also appears there is
ambient, not the secret. Every result item gets a **Ctrl+C**.

Shared steps for every test: start capture with the label, do the steps, **F8** at each marked
moment (and at anything unexpected), **Ctrl+C** on any item you receive, stop capture.

Analysis (Claude, all five): `testlab.py session <folder>`; `testlab.py log <folder>/client.txt
--grep "<expected line>"`; compare the V and C dialogue lists; `item` on the copies.

## T-0019 Secrets test 1: Ritual Sacrifice the Queen in the Mists' corpse

> Settled 2026-12-21 (sweep): works. 516 of 2,262 level-90+ Ritualists on poe.ninja have Devotion to the King allocated; community confirms the Queen corpse sacrifice [S-0010]. Not needed.

**Best answer now.** Likely (secrets/secrets-1-0 §1, S-0010): only the Queen variant can be
targeted by `queens_sacrifice`; the corpse only stays when the server sets `ritualist_death`
(condition unknown).

- **H1** sacrificing her corpse logs "You have proven your Devotion to the King" and two hidden
  nodes appear.
- **H0** the corpse vanishes or the sacrifice gives no line.

| What | Captured by | Read by |
|---|---|---|
| The line, area code | Client.txt | `log --grep "Devotion to the King"` |
| Corpse present after the kill; passive tree after | F8 | Claude reads the screenshots |

Control: the same Ritualist kills a normal Ritual boss and sacrifices its corpse (`T0019-C`): no
Devotion line.

Steps (owner): 1. Start capture `T0019-V` as Ritualist. 2. Run a Queen's Ritual, kill the Queen in
the Mists. **F8** at once (is her corpse there?). 3. Use Ritual Sacrifice on it. **F8**. 4. Open
the passive tree at the Ritualist area, **F8**. 5. Stop capture. (Control whenever a normal
Ritual boss dies: `T0019-C`, steps 2-3 on its corpse.)

Pass/fail: H1 if the line is in V's log and not C's; H0 if the corpse is gone at step 2's F8 (log
the area and seed; the condition is then the open question) or no line after sacrificing.

## T-0020 Secrets test 2: Hinekora's Sight in the Halls of the Dead totem arena

> Superseded 2026-12-21 (sweep): the swap is in the Sinkhole endgame map, not the Halls of the Dead. Carry Hinekora's Sight to the map's end; Navali swaps it (confirmed, community) [S-0011]. Not needed.

**Best answer now.** Likely (§3): Hinekora says "The amulet you bear... Bring it to me."; worn vs
carried is unknown (lean carried counts: the client line says "bear", inference).

- **H1** the line logs when you carry (or wear) the amulet into the arena, and an exchange opens.
- **H0** no line.

Data: Client.txt line `--grep "amulet you bear"`; F8 at the arena; Ctrl+C on Hinekora's Will.

Runs: V1 carried in inventory (`T0020-V1`), V2 worn (`T0020-V2`), control without it
(`T0020-C`).

Steps (owner): 1. Start capture `T0020-C`; walk into the Act 4 Halls of the Dead totem arena
without the amulet; **F8**; stop. 2. `T0020-V1`: same with Hinekora's Sight in your bags; **F8**;
if an object appears, interact, insert, **Ctrl+C** the result; stop. 3. `T0020-V2`: same, wearing
it (if V1 already exchanged it, skip).

Pass/fail: H1 if the line is in V (and which of V1/V2) and not C; H0 if no V run has it.

## T-0021 Secrets test 3: Eye of Chayula in the Monastery of the Keepers

> Update 2026-12-22: client chain now has two more gates: kill Esh and Tul (opens the back door) and Xesht, wait for the Proclamation Chayula to leave, talk to the Dreamer, then use the back-room object. Follow secrets/secrets-1-0 section 2 [S-0510].

> Pool check 2026-12-22: Not answered, set aside: a secret to try when the owner has the item, not a build question. Steps: secrets/secrets-1-0 section 2.

> Sweep 2026-12-21: no community report; best answer unchanged; steps on secrets/secrets-1-0 section 2 [S-0011]. Still worth running.

**Best answer now.** Likely (§2): after the Breach Proclamation, Chayula says "What is that you
have?... Return it to me"; the back-room object then takes the amulet ("An eye for an eye").

- **H1** the line logs and the object accepts the amulet.
- **H0** no line.

Data: `--grep "Return it to me"` and `--grep "An eye for an eye"`; F8 of the object; Ctrl+C the
result. Control: enter once without the amulet (`T0021-C`).

Steps (owner): 1. `T0021-C`: enter the Monastery without Eye of Chayula, talk to Chayula, **F8**,
stop. 2. `T0021-V`: enter carrying it, **F8**, talk to Chayula, use the back-room object,
**F8**, insert, **Ctrl+C** the result, stop.

Pass/fail: H1 if both lines are in V only; H0 if V's log matches C's.

## T-0022 Secrets test 4: Fractured Lake causeway, with and without Varek's bench step

> Pool check 2026-12-22: Not answered, set aside: a secret, not a build question. Steps: secrets/secrets-1-0 section 6.

> Sweep 2026-12-21: unsolved by the community; Echo of Kalandra may not be obtainable yet (gold price 0, like uniques GGG disabled at launch) [S-0014]. Run with secrets/secrets-1-0 section 6.

**Best answer now.** Likely (§6 steps 5-8, S-0014): the causeway end at the lake appears only
after Varek's Conquerors bench flag; Kalandra says "Come... do not be afraid." in the mirror room
and "Please... give it to the lake." at the end.

- **H1** with the bench step done, the causeway end appears and the second line logs.
- **H0** the end appears without the step, or never.

Data: `--grep "Kalandra"` lines and the area code; F8 at the causeway end (does it exist). The
control is the visit **before** the bench step (`T0022-C`), the variable **after** (`T0022-V`).

Steps (owner): 1. `T0022-C` before doing Varek's step: enter the mirror room, walk the causeway as
far as it goes, **F8** at its end, stop. 2. Do the bench step. 3. `T0022-V`: same walk, **F8**
at the end, stop.

Pass/fail: H1 if only V logs "give it to the lake" and V's end screenshot shows a further
causeway or throw point; H0 if C already has it or V doesn't.

## T-0023 Secrets test 5: Kamasa's Crucible with the four uniques

> Update 2026-12-22: the smelter is most likely the endgame Molten Vault map's post-Gulzal ForgeController, not the Act 3 Crucible. Follow secrets/secrets-1-0 section 6 [S-0510, S-0513].

> Pool check 2026-12-22: Not answered, set aside: a secret, not a build question. Steps: secrets/secrets-1-0 section 6.

> Sweep 2026-12-21: unsolved by the community; see secrets/secrets-1-0 section 6 [S-0014]. Still worth running.

**Best answer now.** Smelter location is a guess (§6 step 2): Kamasa's Crucible in Act 3 The
Molten Vault. Insert lines: "It breaks my heart..." / "Something entirely new remains...".

- **H1** carrying Redbeak, Bluetongue, Greentusk and Mageblood, the crucible accepts them and
  the lines log; Coalesced Essence results.
- **H0** no interaction or line.

Data: `--grep "breaks my heart"`, `--grep "entirely new"`; F8 at the crucible; Ctrl+C on the
result. Control: visit with none of the four (`T0023-C`).

Steps (owner): 1. `T0023-C`: go to the crucible with none of the four, try to interact, **F8**,
stop. 2. `T0023-V`: carry all four, interact, **F8**, insert if offered, **Ctrl+C** the result,
stop.

Pass/fail: H1 if the lines are in V only and the copy is Coalesced Essence; H0 if V matches C
(then the smelter is elsewhere: next candidates go in the protocol).

## Result

Not run yet.
