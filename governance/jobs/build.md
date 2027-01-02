# Build jobs: new builds, trees, gear, supports, reviews

## Tools, and what each can't do

Run each as `python tools/<tool> ...`, on one loadout with `--loadout "<name>"`.

| Tool | For | Can't |
|---|---|---|
| `builds.py list`, `show <build>` | **Every build made here**, numbers that hold; save `status`, `withdraw`, `tested` | PoB only |
| `quick_build.py draft "<skill>"`, then `search`, `files` | **Start here for one loadout**: draft, `try_out.py`, search (`--quick`). Repair its list only. **Changing a finished build: `search --from-worn`**, all lines at once, not gear and tree by turns. `beside`: a clear skill too | Ideas: yours |
| `limits.py`, `--skills`, `--skill`, `--twice` | **Where an idea starts.** What breaks each basic limit, which skills that sets free, what one press gives back of a whole pool | Words, not numbers: a count such as "1 heavy stun a use" is no promise |
| `engine.py "<skill>"`, `--class`, `--stat` | **Before any search: the concept.** What one use makes, the stat to push for each class, what refills it, what it pays | Words, not worth: build the best two or three |
| `engine_pieces.py <draft>`, `--engine "<stat or piece>"`, `-o` | **Then: which pieces.** Each tried on a build made on the engine, alone and piled up; `decide` says in or out before a search | A draft: no finished numbers |
| `make_build.py plan.json -o <build.xml>` (`--example`, `--from <build.xml> --short`) | All stages from one plan, the `.build` file; a changed copy | Chooses nothing |
| `skill_test.py "<skill>"` | First look, enabler; `--at 45`: levelling; `--rough` ranks. `skill_brief.py`: its facts, and the states its tags lead to | A start, no verdict |
| `gear_search.py <build.xml> -o <new.xml>` | All gear from nothing. `--budget 40`; `--campaign`; `--two-rings`; `--pick-lines 1` | Rough rare prices |
| `gear_tune.py <build.xml> -o <new.xml>` | **Improve worn gear**, supports, `--bases`, `--corruptions all`, `--legacies` | Same rolls |
| **Every search** (`aims.py`): `--keep "tree: Levels 20-40"`, `--ban`, `--goal "dps * area"`, `--hold "move >= 1.3"` | Keep part, better the rest ||
| `tree_sets.py <build.xml>` | Set trees, `--from`||
| `map_speed.py <build.xml>` | Travel speed | Blink |
| `pack_clear.py` | Clearing packs | |
| `owned_set.py <build.xml> -o <new.xml>` | **Before buying: the best set of what they own**, rares too. `owned.py list`: all of it | Flasks, jewels. Sync: P-gear-page |
| `characters.py list` | **Their character** | |
| `upgrades.py <build.xml>` | Next upgrades; `--budget 20`; `--target`; `--corruptions Belt` | No keystones, radius jewels. Listings: `listed_set.py` |
| `packages.py rank <build.xml>`; `list "surrounded"`; `tried` | **Pieces that pay only together**: a state, what brings it about, what it switches on. `search` tries the best two (`--packages N`); one that rests on a guess lies beside the build, "unproven" | Corruptions, warcries |
| `spirit_setups.py <build.xml> --want "<aura>"` | What the Spirit fits, paid how | PoB only |
| `try_out.py <build.xml> "gem: A > B" ...` | Ideas side by side; `--apply` keeps one | Whether supports work |
| `fair_compare.py "<a.xml>::<loadout>" "<b.xml>::<loadout>"` | **Which class or build is better**; refuses an unfair pair | Clear, travel |
| `blind_pick.py`; `situations.py` | **Final choice: trees, gear, builds**; standing still | Swaps |
| `fights.py play <build.xml>` | **What PoB can't count**: triggers, bleed, echoes, hits a cast. | A model |
| `--average sim` on `search`, gear, tree, `try_out.py` | **Ranks by that fight** | Else a rule file (`fight_average.py`) |
| `tree_weights.py optimise <build.xml>` | Best tree, also `--from-nothing` | Clusters; lone small ones that beat them (`small_passives.py`). Keeps resistances, Spirit, gear, mana, 90% life. Read "kept","TAKEN", "not taken" (`--allow`). `--value`, `--skill`, `--on`, `--refund 1` |
| `tree_weights.py stages <build.xml>` | Every stage. `--cut-from "<finished>"`; `--best-at`; `--at "<stage>" "--goal ..."` | Same. `--free-res`: campaign |
| `unique_jewels.py`, `time_lost.py <build.xml>` | Unique and Time-Lost jewels | |
| `tree_weights.py supports <build.xml>` | Every support, every slot | One swap at a time |
| `tree_path.py`, `tree_picture.py` | Points; picture | |
| `build_numbers.py why\|slots\|compare\|table\|trees <build.xml>` | A number's sources; what items add; your numbers; two trees | PoB only |
| `build_settings.py`, `share_code.py` | Settings; unread lines; codes | `unread` skips gems |
| `Pob` in `tools/pob_headless.py` (`load`, `loadout`, `eval`, `swap`, `watch`) | Anything else | PoB only |
| `mana_fix.py <build.xml>` | Mana fixes | Toads, charge spenders: `mana_fight.py` |
| `juice_boss.py ttk --pob <build.xml> --element <type>` | Juiced boss kill time, survival | A ceiling |
| `outcomes.py builds`, `boss_kills.py gap` | **Real boss damage** against our promise, and PoB | Only their fights |
| `mana_fight.py`, `charge_budget.py`, `ailments.py <build.xml>` | Mana, charges; ailments **both ways** | Plan: `fights.py plan` |
| `obtainable.py <build.xml>`, `"Comet"`, or `--allowed supports\|skills\|uniques\|bases\|notables` | Proof it exists in 1.0 | UNCONFIRMED: decide yourself |
| `mechanic.py "Frenzy Charge"`, `support_check.py --fits "<skill>"` | What gains, spends, scales it; what fits | Not their worth |
| `find.py --node "<passive>"`, `--uniques --new --for "<build>"` | Passive's text; uniques that fit | |
| `build_check.py <build.xml> [--loadout "<name>"]` | Faults, clear, the owner's minimums, and what is left to do. **What class, level or tree can't use fails for good** | Any other needs a reason in `<build file>.reasons.json` with its source (`gem/sunder`). Unproven: CONDITIONAL |
| `affix_check.py`, `support_check.py`, `levelling_tree.py`, `build_order_check.py` | Legal items; idle supports; stages; planner order | Not its worth |
| `stonefist.py worn <build.xml>` | Martial Artist gloves | No uniques |
| `ingame_build.py` | The in-game file | Shows no jewels |
| `build_place.py live "<their - Live.xml>"` | **Which build their import belongs to**; a copy beside that build. Hold yours against it: `build_numbers.py compare` | Not which one they play |
| `build_place.py where "<build>"`, `check --pc <list>` | **Folder and name of each file**, here, in Path of Building, in the game; files in the wrong place | Moves nothing |
| `shopping_list.py`, `build_view.py`; `set_price.py`, `campaign_kit.py`, `loot_filter.py` | Links, page; cost, stash, filter | Receipts of the last three: a price or research job |

