---
id: S-0530
title: Where 1.0 uniques come from - boss-only drops, retired uniques, league of origin, renamed uniques
summary: PoB source lines (boss-only drops, no longer obtainable), league tags, patch-note vs client names.
domain: items
from: [R-0510, R-0511]
game_version: 1.0.0
status: curated
---

## Claims

### Boss-only drop sources (PoB fe64d19 `Source:` lines, census tsv of R-0510)

- Xesht, We That Are One (Twisted Domain): Beyond Reach, Choir of the Storm, Controlled
  Metamorphosis, Hand of Wisdom and Action, Skin of the Loyal, The Pandemonius, Xoph's Blood. (1.0.0) [R-0510]
- Atziri's Vault (Vaal Temple): Atziri's Contempt, Atziri's Rule, Atziri's Splendour, Atziri's
  Step, Drillneck. (1.0.0) [R-0510]
- Trialmaster (The Trial of Chaos): Glimpse of Chaos, Hateforge, Mahuxotl's Machination, The
  Adorned, Zerphi's Genesis. (1.0.0) [R-0510]
- Olroth, Origin of the Fall: Heroic Tragedy, Keeper of the Arc, Olroth's Resolve, Olrovasara,
  Svalinn. (1.0.0) [R-0510]
- Zarokh, the Temporal: Eshtera's Path, Safrin's Resolve, Sandstorm Visage, Temporalis, Zaida's
  Longevity. (1.0.0) [R-0510]
- Arbiter of Ash (The Burning Monolith): Ab Aeterno, Morior Invictus, Sacred Flame, Sine Aequo,
  Solus Ipse. (1.0.0) [R-0510]
- Kosis, The Revelation: Assailum, Collapsing Horizon, Melting Maelstrom, Perfidy. (1.0.0) [R-0510]
- The King in the Mists (Crux of Nothingness): Ingenuity, Pragmatism, The Burden of Shadows. (1.0.0) [R-0510]
- Sevira, Sovereign of Silas: Pale Sovereign's Demand. Vessel of Kulemak: Undying Hate.
  "Drops in Act 2": Beetlebite. (1.0.0) [R-0510]
- PoB marks 7 uniques "No longer obtainable": Blessed Bonds, Forbidden Gaze, Merit of Service,
  The Deepest Tower, The Road Warrior, The Wailing Wall, Wylund's Stake. (1.0.0) [R-0510]
- 497 of 650 client unique names are in PoB; 153 are not (test rows, PoE1 leftovers, new 1.0
  uniques PoB lacks). Client tables hold no drop sources, so a missing source line does not mean
  no drop. (1.0.0) [R-0510]

### League of origin (PoB `League:` lines)

- Dawn of the Hunt 106, Conquerors of Wraeclast 61, Runes of Aldur 41, Rise of the Abyssal 13,
  Fate of the Vaal 10. (1.0.0) [R-0510]
- Seven Conquerors uniques have league-only stash rows (hidden in Standard): Belmund's Bane,
  Belmund's Bandolier, Reins of the Lord, Cradle of Blood, Penance, Sable Edge, Pale Sovereign's
  Demand; all were traded on 2026-12-22. (1.0.0) [R-0510]

### Patch-note names vs client names (art id match)

- Reach of Night = Sable Edge; Conqueror's Demand = Pale Sovereign's Demand; Hand of the Lords =
  Dreamer's Benediction; The River = Viper's Pledge; Ervig's Ruin = Ervig's Cane; Iter Exsilium =
  Echo of Kalandra; Domhan's Despair = Silver Wolves Heirloom. Ancestral Commander has no art or
  name row. (1.0.0) [R-0510]

### Hidden bases used by uniques

- Covetous Blade = Sable Edge, Cursed Blade = Makoto, Primordial Blade = Echo of Kalandra, Winged
  Dagger = Belmund's Bane, Featherweight Boots = Seven-League Step, Scarlet Pendant = Reins of the
  Lord, Loaded Belt = Belmund's Bandolier, Anemic Flask = Cradle of Blood, Maji Platemail =
  Pragmatism, Conscripted Instrument = Penance; Temporal Blade (level 76, "(8-12)% increased Skill
  Speed") has no known unique. (1.0.0) [R-0511]

## Conflicts

- None between sources. PoB fe64d19 is a 1.0.0c-era PoB; its source lines are community-entered.

## Gaps

- Drop sources for uniques without a PoB `Source:` line (most uniques drop anywhere; which do not is
  unknown).
- What UniqueGoldPrices' value is used for in game (R-0510 lists it, the client does not say).
