---
id: T-0013..T-0018
title: Item and gem facts (Icefang's Orbit, Murkshaft, Rapid Attacks III, mana flask mods, Queen's Procession, Makoto)
summary: Six item/gem questions read from Ctrl+C / Ctrl+Alt+C clipboard text, OCR'd menus, logs and boss-bar frames.
game_version: 1.0.0c
status: answered
known_by: theoretical; T-0017: unverified; T-0018: unverified (player reports)
answers: status.md "Chance to poison", "Rapid Attacks III", "S-0018 conflict", "Queen's Procession 1.0 base damage", "Makoto source"
best_answer: per test below (S-0003, S-0004, S-0005, S-0018, R-0040, R-0090)
---

Most of these are text facts: the game's own Ctrl+C text is the hard data. **Ctrl+Alt+C**
(advanced copy) adds mod tiers and roll ranges; use it wherever a step says "advanced copy". The
capture window prints each copy, so you can see it worked. The in-game Market's listing tooltips
can be copied the same way, so you don't need to own the item.

## T-0013 Does a 1.0 Icefang's Orbit still roll chance to Poison?

> Settled 2026-12-21 (sweep): no. 1.0 Icefang Orbit has (25-35)% increased Magnitude of Poison, no chance; poe2db and PoB 0.27.0 now agree (confirmed) [S-0004]. Not needed.

**Best answer now.** **No for new items**: the official 1.0.0 notes say "No longer has 10-20%
chance to Poison on Hit, and now has 25-35% increased Magnitude of Poison you inflict. Existing
items can be updated to the new Poison Magnitude value with a Divine Orb" (R-0090). poe2db still
showing the old line (R-0010) is most likely a stale page or legacy item (inference).

- **H1** new-league copies have the magnitude line and no chance-to-poison line.
- **H0** they still have "(10-20)% chance to Poison on Hit".

| What | Captured by | Read by |
|---|---|---|
| The mod lines and ranges of 3 Icefang's Orbits listed in the Conquerors league | Ctrl+Alt+C on each Market listing | `testlab.py item`, search the lines |

Control: one Standard (legacy) listing if any, to show the old line exists there.

Steps (owner): 1. Start capture, label `T0013`. 2. In the Market, search Icefang's Orbit in the
Conquerors league; hover 3 different listings and **Ctrl+Alt+C** each. 3. Optional: the same for
1 Standard listing. 4. Stop capture.

Pass/fail: H1 if all league copies lack the chance line and show 25-35% magnitude; H0 if any
league copy shows the chance line.

## T-0014 Does Murkshaft's "chance to Poison on Hit with Attacks" apply to Repulsion Wave?

> Pool check 2026-12-22: Settled by the sweep note below.

> Settled 2026-12-21 (sweep): Repulsion Wave is an Attack (NonWeaponAttack), so Murkshaft applies with a bow; Splinter of Lorrata ("with this weapon") does not (likely; PoB agrees) [S-0004]. Optional confirmation.

**Best answer now.** **Yes** (inference from text): 1.0 Repulsion Wave is an Attack (not
weapon-based, 6% base crit; S-0004 / mechanics/chance-to-poison), and Murkshaft's line is "with
Attacks", which covers any Attack skill.

- **H1** with Murkshaft equipped, Repulsion Wave's tooltip chance to poison rises by Murkshaft's
  roll.
- **H0** it doesn't change.

| What | Captured by | Read by |
|---|---|---|
| Chance to poison shown in Repulsion Wave's skill tooltip | F8 of the tooltip with and without the quiver | `ocr --stats A.png B.png` |
| Murkshaft's roll | Ctrl+C on the quiver | `item` |

Runs: control = quiver off, variable = quiver on; the tooltip is deterministic, so 1 pair plus
1 repeat.

Steps (owner): 1. Start capture, `T0014`. **Ctrl+C** on Murkshaft. 2. Unequip it, open Repulsion
Wave's skill tooltip (skill panel), **F8**. 3. Equip it, same tooltip, **F8**. 4. Repeat 2-3 once.
5. Stop capture.

Pass/fail: H1 if the shown chance rises by the quiver's roll ±1 point both times; H0 if it
doesn't move.

## T-0015 Rapid Attacks III: removed, renamed, or both?

> Settled 2026-12-21 (sweep): both notes are true: renamed Frantic Rapid Attacks and unobtainable (client gem tier 0, no crafting types) (confirmed) [S-0231]. Not needed.

**Best answer now.** **Both**: the official notes list "Rapid Attacks III: Can no longer be
obtained" and "Has been renamed to Frantic Rapid Attacks" (R-0090, S-0003). Read together:
existing Rapid Attacks III gems became Frantic Rapid Attacks, and no new copies drop or can be
cut (inference from the two lines).

- **H1** no tier-III Rapid Attacks (under either name) in the Uncut Support Gem choice list; an
  old gem, if owned, copies as "Frantic Rapid Attacks".
- **H0** Frantic Rapid Attacks can be picked from an Uncut Support Gem.

| What | Captured by | Read by |
|---|---|---|
| The support list offered by a level 3 Uncut Support Gem, filtered "Rapid" | F8 of the selection window | `ocr` (text) |
| Name of an existing gem (if any) | Ctrl+C | `item` |