`build_check.py` ends with what is left before a build is finished. The rules aren't here: each tool says what it needs at its own step, and the
check says what is wrong (`whats_left.py`, decision 0071).

- The last reader (decision 0064) is one fresh agent, who gets only what `last_read.py pack` prints. It checks no sums.
- **Every reviewer judges the big things first**: whoever you ask, give them `last_read.py brief build` before anything of yours. Mend each cause where it comes from, rebuild once, then ask the next one: `pack`
  waits until `review_causes.py mend` shows it on the earlier failures. Objections are kept only with `answer`.
- **An answer on the way** (a class, a respec, a purchase, a loadout to level with) goes to a fresh reader too, who sees every tree: `last_read.py pack interim`, then `task.py finish build <files> --interim "<what they would do>"`.
- Nothing to finish: `task.py stop "<why>" --told nothing`; whatever the owner heard needs `--best <file>`.
- Helper agents run in the background. A reviewer starts: `task.py reviewing "<who>"`, and `reviewed "<who>"` when they answer, or their time counts as yours.
- Finish may end with one more reader, on the time the build took: after the owner has the build (`effort_review.py`, temporary).

## Save what you learned (in the same turn)

The player's verdict in their words: `builds.py status --said`. With `python tools/ledger.py`: `add combos` for an interaction
you checked, **also one that failed**; `add predictions` for a game result against PoB; `add stat-prices`. A build finished or dropped gets a post-mortem (`governance/templates/postmortem.md`) and improves its archetype.
