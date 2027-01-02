---
id: "0082"
title: A build search plays the fight, holds travel and area, and a draft is failed cheaply
summary: In a build job every search plays the fight out with the boss hitting back, holds travel and area, and refuses unproven hits; fail_fast.py fails a draft cheaply.
status: working
date: 2027-01-02
---
# 0082: A build search plays the fight by itself

**Why.** Twelve of twelve practice builds failed their first review. Searches ranked by Path of Building's best case, and the fight was only played afterwards, so they found
builds that were good at the wrong thing: bonuses counted as always on, mana that two boss hits emptied, clear and travel found missing at the end. The played-out fight and the
lines to hold existed, but somebody had to ask for them.

**What.** While a build job is open:
- every search judges by `--average sim`. `--average peak` is Path of Building's number, by name only.
- the fight takes half the mana every 2 seconds from a build with Mind Over Matter (`boss_hit_takes`, `boss_hit_every`), which pays for its skills with its shield.
- an endgame loadout is held to the owner's travel speed and to the area it has now, unless the maker's own line speaks of them.
- a rule file says how many hits of one use reach one enemy. More than one is refused without a measured or game text row of `fight_hit`.
- `fail_fast.py` asks of a first draft what rules it out, cheapest first. An anoint without a recipe fails there.
- an idea goes to its reader only with ten seconds of a boss and ten seconds of a pack written out.

**Not proven.** No build has passed a first review since. The hit of half the mana every 2 seconds is our estimate: nobody timed it.

**Reverse it** when a build that played well in the game is ranked below one that didn't because of these lines.