Steps (owner): 1. Start capture, `T0015`. 2. Right-click an Uncut Support Gem (tier 3 or higher),
type "Rapid" in its search box, **F8**. Close it without choosing. 3. If you own an old Rapid
Attacks III / Frantic Rapid Attacks, **Ctrl+C** on it. 4. Stop capture.

Pass/fail: H1 if the list shows only Rapid Attacks I/II; H0 if Frantic Rapid Attacks is offered.

## T-0016 Can Mana Flasks roll minion life recovery mods?

> Settled 2026-12-21 (sweep): no. Client spawn tags are life_flask only, and poe2db's own record says spawn_no mana flask (confirmed) [S-0018]. Not needed.

**Best answer now.** **No**: the client's spawn tags exclude the five "Grants (x)% of Life
Recovery to Minions" mods from Mana Flasks (R-0038, client data); poe2db listing them on mana
flasks (R-0039) is its page grouping, not spawn data (inference).

- **H1** no Mana Flask anywhere carries the mod.
- **H0** some do.

| What | Captured by | Read by |
|---|---|---|
| Market search results: Mana Flasks with that stat | F8 of the results header (count) | `ocr` |
| Control: the same stat on Life Flasks (must find listings) | F8 | `ocr` |

Steps (owner): 1. Start capture, `T0016`. 2. Market: item type Mana Flask, stat "Life Recovery to
Minions" (any value), search, **F8**. 3. Change type to Life Flask, search, **F8**. 4. Stop.

Pass/fail: H1 if Mana Flask returns 0 (or the stat isn't offered for that type) while Life Flask
returns listings; H0 if any Mana Flask listing appears (then Ctrl+Alt+C one).

## T-0017 Queen's Procession base damage, and does Edyrn's Tusks stop its self-stun?

> Pool check 2026-12-22: Not answered, set aside: no build uses Queen's Procession, so no result would change anything. Run it if one does.

> Sweep 2026-12-21: base damage is in neither the client nor PoB 0.27.0 (server-side); best reading is flat added attack damage only, scaled 25-78%. Edyrn's Tusks likely blocks the self heavy stun ("Cannot be Heavy Stunned while Sprinting") [S-0232]. Still worth running.

**Best answer now.** The 1.0 client holds no base damage for the swarm (0.5.5 had 171-256 at gem
20; R-0040). Edyrn's Tusks 1.0 text includes "Cannot be Heavy Stunned" (R-0040, poe2db), so it
should stop a heavy stun from the swarm's self-hits; light stun is a separate roll (inference).

- Damage: a number read from the skill tooltip (no H0; this is a measurement), and with flat
  added attack damage the shown damage rises (H1: the swarm takes added damage).
- Stun: **H1** with Tusks no heavy stun in 5 releases; **H0** heavy stuns still happen.

| What | Captured by | Read by |
|---|---|---|
| Swarm damage in the skill tooltip, with and without a flat added damage source | F8 of the tooltip | `ocr --stats A B` |
| Heavy stuns on you | Game Bar recording, F8 before each release | Claude counts heavy-stun states in the frames after each F8 and saves them |

Steps (owner): 1. Start capture, `T0017`. **Ctrl+C** on the gem. 2. Open its tooltip, **F8**.
3. Equip a ring/weapon with flat added physical damage, tooltip, **F8**. 4. **Win+Alt+R**; without
Tusks release 5 times (**F8** before each); then with Tusks 5 times. **Win+Alt+R**. Stop.

Pass/fail: damage is reported as read; added damage H1 if the tooltip rises. Stun H1 if 0 of 5
heavy stuns with Tusks and at least 1 of 5 without; inconclusive if none happen without Tusks.

## T-0018 Does exchanging Hiltless give Makoto, and where?

> Settled 2026-12-21 (sweep): community-solved. In Hushed Sanctuary, wield Hiltless and hit the statue; a secret bench opens; place Hiltless, take Makoto (confirmed, community) [S-0005]. Not needed.

**Best answer now.** Likely: `UniqueExchange4` takes Hiltless as its only input, and the lore
lines pair the two (S-0005). The place is unproven: the Black Sekhema shrine is ruled out
(R-0018); the next lead is the Hushed Sanctuary atlas map (R-0020).

- **H1** entering Hushed Sanctuary carrying Hiltless gives an NPC/reaction line and an exchange
  that returns Makoto.
- **H0** no line and no exchange there.

| What | Captured by | Read by |
|---|---|---|
| Area code and every NPC/reaction line in the map | Client.txt (dialogue is logged) | `log --since <start>` |
| The exchange window and the result | F8 + Ctrl+C on the result | `ocr`, `item` |

Control: the same map run once without Hiltless in inventory (`T0018-C`): the line must be
absent there.

Steps (owner): 1. Start capture, `T0018-V`, with Hiltless in your inventory. 2. Run Hushed
Sanctuary; **F8** at anything that looks like a shrine, statue or exchange. 3. If an exchange
opens, **F8**, put Hiltless in, take the result, **Ctrl+C** on it. 4. Stop capture. 5. Next time,
the same map without Hiltless as `T0018-C`.

Pass/fail: H1 if a line or window appears only in V and the result copies as Makoto; H0 if V and
C logs show the same lines and no exchange.

## Result

Not run yet.
