---
id: S-0584
title: Dialogue and quest-flag secrets in 1.0.1 (NPCTalk sweep)
summary: No hidden dialogue is live; 226 lines off by NEVER_SET; Assassin coin bosses and Thrax glyph lines are the live finds.
domain: secrets
from: [R-0693, R-0692, R-0030]
game_version: 1.0.1
status: open
---

## Claims

- 1.0.1 changed one dialogue row: Varric's Conquerors Act 5 "Gemling Army" mission now needs only the Piety letter.
  No line was added or switched on, so 1.0.1 opened no secret through dialogue. (1.0.1) [R-0693]
- 226 of 2,650 dialogue lines need `NEVER_SET` and cannot show, including the Eye of Chayula gift, Navali's card trade,
  Krillson's fishing rod and reward, Aoife's "The Queen In The Mists", the Abyssal Lich line and the old endgame
  league vendors. (1.0.1) [R-0693]
- No dialogue line is gated on a held unique: the item column is empty on every row. Item checks for the exchanges
  (Eye of Chayula, Hinekora's Sight, Coalesced Essence) happen on the server; only their NPC voice lines are in the
  client. (1.0.1) [R-0693]
- The Misc_01-21 player reaction lines, including the gold ring (01-03), the tree (05), the boss blade (08), the sword
  from the shield (09/10) and "Yes." (21), are fired by nothing in the client: no client file names their flags or
  events. Their triggers are server-side. (1.0.1) [R-0693]
- No item called Bandit Lord's Band or Fiery Absolution exists in the 1.0.1 client, so Misc_01-03 and Misc_08 have no
  item to aim for. (1.0.1) [R-0693]
- Assassins with the coin flag (`HasAssassinContracts`; the link to Prospero's Blade is inference) get one Prospero's
  Coin from each of 89 listed bosses, campaign and endgame, each tracked by its own flag. The Act 5 Lumerius cache and
  Act 6 Beast cache each add a coin with fixed mods. (1.0.1) [R-0693, R-0030]
- Reading the Aurelius, Ferox and Gideon glyphs in the Act 5 Grand Arena sets one flag each, and Thrax has a matching
  pre-fight line for each. The link is read from names, and the lines are flavour only. (1.0.1) [R-0693]
- The MTX hideout Cadiro has 147 lines reacting to uniques, 31 of them 1.0 uniques (Eye of Chayula, Mageblood,
  Headhunter...). They are flavour, and Cadiro is not in the hideout NPC table. His "Trade Divination Cards" option has
  no gate, but 1.0 has no divination cards apart from one leftover base. (1.0.1) [R-0693]
- The bird-level "Avian Sigil" standing stones (one per act) and their Act 1 Hunting Grounds portal are switched off:
  `NEVER_SET` on the stones, and "[DNT-UNUSED]" names. (1.0.1) [R-0693, R-0692]

## Conflicts

- None.

## Gaps

- Server-side triggers of Misc_01-05, 08-10, 14, 16, 21: only an in-game report can show them.
- Whether `HasAssassinContracts` comes from Prospero's Blade, and whether each boss coin drops once per character.
  In-game test: Assassin with Prospero's Blade, kill two listed bosses (for example The Devourer and Beira), then
  re-kill one on a new instance. Pass: one coin from each first kill and none from the repeat.
