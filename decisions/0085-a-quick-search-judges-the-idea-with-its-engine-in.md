---
id: "0085"
title: A quick search judges an idea with its engine in
summary: The quick search puts a skill's engine in or refuses, and no idea falls on damage before that.
status: working
date: 2027-01-02
---
# 0085: A quick search judges an idea with its engine in

**Why.** Eight ideas in a row fell on their damage in a quick search. Two builds known to be strong went through the same search as a control. One that lives on throwing without
its cooldown showed 2% of its finished damage, as the search left the cooldown on and counted one of nineteen explosions. With that in, and with the search steering by the average of the build that has it, it stood at 35% after its first gear and passive step. A slam build without
such an engine stood at 44%. Another idea was stopped after its gear step, and its passive step alone then gave eight times more.

**What.**
- `quick_build.py search --quick` calls `engine_in.py` first: parts of one use that hit many times are counted, and a Grenade or Trap that feeds its own Ordnance loses its cooldown. Each only on the
  game's own text, and it says so.
- It refuses when a part of the engine is missing that no rule can put in. `--bare "<why>"` searches all the same and says that the number means nothing for the idea.
- **No idea is dropped on damage before its engine is in and the gear and passive steps of a search are done.** Then 4M on average over the fight is enough to go on, 40% of the 10M
  minimum. The minimum itself doesn't move.
- The grenade and the slam are standing controls (`tests/test_engine_in.py`): a change to the idea stage or the search that loses either one fails.

**Weak spot.** It rests on two builds (35% and 44%), and the first was read before its search had ended. Measure it again when a third finished build is there.

**Reverse it** when ideas that pass the 4M keep ending far under the minimum.
